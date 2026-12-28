#!/usr/bin/env bash
# Kiểm tra KPI-1 khi người tham gia áp dụng lịch cho mục tiêu khác mục tiêu đầu tiên
# (P12, Vòng 2). CHỈ ĐỌC trên database.
#
# Chạy trên máy ảo staging:
#   bash kpi1_first_apply_any_goal.sh
#
# In ra hai bảng:
#   1. Từng người: KPI-1 theo quy ước (lịch của chính mục tiêu đầu tiên) và cách tính
#      thay thế (lần áp dụng đầu tiên của bất kỳ mục tiêu nào), cả hai tính từ lúc tạo
#      mục tiêu đầu tiên.
#   2. Dòng thời gian mục tiêu / lộ trình / áp dụng lịch của người ở biến DETAIL.
#
# Biến môi trường: PG_CONTAINER, PGDATABASE_NAME, DETAIL (mặc định P12),
#   SINCE, UNTIL (mặc định trọn ngày 24/12/2026, giờ Việt Nam)
#
# Đầu ra chỉ có mã P11.., không có email hay tên mục tiêu.
set -euo pipefail

container="${PG_CONTAINER:-focusflow-postgres-prod}"
since="${SINCE:-2026-12-24 00:00+07}"
until_at="${UNTIL:-2026-12-25 00:00+07}"
detail="${DETAIL:-P12}"

db_user="$(docker exec "$container" printenv POSTGRES_USER)"
database="${PGDATABASE_NAME:-$(docker exec "$container" printenv POSTGRES_DB)}"

docker exec -i -e PGOPTIONS='-c default_transaction_read_only=on' "$container" \
  psql -X -U "$db_user" -d "$database" -v ON_ERROR_STOP=1 -q --csv \
  -v since="$since" -v until="$until_at" -v detail="$detail" -f - <<'SQL'
BEGIN TRANSACTION READ ONLY;
\echo == KPI-1 theo hai cách tính (phút)
WITH u AS (
    SELECT upper(trim(full_name)) AS participant_id, id AS user_id
    FROM users
    WHERE upper(trim(full_name)) ~ '^P(1[1-9]|20)$' AND deleted_at IS NULL
),
g AS (
    SELECT u.participant_id, u.user_id, g.id AS goal_id, g.created_at,
           row_number() OVER (PARTITION BY u.user_id ORDER BY g.created_at) AS n
    FROM u JOIN goals g ON g.user_id = u.user_id
    WHERE g.created_at >= (:'since')::timestamptz AND g.created_at < (:'until')::timestamptz
),
a AS (
    SELECT r.user_id, r.goal_id, sp.applied_at
    FROM roadmaps r JOIN schedule_proposals sp ON sp.roadmap_id = r.id
    WHERE sp.status = 'APPLIED' AND sp.applied_at < (:'until')::timestamptz
)
SELECT u.participant_id,
       (SELECT count(*) FROM g WHERE g.user_id = u.user_id) AS goals_in_window,
       round(extract(epoch FROM (
           (SELECT min(a.applied_at) FROM a
            WHERE a.goal_id = f.goal_id AND a.applied_at >= f.created_at) - f.created_at
       )) / 60.0, 2) AS kpi1_first_goal,
       round(extract(epoch FROM (
           (SELECT min(a.applied_at) FROM a
            WHERE a.user_id = u.user_id AND a.applied_at >= f.created_at) - f.created_at
       )) / 60.0, 2) AS kpi1_any_goal
FROM u LEFT JOIN g f ON f.user_id = u.user_id AND f.n = 1
ORDER BY 1;

\echo
\echo == Dòng thời gian :detail (giờ Việt Nam)
WITH u AS (
    SELECT id AS user_id FROM users
    WHERE upper(trim(full_name)) = :'detail' AND deleted_at IS NULL
),
g AS (
    SELECT g.*, row_number() OVER (PARTITION BY g.user_id ORDER BY g.created_at) AS n
    FROM goals g JOIN u USING (user_id)
    WHERE g.created_at >= (:'since')::timestamptz AND g.created_at < (:'until')::timestamptz
)
SELECT g.n AS goal_no, g.status AS goal_status,
       to_char(g.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI:SS') AS goal_created,
       r.status AS roadmap_status,
       to_char(r.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI:SS') AS roadmap_created,
       sp.proposal_type, sp.status AS proposal_status,
       to_char(sp.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI:SS') AS proposal_created,
       to_char(sp.applied_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI:SS') AS applied
FROM g
LEFT JOIN roadmaps r ON r.goal_id = g.id
LEFT JOIN schedule_proposals sp ON sp.roadmap_id = r.id
ORDER BY g.created_at, r.created_at, sp.created_at;
ROLLBACK;
SQL
