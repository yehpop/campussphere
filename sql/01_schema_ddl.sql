-- ============================================================================
-- CampusSphere: University Club & Event Management System
-- File: 01_schema_ddl.sql
-- Engine: MySQL 8.0.16+ (InnoDB, utf8mb4)
-- Role: Database Designer (DD) - Master DDL, Triggers, Procedures & Views
-- Schema: 8 Entities, 60 Attributes, 12 Foreign Keys (3NF / BCNF)
-- ============================================================================

DROP DATABASE IF EXISTS campussphere;
CREATE DATABASE campussphere
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE campussphere;

-- ============================================================================
-- SECTION 1: CORE PARENT TABLES (Members, Clubs, Venues)
-- ============================================================================

-- 1. Members (10 Attributes)
CREATE TABLE Members (
    member_id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    student_number    VARCHAR(20)  NOT NULL,
    first_name        VARCHAR(60)  NOT NULL,
    last_name         VARCHAR(60)  NOT NULL,
    email             VARCHAR(120) NOT NULL,
    phone             VARCHAR(20)  NULL,
    department        VARCHAR(100) NOT NULL,
    join_date         DATE         NOT NULL,
    system_role       ENUM('Student', 'University_Admin') NOT NULL DEFAULT 'Student',
    membership_status ENUM('Active', 'Inactive', 'Suspended') NOT NULL DEFAULT 'Active',

    PRIMARY KEY (member_id),
    UNIQUE KEY uq_members_student_number (student_number),
    UNIQUE KEY uq_members_email (email),

    CONSTRAINT chk_members_first_name CHECK (CHAR_LENGTH(TRIM(first_name)) > 0),
    CONSTRAINT chk_members_last_name  CHECK (CHAR_LENGTH(TRIM(last_name)) > 0),
    CONSTRAINT chk_members_email      CHECK (email LIKE '%_@_%.__%')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Clubs (7 Attributes)
CREATE TABLE Clubs (
    club_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_code    VARCHAR(15)  NOT NULL,
    club_name    VARCHAR(120) NOT NULL,
    category     ENUM('Academic', 'Cultural', 'Sports', 'Volunteering', 'Technology', 'Arts') NOT NULL,
    description  TEXT         NULL,
    founded_date DATE         NOT NULL,
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,

    PRIMARY KEY (club_id),
    UNIQUE KEY uq_clubs_code (club_code),
    UNIQUE KEY uq_clubs_name (club_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Venues (6 Attributes)
CREATE TABLE Venues (
    venue_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    venue_name        VARCHAR(100) NOT NULL,
    building_name     VARCHAR(80)  NOT NULL,
    room_number       VARCHAR(30)  NOT NULL,
    physical_capacity INT UNSIGNED NOT NULL,
    is_accessible     BOOLEAN      NOT NULL DEFAULT TRUE,

    PRIMARY KEY (venue_id),
    UNIQUE KEY uq_venues_name (venue_name),
    UNIQUE KEY uq_venues_building_room (building_name, room_number),

    CONSTRAINT chk_venues_capacity CHECK (physical_capacity > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- SECTION 2: ASSOCIATIVE & CHILD TABLES
-- ============================================================================

-- 4. Club_Memberships (6 Attributes, 2 FKs) - Resolves Clubs M:N Members
CREATE TABLE Club_Memberships (
    club_membership_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_id            INT UNSIGNED NOT NULL,
    member_id          INT UNSIGNED NOT NULL,
    club_role          ENUM('Member', 'Event_Organizer', 'Club_Admin', 'President') NOT NULL DEFAULT 'Member',
    joined_club_date   DATE         NOT NULL,
    status             ENUM('Active', 'Alumni', 'Revoked') NOT NULL DEFAULT 'Active',

    PRIMARY KEY (club_membership_id),
    UNIQUE KEY uq_club_member (club_id, member_id),
    KEY idx_cm_member (member_id),

    CONSTRAINT fk_cm_club
        FOREIGN KEY (club_id) REFERENCES Clubs (club_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_cm_member
        FOREIGN KEY (member_id) REFERENCES Members (member_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Events (11 Attributes, 3 FKs)
CREATE TABLE Events (
    event_id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_id               INT UNSIGNED NOT NULL,
    venue_id              INT UNSIGNED NOT NULL,
    created_by_admin_id   INT UNSIGNED NOT NULL,
    title                 VARCHAR(150) NOT NULL,
    description           TEXT         NULL,
    event_datetime        DATETIME     NOT NULL,
    registration_deadline DATETIME     NOT NULL,
    max_capacity          INT UNSIGNED NOT NULL,
    event_status          ENUM('Draft', 'Published', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Draft',
    created_at            TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (event_id),
    KEY idx_events_club_status (club_id, event_status),
    KEY idx_events_venue (venue_id),
    KEY idx_events_admin (created_by_admin_id),
    KEY idx_events_datetime (event_datetime),

    CONSTRAINT chk_events_title    CHECK (CHAR_LENGTH(TRIM(title)) > 0),
    CONSTRAINT chk_events_dates    CHECK (event_datetime > registration_deadline),
    CONSTRAINT chk_events_capacity CHECK (max_capacity > 0),

    CONSTRAINT fk_events_club
        FOREIGN KEY (club_id) REFERENCES Clubs (club_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_events_venue
        FOREIGN KEY (venue_id) REFERENCES Venues (venue_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_events_created_by_admin
        FOREIGN KEY (created_by_admin_id) REFERENCES Members (member_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Event_Organizers (5 Attributes, 2 FKs) - Resolves Events M:N Members
CREATE TABLE Event_Organizers (
    assignment_id       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id            INT UNSIGNED NOT NULL,
    organizer_member_id INT UNSIGNED NOT NULL,
    organizer_role      VARCHAR(60)  NOT NULL DEFAULT 'Attendance Coordinator',
    assigned_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (assignment_id),
    UNIQUE KEY uq_event_organizer (event_id, organizer_member_id),
    KEY idx_eo_member (organizer_member_id),

    -- Sole ON DELETE CASCADE in schema: cleans up assignments if an unreferenced Draft event is deleted
    CONSTRAINT fk_eo_event
        FOREIGN KEY (event_id) REFERENCES Events (event_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_eo_member
        FOREIGN KEY (organizer_member_id) REFERENCES Members (member_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Registrations (9 Attributes, 3 FKs) - Resolves Events M:N Members
CREATE TABLE Registrations (
    registration_id       INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    event_id              INT UNSIGNED     NOT NULL,
    member_id             INT UNSIGNED     NOT NULL,
    registered_at         DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    registration_status   ENUM('Active', 'Cancelled') NOT NULL DEFAULT 'Active',
    cancelled_at          DATETIME         NULL,
    cancelled_by_admin_id INT UNSIGNED     NULL,
    cancellation_reason   VARCHAR(255)     NULL,
    active_key            TINYINT UNSIGNED GENERATED ALWAYS AS (
                              IF(registration_status = 'Active', 1, NULL)
                          ) STORED,

    PRIMARY KEY (registration_id),
    -- Enforces BR-06: at most 1 Active row per (event, member) while preserving unlimited Cancelled rows
    UNIQUE KEY uq_active_registration (event_id, member_id, active_key),
    KEY idx_reg_event_status (event_id, registration_status),
    KEY idx_reg_member (member_id),
    KEY idx_reg_cancelled_by (cancelled_by_admin_id),

    CONSTRAINT chk_cancellation_state CHECK (
        (registration_status = 'Active'    AND cancelled_at IS NULL) OR
        (registration_status = 'Cancelled' AND cancelled_at IS NOT NULL)
    ),

    CONSTRAINT fk_reg_event
        FOREIGN KEY (event_id) REFERENCES Events (event_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_reg_member
        FOREIGN KEY (member_id) REFERENCES Members (member_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_reg_cancelled_by_admin
        FOREIGN KEY (cancelled_by_admin_id) REFERENCES Members (member_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Attendance_Records (6 Attributes, 2 FKs) - Optional 1:0..1 Child of Registrations
CREATE TABLE Attendance_Records (
    attendance_id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    registration_id          INT UNSIGNED NOT NULL,
    attendance_status        ENUM('Attended', 'Absent') NOT NULL,
    check_in_datetime        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by_organizer_id INT UNSIGNED NOT NULL,
    verification_method      ENUM('QR_Scan', 'Manual_Roster', 'ID_Card') NOT NULL,

    PRIMARY KEY (attendance_id),
    -- Single-column UNIQUE FK structurally enforces 1:0..1 (BR-08)
    UNIQUE KEY uq_attendance_registration (registration_id),
    KEY idx_att_organizer (recorded_by_organizer_id),

    CONSTRAINT fk_att_registration
        FOREIGN KEY (registration_id) REFERENCES Registrations (registration_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_att_organizer
        FOREIGN KEY (recorded_by_organizer_id) REFERENCES Members (member_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- SECTION 3: BUSINESS RULE TRIGGERS (5 Triggers)
-- ============================================================================

DELIMITER //

-- Trigger 1: Enforce BR-04 (Member + Host Club Eligibility, Published Event, Deadline) & BR-05 (Capacity)
CREATE TRIGGER trg_before_registration_insert
BEFORE INSERT ON Registrations
FOR EACH ROW
BEGIN
    DECLARE v_member_status  VARCHAR(20);
    DECLARE v_club_id        INT UNSIGNED;
    DECLARE v_event_status   VARCHAR(20);
    DECLARE v_deadline       DATETIME;
    DECLARE v_max_capacity   INT UNSIGNED;
    DECLARE v_club_mem_count INT DEFAULT 0;
    DECLARE v_active_count   INT DEFAULT 0;
    DECLARE v_reg_time       DATETIME;

    SET v_reg_time = COALESCE(NEW.registered_at, NOW());

    IF NEW.registration_status = 'Active' THEN
        SELECT membership_status INTO v_member_status
        FROM Members
        WHERE member_id = NEW.member_id;

        IF v_member_status IS NULL OR v_member_status <> 'Active' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-04 Violation: Member account must be Active to register.';
        END IF;

        SELECT club_id, event_status, registration_deadline, max_capacity
        INTO v_club_id, v_event_status, v_deadline, v_max_capacity
        FROM Events
        WHERE event_id = NEW.event_id;

        IF v_event_status <> 'Published' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-04/BR-09 Violation: Registrations are allowed only for Published events.';
        END IF;

        IF v_reg_time > v_deadline THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-04 Violation: Registration deadline has passed.';
        END IF;

        SELECT COUNT(*) INTO v_club_mem_count
        FROM Club_Memberships
        WHERE club_id = v_club_id
          AND member_id = NEW.member_id
          AND status = 'Active';

        IF v_club_mem_count = 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-04 Violation: Student must hold an Active membership in the hosting club.';
        END IF;

        SELECT COUNT(*) INTO v_active_count
        FROM Registrations
        WHERE event_id = NEW.event_id
          AND registration_status = 'Active';

        IF v_active_count >= v_max_capacity THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-05 Violation: Event has reached maximum capacity.';
        END IF;
    END IF;
END //

-- Trigger 2: Block Reactivating a Cancelled Registration (BR-04, BR-05, BR-06)
CREATE TRIGGER trg_before_registration_reactivate
BEFORE UPDATE ON Registrations
FOR EACH ROW
BEGIN
    IF OLD.registration_status = 'Cancelled' AND NEW.registration_status = 'Active' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-06 Violation: Cancelled registrations cannot be reactivated; insert a new registration row.';
    END IF;
END //

-- Trigger 3: Enforce Post-Deadline Admin Cancellation Authorization (BR-07, BR-11)
CREATE TRIGGER trg_before_registration_cancel
BEFORE UPDATE ON Registrations
FOR EACH ROW
BEGIN
    DECLARE v_club_id  INT UNSIGNED;
    DECLARE v_deadline DATETIME;
    DECLARE v_admin_ok INT DEFAULT 0;

    IF OLD.registration_status = 'Active' AND NEW.registration_status = 'Cancelled' THEN
        IF NEW.cancelled_at IS NULL THEN
            SET NEW.cancelled_at = NOW();
        END IF;

        SELECT club_id, registration_deadline
        INTO v_club_id, v_deadline
        FROM Events
        WHERE event_id = NEW.event_id;

        IF NEW.cancelled_at > v_deadline AND NEW.cancelled_by_admin_id IS NULL THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-07 Violation: Post-deadline cancellation requires Club_Admin or President authorization.';
        END IF;

        IF NEW.cancelled_by_admin_id IS NOT NULL THEN
            SELECT COUNT(*) INTO v_admin_ok
            FROM Club_Memberships
            WHERE club_id = v_club_id
              AND member_id = NEW.cancelled_by_admin_id
              AND status = 'Active'
              AND club_role IN ('Club_Admin', 'President');

            IF v_admin_ok = 0 THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'BR-11 Violation: Authorizing admin must be an Active Club_Admin or President of the host club.';
            END IF;
        END IF;
    END IF;
END //

-- Trigger 4: Enforce Finite Event Lifecycle Transitions (BR-09)
CREATE TRIGGER trg_before_event_update
BEFORE UPDATE ON Events
FOR EACH ROW
BEGIN
    IF OLD.event_status <> NEW.event_status THEN
        IF OLD.event_status IN ('Completed', 'Cancelled') THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-09 Violation: Completed and Cancelled events are terminal and cannot change status.';
        END IF;

        IF OLD.event_status = 'Draft' AND NEW.event_status NOT IN ('Published', 'Cancelled') THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-09 Violation: Draft events can only transition to Published or Cancelled.';
        END IF;

        IF OLD.event_status = 'Published' AND NEW.event_status NOT IN ('Completed', 'Cancelled') THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-09 Violation: Published events can only transition to Completed or Cancelled.';
        END IF;

        IF NEW.event_status = 'Completed' AND NOW() < NEW.event_datetime THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'BR-09 Violation: Cannot mark an event Completed before its scheduled event_datetime.';
        END IF;
    END IF;
END //

-- Trigger 5: Enforce Attendance Eligibility, Event Timing & Assigned Organizer (BR-08, BR-09, BR-11)
CREATE TRIGGER trg_before_attendance_insert
BEFORE INSERT ON Attendance_Records
FOR EACH ROW
BEGIN
    DECLARE v_reg_status     VARCHAR(20);
    DECLARE v_event_id       INT UNSIGNED;
    DECLARE v_event_status   VARCHAR(20);
    DECLARE v_event_datetime DATETIME;
    DECLARE v_is_organizer   INT DEFAULT 0;
    DECLARE v_check_time     DATETIME;

    SET v_check_time = COALESCE(NEW.check_in_datetime, NOW());

    SELECT r.registration_status, r.event_id, e.event_status, e.event_datetime
    INTO v_reg_status, v_event_id, v_event_status, v_event_datetime
    FROM Registrations r
    JOIN Events e ON e.event_id = r.event_id
    WHERE r.registration_id = NEW.registration_id;

    IF v_reg_status <> 'Active' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-08 Violation: Attendance can only be recorded for Active registrations.';
    END IF;

    IF v_event_status NOT IN ('Published', 'Completed') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-08/BR-09 Violation: Attendance is allowed only for Published or Completed events.';
    END IF;

    IF v_check_time < v_event_datetime OR NOW() < v_event_datetime THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-08 Violation: Attendance cannot be recorded before the event starts.';
    END IF;

    SELECT COUNT(*) INTO v_is_organizer
    FROM Event_Organizers
    WHERE event_id = v_event_id
      AND organizer_member_id = NEW.recorded_by_organizer_id;

    IF v_is_organizer = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-11 Violation: Attendance must be recorded by an organizer assigned to this event.';
    END IF;
END //

-- ============================================================================
-- SECTION 4: STORED PROCEDURE FOR ATOMIC EVENT CANCELLATION
-- ============================================================================

CREATE PROCEDURE cancel_event(
    IN p_event_id INT UNSIGNED,
    IN p_admin_id INT UNSIGNED
)
BEGIN
    DECLARE v_club_id      INT UNSIGNED;
    DECLARE v_event_status VARCHAR(20);
    DECLARE v_admin_ok     INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT club_id, event_status
    INTO v_club_id, v_event_status
    FROM Events
    WHERE event_id = p_event_id
    FOR UPDATE;

    IF v_club_id IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Event not found.';
    END IF;

    IF v_event_status NOT IN ('Draft', 'Published') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-09 Violation: Only Draft or Published events can be cancelled.';
    END IF;

    SELECT COUNT(*) INTO v_admin_ok
    FROM Club_Memberships
    WHERE club_id = v_club_id
      AND member_id = p_admin_id
      AND status = 'Active'
      AND club_role IN ('Club_Admin', 'President');

    IF v_admin_ok = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'BR-11 Violation: Only an Active Club_Admin or President of the host club can cancel this event.';
    END IF;

    UPDATE Events
    SET event_status = 'Cancelled'
    WHERE event_id = p_event_id;

    UPDATE Registrations
    SET registration_status   = 'Cancelled',
        cancelled_at          = NOW(),
        cancelled_by_admin_id = p_admin_id,
        cancellation_reason   = 'Event cancelled by administration'
    WHERE event_id = p_event_id
      AND registration_status = 'Active';

    COMMIT;
END //

DELIMITER ;

-- ============================================================================
-- SECTION 5: STEVE CONGER DYNAMIC VIEWS & KVKK/GDPR PRIVACY VIEW
-- ============================================================================

-- View 1: Live Event Capacity & Attendance Summary (BR-10, BR-12)
CREATE OR REPLACE VIEW v_event_capacity_and_attendance AS
SELECT
    e.event_id,
    e.club_id,
    c.club_name,
    e.venue_id,
    v.venue_name,
    e.title,
    e.event_datetime,
    e.registration_deadline,
    e.event_status,
    e.max_capacity,
    COUNT(DISTINCT CASE
        WHEN r.registration_status = 'Active' THEN r.registration_id
    END) AS active_registrations,
    CAST(e.max_capacity AS SIGNED) - COUNT(DISTINCT CASE
        WHEN r.registration_status = 'Active' THEN r.registration_id
    END) AS available_capacity,
    COUNT(DISTINCT CASE
        WHEN r.registration_status = 'Active' AND a.attendance_status = 'Attended'
        THEN a.attendance_id
    END) AS attended_count,
    COUNT(DISTINCT CASE
        WHEN r.registration_status = 'Active'
         AND (a.attendance_status = 'Absent'
              OR (e.event_status = 'Completed' AND a.attendance_id IS NULL))
        THEN r.registration_id
    END) AS absent_count,
    COUNT(DISTINCT CASE
        WHEN r.registration_status = 'Active' AND a.attendance_id IS NULL
        THEN r.registration_id
    END) AS not_marked_count,
    CASE
        WHEN e.event_status = 'Completed' THEN
            ROUND(
                (COUNT(DISTINCT CASE
                    WHEN r.registration_status = 'Active' AND a.attendance_status = 'Attended'
                    THEN a.attendance_id
                END) / NULLIF(COUNT(DISTINCT CASE
                    WHEN r.registration_status = 'Active' THEN r.registration_id
                END), 0)) * 100,
                2
            )
        ELSE NULL
    END AS attendance_rate_pct
FROM Events e
JOIN Clubs c  ON c.club_id  = e.club_id
JOIN Venues v ON v.venue_id = e.venue_id
LEFT JOIN Registrations r      ON r.event_id        = e.event_id
LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
GROUP BY
    e.event_id, e.club_id, c.club_name, e.venue_id, v.venue_name,
    e.title, e.event_datetime, e.registration_deadline, e.event_status, e.max_capacity;

-- View 2: Cross-Club University Compliance & Participation Report (BR-12)
CREATE OR REPLACE VIEW v_club_participation AS
SELECT
    c.club_id,
    c.club_code,
    c.club_name,
    c.category,
    c.is_active,
    SUM(CASE WHEN v.event_status = 'Completed' THEN 1 ELSE 0 END) AS completed_events,
    SUM(CASE WHEN v.event_status = 'Published' THEN 1 ELSE 0 END) AS open_events,
    SUM(CASE WHEN v.event_status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled_events,
    COALESCE(SUM(CASE WHEN v.event_status = 'Completed' THEN v.active_registrations ELSE 0 END), 0) AS completed_active_registrations,
    COALESCE(SUM(CASE WHEN v.event_status = 'Completed' THEN v.attended_count ELSE 0 END), 0) AS total_attended,
    COALESCE(SUM(CASE WHEN v.event_status = 'Completed' THEN v.absent_count ELSE 0 END), 0) AS total_absent,
    ROUND(
        (COALESCE(SUM(CASE WHEN v.event_status = 'Completed' THEN v.attended_count ELSE 0 END), 0)
         / NULLIF(COALESCE(SUM(CASE WHEN v.event_status = 'Completed' THEN v.active_registrations ELSE 0 END), 0), 0)) * 100,
        2
    ) AS attendance_rate_pct
FROM Clubs c
LEFT JOIN v_event_capacity_and_attendance v ON v.club_id = c.club_id
GROUP BY c.club_id, c.club_code, c.club_name, c.category, c.is_active;

-- View 3: KVKK / GDPR PII-Masked Member Directory (Read-Only Reporting Compliance)
CREATE OR REPLACE VIEW v_members_masked AS
SELECT
    member_id,
    CONCAT(LEFT(student_number, 3), REPEAT('*', GREATEST(CHAR_LENGTH(student_number) - 5, 3)), RIGHT(student_number, 2)) AS masked_student_number,
    CONCAT(LEFT(first_name, 1), '*** ', LEFT(last_name, 1), '***') AS masked_full_name,
    CONCAT(LEFT(email, 2), '***@', SUBSTRING_INDEX(email, '@', -1)) AS masked_email,
    CASE
        WHEN phone IS NULL THEN NULL
        ELSE CONCAT('***-***-', RIGHT(phone, 4))
    END AS masked_phone,
    department,
    join_date,
    system_role,
    membership_status
FROM Members;