#!/usr/bin/env bash
# Sao lưu trước khi xoá tài khoản người tham gia UAT. CHỈ ĐỌC trên database.
#
# Chạy trên máy ảo staging, đặt cạnh staging_kpi_rows.sql:
#   bash backup_round2.sh                  # mặc định P11 P12 P13 P14 P16
#   bash backup_round2.sh P11 P12
#
# Biến môi trường:
#   PG_CONTAINER  (mặc định focusflow-postgres-prod)
#   OUT_ROOT      (mặc định ./backups)
#   SINCE, UNTIL  cửa sổ KPI (mặc định từ 2026-12-23 00:00+07 đến lúc chạy)
#
# Thư mục đầu ra chứa dữ liệu cá nhân (email, mật khẩu đã băm): không đưa vào repo.
set -euo pipefail
umask 077

container="${PG_CONTAINER:-focusflow-postgres-prod}"
database="${PGDATABASE_NAME:-}"
since="${SINCE:-2026-12-23 00:00+07}"
until_at="${UNTIL:-}"
sql_file="$(cd "$(dirname "$0")" && pwd)/staging_kpi_rows.sql"

codes=("$@")
[[ ${#codes[@]} -gt 0 ]] || codes=(P11 P12 P13 P14 P16)
for code in "${codes[@]}"; do
  [[ "$code" =~ ^P[0-9]{2}$ ]] || { echo "Mã không hợp lệ: $code" >&2; exit 2; }
done
[[ -f "$sql_file" ]] || { echo "Thiếu $sql_file" >&2; exit 2; }
code_list="$(printf "'%s'," "${codes[@]}")"
code_list="${code_list%,}"

[[ -n "$database" ]] || database="$(docker exec "$container" printenv POSTGRES_DB)"
db_user="$(docker exec "$container" printenv POSTGRES_USER)"
psql_ro() {
  docker exec -i -e PGOPTIONS='-c default_transaction_read_only=on' "$container" \
    psql -U "$db_user" -d "$database" -v ON_ERROR_STOP=1 -q "$@"
}

out="${OUT_ROOT:-./backups}/round2-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$out"

echo "1/3 Sao lưu toàn bộ database '$database'..."
docker exec "$container" pg_dump -U "$db_user" -d "$database" -Fc --no-owner --no-privileges \
  > "$out/database.dump"
docker exec -i "$container" pg_restore -l < "$out/database.dump" > "$out/database.toc"
grep -q "TABLE DATA public users" "$out/database.toc" || { echo "Bản dump thiếu bảng users" >&2; exit 1; }

echo "2/3 Liệt kê tài khoản khớp mã (ô Họ và tên)..."
psql_ro --csv > "$out/accounts.csv" <<SQL
SELECT upper(trim(u.full_name)) AS participant_id, u.id AS user_id, u.email, u.created_at, u.deleted_at,
       (SELECT count(*) FROM payment_transactions p WHERE p.user_id = u.id) AS payments
FROM users u
WHERE upper(trim(u.full_name)) IN ($code_list)
ORDER BY 1, u.created_at;
SQL
cat "$out/accounts.csv"

bad=0
for code in "${codes[@]}"; do
  found="$(grep -c "^$code," "$out/accounts.csv" || true)"
  [[ "$found" == 1 ]] || { echo "CẢNH BÁO: $code có $found tài khoản (cần đúng 1)." >&2; bad=1; }
done
if [[ "$bad" == 1 ]]; then
  echo "Đã sao lưu database tại $out, nhưng chưa xuất KPI. Kiểm tra accounts.csv rồi mới xoá." >&2
  exit 1
fi

echo "3/3 Xuất KPI-1..KPI-3..."
map="$(awk -F, 'NR>1 {printf "%s=%s;", $1, $3}' "$out/accounts.csv")"
psql_ro --csv -v map="$map" -v since="$since" -v until="$until_at" -f - \
  < "$sql_file" > "$out/staging-kpi-rows-vong-2.csv"
cat "$out/staging-kpi-rows-vong-2.csv"

echo "Xong: $out"
