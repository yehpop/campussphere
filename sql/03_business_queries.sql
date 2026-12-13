-- ============================================================================
-- CampusSphere: University Club & Event Management System
-- File: 03_business_queries.sql
-- Engine: MySQL 8.0.16+ (InnoDB, utf8mb4)
-- Advanced analytics (JOINs, aggregates, CTEs, window functions, KVKK view)
-- and the concurrency-safe registration transaction (SELECT ... FOR UPDATE).
-- Run after: 01_schema_ddl.sql and 02_data_seed.sql
-- ============================================================================

USE campussphere;

-- Q1. Club leaderboard: attendance rate per club, ranked (window function RANK).
SELECT club_name,
       completed_events,
       total_attended,
       attendance_rate_pct,
       RANK() OVER (ORDER BY attendance_rate_pct DESC) AS club_rank
FROM v_club_participation
WHERE completed_events > 0;

-- Q2. Most engaged students overall (CTE + DENSE_RANK): events attended,
--     clubs they attended with, and their rank.
WITH engagement AS (
    SELECT m.member_id,
           CONCAT(m.first_name, ' ', m.last_name) AS member_name,
           m.department,
           COUNT(*)                  AS events_attended,
           COUNT(DISTINCT e.club_id) AS clubs_attended
    FROM Attendance_Records a
    JOIN Registrations r ON r.registration_id = a.registration_id
    JOIN Events e        ON e.event_id        = r.event_id
    JOIN Members m       ON m.member_id       = r.member_id
    WHERE a.attendance_status = 'Attended'
    GROUP BY m.member_id, m.first_name, m.last_name, m.department
)
SELECT DENSE_RANK() OVER (ORDER BY events_attended DESC, clubs_attended DESC) AS engagement_rank,
       member_name, department, events_attended, clubs_attended
FROM engagement
ORDER BY engagement_rank, member_name
LIMIT 10;

-- Q3. Registration growth: registrations per week with a running total
--     (window SUM ... OVER ORDER BY).
SELECT YEARWEEK(registered_at, 3)                                AS iso_week,
       MIN(DATE(registered_at))                                  AS week_start,
       COUNT(*)                                                  AS new_registrations,
       SUM(COUNT(*)) OVER (ORDER BY YEARWEEK(registered_at, 3))  AS running_total
FROM Registrations
GROUP BY YEARWEEK(registered_at, 3)
ORDER BY iso_week;

-- Q4. Events that are almost full (>= 80% of capacity) - capacity planning (BR-05, BR-10).
SELECT title,
       event_datetime,
       max_capacity,
       active_registrations,
       available_capacity,
       ROUND(100 * active_registrations / max_capacity, 1) AS fill_pct
FROM v_event_capacity_and_attendance
WHERE event_status = 'Published'
  AND active_registrations >= 0.8 * max_capacity
ORDER BY fill_pct DESC;

-- Q5. No-show analysis: members registered for 2+ completed events and their
--     absence rate, compared with the overall average (CTE + window AVG).
WITH per_member AS (
    SELECT m.member_id,
           CONCAT(m.first_name, ' ', m.last_name)                  AS member_name,
           COUNT(*)                                                AS completed_events,
           SUM(COALESCE(a.attendance_status, 'Absent') = 'Absent') AS absences
    FROM Registrations r
    JOIN Events e  ON e.event_id  = r.event_id
    JOIN Members m ON m.member_id = r.member_id
    LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
    WHERE e.event_status = 'Completed'
      AND r.registration_status = 'Active'
    GROUP BY m.member_id, m.first_name, m.last_name
)
SELECT member_name,
       completed_events,
       absences,
       ROUND(100 * absences / completed_events, 1)              AS absence_pct,
       ROUND(AVG(100 * absences / completed_events) OVER (), 1) AS avg_absence_pct
FROM per_member
WHERE completed_events >= 2
ORDER BY absence_pct DESC;

-- Q6. Clubs and active member distribution by category (GROUP_CONCAT + LEFT JOIN).
SELECT c.category,
       COUNT(DISTINCT c.club_id)                                            AS club_count,
       GROUP_CONCAT(DISTINCT c.club_code ORDER BY c.club_code SEPARATOR ', ') AS clubs,
       COUNT(DISTINCT CASE WHEN cm.status = 'Active' THEN cm.member_id END) AS active_members
FROM Clubs c
LEFT JOIN Club_Memberships cm ON cm.club_id = c.club_id
GROUP BY c.category
ORDER BY active_members DESC, c.category;

-- Q7. KVKK / GDPR PII-masked member directory (read-only reporting compliance).
SELECT member_id,
       masked_student_number,
       masked_full_name,
       masked_email,
       masked_phone,
       department,
       membership_status
FROM v_members_masked
ORDER BY member_id
LIMIT 10;

-- ============================================================================
-- CONCURRENCY: race-free registration (BR-05)
-- Two students clicking "Register" for the last seat at the same moment.
-- The FOR UPDATE lock makes the second transaction wait until the first
-- commits; it then sees the new count and is refused, so the event can
-- never go over capacity. The app runs exactly these steps.
-- ============================================================================
SET @event_id  = 13;   -- Climbing Wall Taster (Published, capacity 12)
SET @member_id = 22;   -- Active member of host club (OUTDOOR), not yet registered

START TRANSACTION;

-- 1. Lock the event row: any other registration for this event now waits here.
SELECT event_id, max_capacity, event_status, registration_deadline
FROM Events
WHERE event_id = @event_id
FOR UPDATE;

-- 2. Count the seats already taken (safe: nobody else can insert for this event now).
SELECT COUNT(*) AS active_registrations
FROM Registrations
WHERE event_id = @event_id AND registration_status = 'Active';

-- 3. Insert. trg_before_registration_insert re-checks eligibility and capacity;
--    if any rule fails it raises SQLSTATE 45000 and the app issues ROLLBACK.
INSERT INTO Registrations (event_id, member_id) VALUES (@event_id, @member_id);

-- 4. Done: release the lock.
COMMIT;