#!/usr/bin/env bash
# Xuất KPI-1..KPI-3 và phiên học (T4) của người tham gia Vòng 2. CHỈ ĐỌC trên database.
#
# Chạy trên máy ảo staging, đặt cạnh staging_kpi_rows.sql:
#   bash export_round2_kpis.sh             # mặc định P11..P20
#
# Biến môi trường: PG_CONTAINER, PGDATABASE_NAME, OUT_ROOT (mặc định .),
#   SINCE, UNTIL (mặc định trọn ngày 24/12/2026, giờ Việt Nam)
#
# Tài khoản khớp theo mã ở ô Họ và tên. Đầu ra chỉ có mã P11.., không có email hay nội dung ghi chú.
set -euo pipefail

container="${PG_CONTAINER:-focusflow-postgres-prod}"
since="${SINCE:-2026-12-24 00:00+07}"
until_at="${UNTIL:-2026-12-25 00:00+07}"
sql_file="$(cd "$(dirname "$0")" && pwd)/staging_kpi_rows.sql"
out="${OUT_ROOT:-.}"

codes=("$@")
[[ ${#codes[@]} -gt 0 ]] || codes=(P11 P12 P13 P14 P15 P16 P17 P18 P19 P20)
for code in "${codes[@]}"; do
  [[ "$code" =~ ^P[0-9]{2}$ ]] || { echo "Mã không hợp lệ: $code" >&2; exit 2; }
done
[[ -f "$sql_file" ]] || { echo "Thiếu $sql_file" >&2; exit 2; }
code_list="$(printf "'%s'," "${codes[@]}")"
code_list="${code_list%,}"

db_user="$(docker exec "$container" printenv POSTGRES_USER)"
database="${PGDATABASE_NAME:-$(docker exec "$container" printenv POSTGRES_DB)}"
psql_ro() {
  docker exec -i -e PGOPTIONS='-c default_transaction_read_only=on' "$container" \
    psql -U "$db_user" -d "$database" -v ON_ERROR_STOP=1 -q "$@"
}

accounts="$(psql_ro -At -F '=' <<SQL
SELECT upper(trim(full_name)), lower(email) FROM users
WHERE upper(trim(full_name)) IN ($code_list) AND deleted_at IS NULL
ORDER BY 1, created_at;
SQL
)"
bad=0
for code in "${codes[@]}"; do
  found="$(grep -c "^$code=" <<<"$accounts" || true)"
  [[ "$found" == 1 ]] || { echo "CẢNH BÁO: $code có $found tài khoản (cần đúng 1)." >&2; bad=1; }
done
[[ "$bad" == 0 ]] || { echo "Dừng, chưa xuất gì." >&2; exit 1; }

mkdir -p "$out"
psql_ro --csv -v map="$(tr '\n' ';' <<<"$accounts")" -v since="$since" -v until="$until_at" -f - \
  < "$sql_file" > "$out/staging-kpi-rows-vong-2.csv"

psql_ro --csv > "$out/staging-sessions-vong-2.csv" <<SQL
SELECT upper(trim(u.full_name)) AS participant_id,
       to_char(s.started_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS') AS started_at_vn,
       round(extract(epoch FROM (s.ended_at - s.started_at))) AS elapsed_sec,
       s.session_mode, s.planned_minutes, s.actual_minutes, s.status, s.pending_takeaway,
       EXISTS (SELECT 1 FROM study_notes n
               WHERE n.session_id = s.id AND n.note_type = 'TAKEAWAY') AS has_takeaway,
       (SELECT count(*) FROM session_tasks st
        WHERE st.session_id = s.id AND st.status_after_session = 'COMPLETED') AS tasks_completed
FROM users u JOIN study_sessions s ON s.user_id = u.id
WHERE upper(trim(u.full_name)) IN ($code_list) AND u.deleted_at IS NULL
  AND s.started_at >= '$since' AND s.started_at < '$until_at'
ORDER BY 1, s.started_at;
SQL

echo "== KPI"; cat "$out/staging-kpi-rows-vong-2.csv"
echo "== PHIÊN HỌC"; cat "$out/staging-sessions-vong-2.csv"
