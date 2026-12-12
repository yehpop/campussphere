# CampusSphere — University Club & Event Management System

Database Systems I (Fall 2026) · Final Project (Lab 3)

CampusSphere replaces the spreadsheets, online forms and paper attendance sheets that university clubs use today. A single MySQL database holds members, clubs, events, registrations and attendance, and enforces the club rules (capacity, deadlines, eligibility, no duplicate sign-ups) inside the database itself.

## Repository contents

| Path | What it is |
|---|---|
| `sql/01_schema_ddl.sql` | Master DDL: database, 10 tables, 5 triggers, 1 stored procedure, 3 views (utf8mb4, InnoDB) |
| `sql/02_data_seed.sql` | Seed data for the Fall 2026 semester: about 330 rows across all tables |
| `sql/03_business_queries.sql` | Analytics queries (JOINs, CTEs, window functions) and the `SELECT ... FOR UPDATE` registration transaction |
| `app/` | Streamlit application connected to the live MySQL database |
| `CHANGELOG.md` | Schema changes made since Lab 1 and Lab 2 |

## Requirements

- MySQL Server **8.0.16 or newer** (CHECK constraints need 8.0.16+) and MySQL Workbench
- Python **3.10 or newer**

## Setup

### 1. Create the database

In MySQL Workbench, open each file (File → Open SQL Script) and run it with the lightning-bolt button, **in this order**:

1. `sql/01_schema_ddl.sql` (drops and recreates the database `campussphere`)
2. `sql/02_data_seed.sql`

Optional: open `sql/03_business_queries.sql` and run the queries one by one (Ctrl+Enter on a statement).

Command-line alternative:

```bash
mysql -u root -p < sql/01_schema_ddl.sql
mysql -u root -p < sql/02_data_seed.sql
```

### 2. Install the app

Install the packages in a virtual environment (a private Python folder for this project). This is required on macOS when Python comes from Homebrew, and recommended everywhere.

macOS / Linux:

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
cd app
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell refuses to run `Activate.ps1`, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Tell the app your MySQL password

The app reads its connection settings from environment variables. The defaults are host `localhost`, port `3306`, user `root`, an empty password and database `campussphere`. Set only what is different on your machine.

Windows (PowerShell):

```powershell
$env:CS_DB_PASSWORD = "your_mysql_password"
```

macOS / Linux:

```bash
export CS_DB_PASSWORD="your_mysql_password"
```

Other variables: `CS_DB_HOST`, `CS_DB_PORT`, `CS_DB_USER`, `CS_DB_NAME`.

### 4. Run the app

The virtual environment must be active (the prompt starts with `(.venv)`). In a new terminal, activate it first: `source .venv/bin/activate` on macOS / Linux, `.venv\Scripts\Activate.ps1` on Windows.

From the `app` folder, in the same terminal:

```bash
python -m streamlit run app.py
```

The browser opens at http://localhost:8501. The sidebar shows "Connected to MySQL …" when the connection works.

To reset all data to the original seed, run `01_schema_ddl.sql` and `02_data_seed.sql` again.

## What the app does

| Page | Lab 2 screen | Operations | Tables / views |
|---|---|---|---|
| Dashboard | S8 | Live KPIs and charts | `v_club_participation`, `v_event_capacity_and_attendance`, `v_member_activity` |
| My profile | S1, S4 | Pick the student you act as; see my clubs, registrations and attendance; cancel my registration; edit my phone | `Members`, `Club_Memberships`, `Registrations`, `Attendance_Records` |
| Members | S5 | Create, search, edit, archive (status = Inactive), delete | `Members` |
| Clubs & memberships | S5, S9 | Create club with several fields, edit or archive club, add members, change role / status | `Clubs`, `Fields`, `Club_Fields`, `Club_Memberships` |
| Venues | S9 | Create, edit, archive (not accessible), delete | `Venues` |
| Events | S2, S6 | Create (Draft), publish, complete, cancel (`CALL cancel_event`), assign / remove organizers, delete a draft | `Events`, `Event_Organizers` |
| Registrations | S3 | Register (`SELECT ... FOR UPDATE` transaction), list, cancel (admin required after the deadline) | `Registrations` |
| Attendance | S7 | Roster (LEFT JOIN), record and correct attendance | `Attendance_Records` |
| SQL queries | — | Runs the key analytics queries live | all |

S1 (sign-in): there is no login screen in this prototype; "My profile" lets you choose the student you act as. The university OAuth sign-in planned in Assignment 1 is out of scope.

MySQL errors are caught and shown as clear messages:

| MySQL error | Example in the app | Message shown |
|---|---|---|
| 1062 duplicate key | Add a member with an existing email | "A member with this email address already exists (BR-01)" |
| 1451 row is referenced | Delete a member who has registrations | "Cannot delete: other records still refer to this one. Archive it instead." |
| 1452 missing parent | A club or member is deleted by someone else while a form is open | "The selected record does not exist in …" |
| 1644 trigger rule | Register for a full event, or a club you are not in | The business rule, e.g. "BR-05: the event is full" |
| 3819 CHECK constraint | Registration deadline after the event date | "The event must start after the registration deadline (BR-03)" |

## Demo script (5 minutes)

1. **Dashboard:** live KPIs and charts read from the views.
2. **Members → Add member:** create a student, then try the same email again → **1062**.
3. **Members → Delete:** delete a student who has history → **1451**; then **Edit / archive** → set Inactive instead.
4. **Registrations → Register:** "AI Career Day" (event 8) is full → **BR-05**. Register Arda Bulut for "Climbing Wall Taster" → success; register him again → **1062 (BR-06)**; register him for "Spring Debate Cup" → refused, he is not in the Debate Club (**BR-04**).
5. **Events:** create an event whose deadline is after its start → **3819**; publish a draft; cancel an event → all its registrations are cancelled in one transaction.
6. **SQL queries:** run Q1 (window function) and Q2 (CTE).

## Notes

- **Seed import mode.** The seed contains events that already happened this semester. The live triggers rightly refuse registrations after a deadline and attendance for past dates, so `02_data_seed.sql` sets the session variable `@cs_import_mode = 1` while it loads and clears it at the end. It only affects that one script's session. PK, FK, UNIQUE and CHECK constraints stay enforced the whole time.
- **Sign-in.** The app has no login screen: the person acting (student, club admin, organizer) is chosen in the forms.
