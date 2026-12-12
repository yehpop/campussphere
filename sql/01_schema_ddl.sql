-- =====================================================================
-- CampusSphere: University Club & Event Management System
-- 01_schema_ddl.sql  -  master DDL script (MySQL 8.0.16+, InnoDB, utf8mb4)
-- Creates: 10 tables, 5 triggers, 1 stored procedure, 3 views.
-- Run this file first, then 02_data_seed.sql.
-- =====================================================================
SET NAMES utf8mb4;

DROP DATABASE IF EXISTS campussphere;
CREATE DATABASE campussphere CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE campussphere;

-- ---------------------------------------------------------------------
-- 1. TABLES (parents first, then children)
-- ---------------------------------------------------------------------

CREATE TABLE Members (
    member_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    student_number     VARCHAR(20)  NOT NULL,
    first_name         VARCHAR(60)  NOT NULL,
    last_name          VARCHAR(60)  NOT NULL,
    email              VARCHAR(120) NOT NULL,
    phone              VARCHAR(20)  NULL,
    department         VARCHAR(100) NOT NULL,
    join_date          DATE         NOT NULL DEFAULT (CURRENT_DATE),
    system_role        ENUM('Student','University_Admin') NOT NULL DEFAULT 'Student',
    membership_status  ENUM('Active','Inactive','Suspended') NOT NULL DEFAULT 'Active',
    PRIMARY KEY (member_id),
    UNIQUE KEY uq_members_student_number (student_number),
    UNIQUE KEY uq_members_email (email),
    CONSTRAINT chk_member_first_name CHECK (CHAR_LENGTH(TRIM(first_name)) > 0),
    CONSTRAINT chk_member_last_name  CHECK (CHAR_LENGTH(TRIM(last_name)) > 0),
    CONSTRAINT chk_member_email      CHECK (email LIKE '%_@_%._%')   
) ENGINE = InnoDB;

CREATE TABLE Clubs (
    club_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_code    VARCHAR(15)  NOT NULL,
    club_name    VARCHAR(120) NOT NULL,
    category     ENUM('Academic','Cultural','Sports','Volunteering','Technology','Arts') NOT NULL,
    description  TEXT NULL,
    founded_date DATE NOT NULL,
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (club_id),
    UNIQUE KEY uq_clubs_club_code (club_code),
    UNIQUE KEY uq_clubs_club_name (club_name)
) ENGINE = InnoDB;

-- Added in Lab 3: a club can cover several academic fields (M:N),
-- e.g. the Mathematics & Physics Society = Mathematics + Physics.
CREATE TABLE Fields (
    field_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    field_name  VARCHAR(80)  NOT NULL,
    PRIMARY KEY (field_id),
    UNIQUE KEY uq_fields_name (field_name),
    CONSTRAINT chk_field_name CHECK (CHAR_LENGTH(TRIM(field_name)) > 0)
) ENGINE = InnoDB;

CREATE TABLE Club_Fields (
    club_id   INT UNSIGNED NOT NULL,
    field_id  INT UNSIGNED NOT NULL,
    PRIMARY KEY (club_id, field_id),
    CONSTRAINT fk_cf_club  FOREIGN KEY (club_id)  REFERENCES Clubs (club_id)   ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_cf_field FOREIGN KEY (field_id) REFERENCES Fields (field_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

CREATE TABLE Club_Memberships (
    club_membership_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_id            INT UNSIGNED NOT NULL,
    member_id          INT UNSIGNED NOT NULL,
    club_role          ENUM('Member','Event_Organizer','Club_Admin','President') NOT NULL DEFAULT 'Member',
    joined_club_date   DATE NOT NULL DEFAULT (CURRENT_DATE),
    status             ENUM('Active','Alumni','Revoked') NOT NULL DEFAULT 'Active',
    PRIMARY KEY (club_membership_id),
    UNIQUE KEY uq_club_memberships_club_member (club_id, member_id),
    CONSTRAINT fk_cm_club   FOREIGN KEY (club_id)   REFERENCES Clubs (club_id)     ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_cm_member FOREIGN KEY (member_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

CREATE TABLE Venues (
    venue_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    venue_name        VARCHAR(100) NOT NULL,
    building_name     VARCHAR(80)  NOT NULL,
    room_number       VARCHAR(30)  NOT NULL,
    physical_capacity INT UNSIGNED NOT NULL,
    is_accessible     BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (venue_id),
    UNIQUE KEY uq_venues_venue_name (venue_name),
    UNIQUE KEY uq_venues_building_room (building_name, room_number),
    CONSTRAINT chk_venue_capacity CHECK (physical_capacity > 0)
) ENGINE = InnoDB;

CREATE TABLE Events (
    event_id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    club_id               INT UNSIGNED NOT NULL,
    venue_id              INT UNSIGNED NOT NULL,
    created_by_admin_id   INT UNSIGNED NOT NULL,
    title                 VARCHAR(150) NOT NULL,
    description           TEXT NULL,
    event_datetime        DATETIME NOT NULL,
    registration_deadline DATETIME NOT NULL,
    max_capacity          INT UNSIGNED NOT NULL,
    event_status          ENUM('Draft','Published','Completed','Cancelled') NOT NULL DEFAULT 'Draft',
    created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (event_id),
    CONSTRAINT fk_events_club  FOREIGN KEY (club_id)  REFERENCES Clubs (club_id)   ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_events_venue FOREIGN KEY (venue_id) REFERENCES Venues (venue_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_events_admin FOREIGN KEY (created_by_admin_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_event_title      CHECK (CHAR_LENGTH(TRIM(title)) > 0),
    CONSTRAINT chk_event_capacity   CHECK (max_capacity > 0),
    CONSTRAINT chk_event_chronology CHECK (event_datetime > registration_deadline)
) ENGINE = InnoDB;

CREATE TABLE Event_Organizers (
    assignment_id       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id            INT UNSIGNED NOT NULL,
    organizer_member_id INT UNSIGNED NOT NULL,
    organizer_role      VARCHAR(60) NOT NULL DEFAULT 'Attendance Coordinator',
    assigned_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (assignment_id),
    UNIQUE KEY uq_event_organizers_event_member (event_id, organizer_member_id),
    CONSTRAINT fk_eo_event  FOREIGN KEY (event_id) REFERENCES Events (event_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_eo_member FOREIGN KEY (organizer_member_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

CREATE TABLE Registrations (
    registration_id       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id              INT UNSIGNED NOT NULL,
    member_id             INT UNSIGNED NOT NULL,
    registered_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    registration_status   ENUM('Active','Cancelled') NOT NULL DEFAULT 'Active',
    cancelled_at          DATETIME NULL,
    cancelled_by_admin_id INT UNSIGNED NULL,
    cancellation_reason   VARCHAR(255) NULL,
    active_key            TINYINT UNSIGNED
        GENERATED ALWAYS AS (IF(registration_status = 'Active', 1, NULL)) STORED,
    PRIMARY KEY (registration_id),
    UNIQUE KEY uq_active_registration (event_id, member_id, active_key),
    CONSTRAINT fk_reg_event  FOREIGN KEY (event_id)  REFERENCES Events (event_id)   ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_reg_member FOREIGN KEY (member_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_reg_cancelled_by FOREIGN KEY (cancelled_by_admin_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_cancellation_state CHECK (
        (registration_status = 'Active'    AND cancelled_at IS NULL) OR
        (registration_status = 'Cancelled' AND cancelled_at IS NOT NULL))
) ENGINE = InnoDB;

CREATE TABLE Attendance_Records (
    attendance_id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    registration_id          INT UNSIGNED NOT NULL,
    attendance_status        ENUM('Attended','Absent') NOT NULL,
    check_in_datetime        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by_organizer_id INT UNSIGNED NOT NULL,
    verification_method      ENUM('QR_Scan','Manual_Roster','ID_Card') NOT NULL DEFAULT 'Manual_Roster',
    PRIMARY KEY (attendance_id),
    UNIQUE KEY uq_attendance_registration (registration_id),
    CONSTRAINT fk_att_registration FOREIGN KEY (registration_id) REFERENCES Registrations (registration_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_att_organizer FOREIGN KEY (recorded_by_organizer_id) REFERENCES Members (member_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 2. TRIGGERS (multi-table business rules)
-- ---------------------------------------------------------------------
DELIMITER $$
CREATE TRIGGER trg_before_registration_insert
BEFORE INSERT ON Registrations
FOR EACH ROW
BEGIN
    DECLARE v_member_status   VARCHAR(20);
    DECLARE v_club_mem_status VARCHAR(20);
    DECLARE v_club_id         INT UNSIGNED;
    DECLARE v_event_status    VARCHAR(20);
    DECLARE v_deadline        DATETIME;
    DECLARE v_max_capacity    INT UNSIGNED;
    DECLARE v_active_count    INT UNSIGNED;

  -- @cs_import_mode = 1 only while 02_data_seed.sql loads past-semester history
  IF @cs_import_mode IS NULL THEN
    SELECT membership_status INTO v_member_status
      FROM Members WHERE member_id = NEW.member_id;

    SELECT club_id, event_status, registration_deadline, max_capacity
      INTO v_club_id, v_event_status, v_deadline, v_max_capacity
      FROM Events WHERE event_id = NEW.event_id;

    SELECT status INTO v_club_mem_status
      FROM Club_Memberships
     WHERE club_id = v_club_id AND member_id = NEW.member_id;

    IF v_member_status IS NULL OR v_member_status <> 'Active' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-04: only Active student accounts may register';
    END IF;
    IF v_club_mem_status IS NULL OR v_club_mem_status <> 'Active' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-04: student must be an Active member of the host club to register';
    END IF;
    IF v_event_status IS NULL OR v_event_status <> 'Published' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-04/BR-09: event is not open for registration';
    END IF;
    IF NOW() > v_deadline THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-04: the registration deadline has passed';
    END IF;
    IF NEW.registration_status = 'Active' THEN
        SELECT COUNT(*) INTO v_active_count
          FROM Registrations
         WHERE event_id = NEW.event_id AND registration_status = 'Active';
        IF v_active_count >= v_max_capacity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-05: the event is full';
        END IF;
    END IF;
  END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER trg_before_registration_reactivate
BEFORE UPDATE ON Registrations
FOR EACH ROW
BEGIN
    IF OLD.registration_status = 'Cancelled' AND NEW.registration_status = 'Active' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-04/05/06: reactivation is not allowed; insert a new registration';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER trg_before_registration_cancel
BEFORE UPDATE ON Registrations
FOR EACH ROW
BEGIN
    DECLARE v_deadline DATETIME;
    IF OLD.registration_status = 'Active' AND NEW.registration_status = 'Cancelled' THEN
        SELECT registration_deadline INTO v_deadline FROM Events WHERE event_id = NEW.event_id;
        IF NOW() > v_deadline AND NEW.cancelled_by_admin_id IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-07: after the deadline only an administrator may cancel';
        END IF;
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER trg_before_attendance_insert
BEFORE INSERT ON Attendance_Records
FOR EACH ROW
BEGIN
    DECLARE v_reg_status   VARCHAR(20);
    DECLARE v_event_status VARCHAR(20);
    DECLARE v_event_start  DATETIME;
  IF @cs_import_mode IS NULL THEN
    SELECT r.registration_status, e.event_status, e.event_datetime
      INTO v_reg_status, v_event_status, v_event_start
      FROM Registrations r JOIN Events e ON e.event_id = r.event_id
     WHERE r.registration_id = NEW.registration_id;
    IF v_reg_status IS NULL OR v_reg_status <> 'Active' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: attendance requires an Active registration';
    END IF;
    IF v_event_status NOT IN ('Published','Completed') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08/BR-09: no attendance for a Draft or Cancelled event';
    END IF;
    IF NEW.check_in_datetime < v_event_start THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: attendance cannot be recorded before the event starts';
    END IF;
  END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER trg_before_event_update
BEFORE UPDATE ON Events
FOR EACH ROW
BEGIN
    IF NEW.event_status <> OLD.event_status THEN
        IF NOT ((OLD.event_status = 'Draft'     AND NEW.event_status IN ('Published','Cancelled'))
             OR (OLD.event_status = 'Published' AND NEW.event_status IN ('Completed','Cancelled'))) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-09: illegal event status transition';
        END IF;
        IF NEW.event_status = 'Completed' AND NOW() < NEW.event_datetime THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-09: an event cannot be Completed before it starts';
        END IF;
    END IF;
END$$
DELIMITER ;

-- ---------------------------------------------------------------------
-- 3. STORED PROCEDURE
-- ---------------------------------------------------------------------
DELIMITER $$
CREATE PROCEDURE cancel_event (IN p_event_id INT UNSIGNED, IN p_admin_id INT UNSIGNED)
BEGIN
    DECLARE v_status VARCHAR(20);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    IF p_admin_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-07/BR-09: the cancelling administrator must be identified';
    END IF;
    START TRANSACTION;
    SELECT event_status INTO v_status FROM Events WHERE event_id = p_event_id FOR UPDATE;
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-09: event not found';
    END IF;
    UPDATE Events SET event_status = 'Cancelled' WHERE event_id = p_event_id;
    UPDATE Registrations
       SET registration_status = 'Cancelled', cancelled_at = NOW(),
           cancelled_by_admin_id = p_admin_id,
           cancellation_reason = 'Event cancelled by administration'
     WHERE event_id = p_event_id AND registration_status = 'Active';
    COMMIT;
END$$
DELIMITER ;

-- ---------------------------------------------------------------------
-- 4. VIEWS (Steve Conger rule: totals are computed, never stored)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_event_capacity_and_attendance AS
SELECT e.event_id, e.title, e.event_datetime, e.registration_deadline, e.event_status, e.max_capacity,
       COUNT(CASE WHEN r.registration_status = 'Active' THEN 1 END) AS active_registrations,
       (e.max_capacity - COUNT(CASE WHEN r.registration_status = 'Active' THEN 1 END)) AS available_capacity,
       COUNT(CASE WHEN r.registration_status = 'Cancelled' THEN 1 END) AS cancelled_registrations,
       COUNT(CASE WHEN r.registration_status = 'Active' AND a.attendance_status = 'Attended' THEN 1 END) AS attended_count,
       COUNT(CASE WHEN r.registration_status = 'Active'
                   AND (a.attendance_status = 'Absent'
                        OR (a.attendance_id IS NULL AND e.event_status = 'Completed')) THEN 1 END) AS absent_count,
       COUNT(CASE WHEN r.registration_status = 'Active' AND a.attendance_id IS NULL THEN 1 END) AS not_marked_count
FROM Events e
LEFT JOIN Registrations r      ON e.event_id = r.event_id
LEFT JOIN Attendance_Records a ON r.registration_id = a.registration_id
GROUP BY e.event_id, e.title, e.event_datetime, e.registration_deadline, e.event_status, e.max_capacity;

CREATE OR REPLACE VIEW v_club_participation AS
SELECT c.club_id, c.club_code, c.club_name,
       COUNT(CASE WHEN e.event_status = 'Completed' THEN 1 END) AS events_held,
       COUNT(CASE WHEN e.event_status = 'Published' THEN 1 END) AS events_open,
       COUNT(CASE WHEN e.event_status = 'Cancelled' THEN 1 END) AS events_cancelled,
       COALESCE(SUM(CASE WHEN e.event_status IN ('Published','Completed') THEN v.active_registrations END), 0) AS active_registrations,
       COALESCE(SUM(CASE WHEN e.event_status = 'Completed' THEN v.attended_count END), 0) AS attended_count,
       COALESCE(SUM(CASE WHEN e.event_status = 'Completed' THEN v.absent_count END), 0) AS absent_count,
       ROUND(100 * SUM(CASE WHEN e.event_status = 'Completed' THEN v.attended_count END)
                 / NULLIF(SUM(CASE WHEN e.event_status = 'Completed' THEN v.active_registrations END), 0), 2) AS attendance_rate_pct
FROM Clubs c
LEFT JOIN Events e ON e.club_id = c.club_id
LEFT JOIN v_event_capacity_and_attendance v ON v.event_id = e.event_id
GROUP BY c.club_id, c.club_code, c.club_name;

-- Per-member activity: registrations, cancellations, attendance rate.
CREATE OR REPLACE VIEW v_member_activity AS
SELECT m.member_id,
       CONCAT(m.first_name, ' ', m.last_name) AS member_name,
       m.department,
       m.membership_status,
       COUNT(CASE WHEN r.registration_status = 'Active'    THEN 1 END) AS active_registrations,
       COUNT(CASE WHEN r.registration_status = 'Cancelled' THEN 1 END) AS cancelled_registrations,
       COUNT(CASE WHEN a.attendance_status = 'Attended'    THEN 1 END) AS events_attended,
       ROUND(100 * COUNT(CASE WHEN a.attendance_status = 'Attended' THEN 1 END)
                 / NULLIF(COUNT(a.attendance_id), 0), 1)               AS attendance_rate_pct
FROM Members m
LEFT JOIN Registrations r      ON r.member_id = m.member_id
LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
GROUP BY m.member_id, m.first_name, m.last_name, m.department, m.membership_status;
