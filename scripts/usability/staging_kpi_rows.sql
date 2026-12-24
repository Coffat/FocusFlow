-- Trích dữ liệu thô cho KPI-1..KPI-3 (Bảng 1.5) của người tham gia UAT thật. CHỈ ĐỌC.
-- Đầu ra mỗi dòng một người tham gia, chỉ có mã P01.., KHÔNG có email/user_id.
--
-- Biến psql:
--   map    'P01=email1;P02=email2;...'  (email tài khoản thử của người tham gia)
--   since  mốc bắt đầu cửa sổ thực nghiệm, ví dụ '2026-12-19 00:00+07'
--   until  mốc kết thúc (để '' = thời điểm chạy)
--
-- Đây là script phân tích ngoài ứng dụng, nên được phép đọc chéo bảng planning và
-- execution; mã ứng dụng vẫn tuân thủ luật không JOIN giữa các context.

\set ON_ERROR_STOP on
BEGIN TRANSACTION READ ONLY;

WITH params AS (
    SELECT (:'since')::timestamptz AS t0,
           COALESCE(NULLIF(:'until', '')::timestamptz, now()) AS t1
),
p AS (
    SELECT trim(split_part(x, '=', 1)) AS participant_id,
           lower(trim(split_part(x, '=', 2))) AS email
    FROM unnest(string_to_array(:'map', ';')) AS x
    WHERE trim(x) <> ''
),
u AS (
    SELECT p.participant_id, us.id AS user_id
    FROM p LEFT JOIN users us ON lower(us.email) = p.email
),
-- KPI-1: mục tiêu đầu tiên trong cửa sổ -> lần Apply đầu tiên cho lộ trình của mục tiêu đó
first_goal AS (
    SELECT DISTINCT ON (u.participant_id) u.participant_id, g.id AS goal_id, g.created_at AS goal_at
    FROM u JOIN goals g ON g.user_id = u.user_id, params
    WHERE g.created_at >= params.t0 AND g.created_at < params.t1
    ORDER BY u.participant_id, g.created_at
),
first_apply AS (
    SELECT fg.participant_id, min(sp.applied_at) AS apply_at
    FROM first_goal fg
    JOIN roadmaps r ON r.goal_id = fg.goal_id
    JOIN schedule_proposals sp ON sp.roadmap_id = r.id AND sp.status = 'APPLIED'
    , params
    WHERE sp.applied_at >= fg.goal_at AND sp.applied_at < params.t1
    GROUP BY fg.participant_id
),
-- KPI-2: session_tasks hoàn thành / session_tasks đã lên kế hoạch trong các phiên đã kết thúc
k2 AS (
    SELECT u.participant_id,
           count(*) FILTER (WHERE st.status_after_session = 'COMPLETED') AS completed,
           count(*) AS planned
    FROM u
    JOIN study_sessions s ON s.user_id = u.user_id
    JOIN session_tasks st ON st.session_id = s.id
    , params
    WHERE s.status <> 'IN_PROGRESS' AND s.ended_at IS NOT NULL
      AND s.ended_at >= params.t0 AND s.ended_at < params.t1
    GROUP BY u.participant_id
),
-- KPI-3: nhiệm vụ của lộ trình đã Apply trong cửa sổ có ít nhất một khối trong lịch chính thức
applied AS (
    SELECT DISTINCT u.participant_id, sp.roadmap_id
    FROM u
    JOIN roadmaps r ON r.user_id = u.user_id
    JOIN schedule_proposals sp ON sp.roadmap_id = r.id AND sp.status = 'APPLIED'
    , params
    WHERE sp.applied_at >= params.t0 AND sp.applied_at < params.t1
),
k3 AS (
    SELECT a.participant_id,
           count(*) FILTER (
               WHERE EXISTS (
                   SELECT 1 FROM schedule_blocks b
                   WHERE b.task_id = t.id
                     AND b.block_type IN ('STUDY', 'REVISION', 'RECOVERY')
                     AND b.status IN ('PLANNED', 'COMPLETED', 'MISSED')
               )
           ) AS scheduled,
           count(*) AS total
    FROM applied a
    JOIN tasks t ON t.roadmap_id = a.roadmap_id
    WHERE t.status <> 'CANCELLED'
    GROUP BY a.participant_id
)
SELECT u.participant_id,
       (u.user_id IS NOT NULL) AS account_found,
       round(extract(epoch FROM (fa.apply_at - fg.goal_at)) / 60.0, 2) AS kpi1_minutes,
       COALESCE(k2.completed, 0) AS kpi2_completed,
       COALESCE(k2.planned, 0) AS kpi2_planned,
       COALESCE(k3.scheduled, 0) AS kpi3_scheduled,
       COALESCE(k3.total, 0) AS kpi3_total
FROM u
LEFT JOIN first_goal fg USING (participant_id)
LEFT JOIN first_apply fa USING (participant_id)
LEFT JOIN k2 USING (participant_id)
LEFT JOIN k3 USING (participant_id)
ORDER BY u.participant_id;

ROLLBACK;
