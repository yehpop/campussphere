"""Database access for the CampusSphere app.

Every page goes through these helpers, so all SQL runs against the live
MySQL database and every MySQL error is turned into a readable message.
"""
import os
import re

import mysql.connector
import pandas as pd
from mysql.connector import errorcode

CONFIG = {
    "host": os.getenv("CS_DB_HOST", "localhost"),
    "port": int(os.getenv("CS_DB_PORT", "3306")),
    "user": os.getenv("CS_DB_USER", "root"),
    "password": os.getenv("CS_DB_PASSWORD", ""),
    "database": os.getenv("CS_DB_NAME", "campussphere"),
    "charset": "utf8mb4",
    "collation": "utf8mb4_0900_ai_ci",
}


class DbError(Exception):
    """A MySQL error translated into a message for the user."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def connect():
    return mysql.connector.connect(**CONFIG)


# Friendly names for the CHECK constraints and UNIQUE keys in 01_schema_ddl.sql
CHECK_MESSAGES = {
    "chk_member_email": "The email address is not valid.",
    "chk_member_first_name": "First name cannot be empty.",
    "chk_member_last_name": "Last name cannot be empty.",
    "chk_event_title": "Event title cannot be empty.",
    "chk_event_capacity": "Maximum capacity must be greater than 0 (BR-03).",
    "chk_event_chronology": "The event must start after the registration deadline (BR-03).",
    "chk_venue_capacity": "Venue capacity must be greater than 0.",
    "chk_cancellation_state": "A cancelled registration must have a cancellation time.",
    "chk_field_name": "Field name cannot be empty.",
}
UNIQUE_MESSAGES = {
    "uq_members_email": "A member with this email address already exists (BR-01).",
    "uq_members_student_number": "A member with this student number already exists (BR-01).",
    "uq_clubs_club_code": "A club with this club code already exists.",
    "uq_clubs_club_name": "A club with this name already exists.",
    "uq_club_memberships_club_member": "This student is already in this club.",
    "uq_active_registration": "This student already has an active registration for this event (BR-06).",
    "uq_event_organizers_event_member": "This organizer is already assigned to this event.",
    "uq_attendance_registration": "Attendance has already been recorded for this registration.",
    "uq_venues_venue_name": "A venue with this name already exists.",
    "uq_venues_building_room": "This building and room already exist.",
    "uq_fields_name": "This field already exists.",
    "PRIMARY": "This record already exists.",
}


def translate(err):
    """Turn a mysql.connector error into a DbError with a clear message."""
    code = getattr(err, "errno", None)
    msg = getattr(err, "msg", str(err))
    if code == errorcode.ER_DUP_ENTRY:  # 1062
        key = re.search(r"for key '(?:[\w]+\.)?([\w]+)'", msg)
        text = UNIQUE_MESSAGES.get(key.group(1) if key else "", "This record already exists.")
        return DbError(1062, f"Duplicate entry (MySQL 1062): {text}")
    if code in (errorcode.ER_ROW_IS_REFERENCED_2, errorcode.ER_ROW_IS_REFERENCED):  # 1451
        child = re.search(r"`\w+`\.`(\w+)`", msg)
        where = f" in {child.group(1)}" if child else ""
        return DbError(1451, f"Cannot delete (MySQL 1451): other records{where} still refer to this one. "
                             "Archive it by changing its status instead.")
    if code in (errorcode.ER_NO_REFERENCED_ROW_2, errorcode.ER_NO_REFERENCED_ROW):  # 1452
        parent = re.search(r"REFERENCES `(\w+)`", msg)
        what = parent.group(1) if parent else "the referenced table"
        return DbError(1452, f"Invalid reference (MySQL 1452): the selected record does not exist in {what}.")
    if code == 1644:  # SIGNAL from a trigger or the cancel_event procedure
        return DbError(1644, f"Business rule (MySQL 1644): {msg}")
    if code == 3819:  # CHECK constraint
        name = re.search(r"'(\w+)'", msg)
        text = CHECK_MESSAGES.get(name.group(1) if name else "", msg)
        return DbError(3819, f"Invalid value (MySQL 3819): {text}")
    if code == errorcode.ER_BAD_NULL_ERROR:  # 1048
        return DbError(1048, f"Missing required value (MySQL 1048): {msg}")
    if code == errorcode.ER_TABLEACCESS_DENIED_ERROR:  # 1142
        return DbError(1142, f"Permission denied (MySQL 1142): this database account may not do that. {msg}")
    if code in (errorcode.CR_CONN_HOST_ERROR, errorcode.CR_CONNECTION_ERROR, 1698,
                errorcode.ER_ACCESS_DENIED_ERROR, errorcode.ER_BAD_DB_ERROR):
        return DbError(code, f"Cannot connect to MySQL ({code}): {msg}. Check the settings in README.md.")
    return DbError(code, f"MySQL error {code}: {msg}")


def query(sql, params=None):
    """Run a SELECT and return a DataFrame."""
    conn = None
    try:
        conn = connect()
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
        return pd.DataFrame(rows, columns=cols)
    except mysql.connector.Error as e:
        raise translate(e) from e
    finally:
        if conn is not None:
            conn.close()


def scalar(sql, params=None):
    df = query(sql, params)
    return None if df.empty else df.iat[0, 0]


def execute(statements):
    """Run one or more (sql, params) statements in ONE transaction.

    Commit if all succeed; roll back everything if any fails.
    Returns the last inserted id and the total rows affected.
    """
    if isinstance(statements, tuple):
        statements = [statements]
    conn = None
    try:
        conn = connect()
        conn.start_transaction()
        cur = conn.cursor()
        affected = 0
        for sql, params in statements:
            cur.execute(sql, params or ())
            affected += max(cur.rowcount, 0)
        conn.commit()
        return cur.lastrowid, affected
    except mysql.connector.Error as e:
        if conn is not None:
            conn.rollback()
        raise translate(e) from e
    finally:
        if conn is not None:
            conn.close()


def register(event_id, member_id):
    """Race-free registration (BR-05): lock the event row with FOR UPDATE,
    count active seats, insert. The trigger re-checks every rule."""
    conn = None
    try:
        conn = connect()
        conn.start_transaction()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT max_capacity, event_status FROM Events WHERE event_id = %s FOR UPDATE", (event_id,))
        event = cur.fetchone()
        if event is None:
            raise DbError(0, "The event does not exist.")
        cur.execute("SELECT COUNT(*) AS n FROM Registrations "
                    "WHERE event_id = %s AND registration_status = 'Active'", (event_id,))
        taken = cur.fetchone()["n"]
        if taken >= event["max_capacity"]:
            raise DbError(1644, "Business rule: BR-05: the event is full")
        cur.execute("INSERT INTO Registrations (event_id, member_id) VALUES (%s, %s)", (event_id, member_id))
        new_id = cur.lastrowid
        conn.commit()
        return new_id
    except mysql.connector.Error as e:
        if conn is not None:
            conn.rollback()
        raise translate(e) from e
    except DbError:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()


def call_cancel_event(event_id, admin_id):
    conn = None
    try:
        conn = connect()
        cur = conn.cursor()
        cur.callproc("cancel_event", (event_id, admin_id))
        conn.commit()
    except mysql.connector.Error as e:
        if conn is not None:
            conn.rollback()
        raise translate(e) from e
    finally:
        if conn is not None:
            conn.close()
