# CampusSphere — University Club & Event Management System

Database Systems I (Fall 2026) · Final Project (Lab 3)

CampusSphere replaces the spreadsheets, online forms and paper attendance sheets that university clubs use today. A single MySQL database holds members, clubs, events, registrations and attendance, and enforces the club rules (capacity, deadlines, eligibility, no duplicate sign-ups) inside the database itself.

## Repository contents

| Path | What it is |
|---|---|
| `sql/01_schema_ddl.sql` | Master DDL: database, 8 tables, 12 foreign keys, 5 triggers, 1 stored procedure, 3 views (utf8mb4, InnoDB) |
| `sql/02_data_seed.sql` | Seed data for the Fall 2026 semester: 308 rows across all 8 tables, loaded with every trigger active |
| `sql/03_business_queries.sql` | 7 analytics queries (JOINs, CTEs, window functions, KVKK masked view) and the `SELECT ... FOR UPDATE` registration transaction |
| `app/` | Streamlit application connected to the live MySQL database, with sign-in and role-based pages |
| `CHANGELOG.md` | Schema changes made since Lab 1 and Lab 2 |

## Requirements

- MySQL Server **8.0.16 or newer** (CHECK constraints need 8.0.16+) and MySQL Workbench
- Python **3.10 or newer**

## Setup

### 1. Create the database

In MySQL Workbench, open each file (File → Open SQL Script) and run it with the lightning-bolt button, **in this order**:

1. `sql/01_schema_ddl.sql` (drops and recreates the database `campussphere`)
2. `sql/02_data_seed.sql`

Optional: open `sql/03_business_queries.sql` and run the queries one by one (Ctrl+Enter on a statement). Its last block really registers Arda Bulut for "Climbing Wall Taster", so rerun `01` and `02` before the demo if you ran it.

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

## Signing in and roles

The app opens on a sign-in page. Sign-in matches a university email to `Members.email`, as planned in Assignment 1 (section 2.1.2). CampusSphere stores no passwords.

- **Email sign-in:** type a member's university email, or pick one of the demo accounts on the right.
- **Sign in with Microsoft (not implemented for the demo):** the university's Microsoft 365 account verifies the email first.

Inactive (archived) accounts cannot sign in. Suspended accounts can sign in but cannot register (BR-04).

Demo accounts from the seed data:

| Role | Email |
|---|---|
| Student (Outdoor Club member) | `arda.bulut@ogr.halic.edu.tr` |
| Club admin (President, Outdoor Club) | `defne.erdem@ogr.halic.edu.tr` |
| Club admin (President, IEEE) | `ayse.demir@ogr.halic.edu.tr` |
| Event organizer (Outdoor Club events) | `efe.tekin@ogr.halic.edu.tr` |
| University Admin | `seda.yilmaz@halic.edu.tr` |
| Suspended student | `kerem.polat@ogr.halic.edu.tr` |

The pages a user sees come from their roles, read live from the database (BR-11). A member can hold several roles and then sees all of their pages.

| Role (where it comes from) | Pages |
|---|---|
| Student (`Members.system_role = 'Student'`) | Browse events, My profile |
| Club admin (`Club_Memberships.club_role` = Club_Admin or President, status Active) | Dashboard, Members, Club members, Events, Registrations, SQL queries, limited to their own clubs |
| Event organizer (a row in `Event_Organizers`) | Attendance, limited to their assigned events |
| University Admin (`Members.system_role = 'University_Admin'`) | Dashboard, Club members (all clubs), Clubs, Venues, SQL queries |

The page code runs on the server, so a user is only ever offered their own clubs and events: an organizer never sees another event's roster (TC-06), and a club admin never sees another club's events (TC-14).

## What the app does

| Page | Lab 2 screen | Operations | Tables / views |
|---|---|---|---|
| Sign-in | S1 | Email sign-in matched to `Members.email` | `Members` |
| Dashboard | S8 | Live KPIs and charts | `v_club_participation`, `v_event_capacity_and_attendance` |
| Browse events | S2, S3 | Published events with live seats; register (`SELECT ... FOR UPDATE` transaction) | `v_event_capacity_and_attendance`, `Registrations` |
| My profile | S4 | My clubs, registrations and attendance; cancel my registration; edit my phone | `Members`, `Club_Memberships`, `Registrations`, `Attendance_Records` |
| Members | S5 | Create, search, edit, archive (status = Inactive), delete | `Members` |
| Club members | S5 | Add members to a club, change role / status (Alumni / Revoked = soft delete) | `Club_Memberships` |
| Clubs | S9 | Create a club, edit or archive it | `Clubs` |
| Venues | S9 | Create, edit, archive (not accessible), delete | `Venues` |
| Events | S6 | Create (Draft), publish, complete, cancel (`CALL cancel_event`), assign / remove organizers, delete a draft | `Events`, `Event_Organizers` |
| Registrations | S6 | List; cancel a registration as the club admin (required after the deadline, BR-07) | `Registrations` |
| Attendance | S7 | Roster (LEFT JOIN), record and correct attendance | `Attendance_Records` |
| SQL queries | — | Runs the key analytics queries live | all |

MySQL errors are caught and shown as clear messages:

| MySQL error | Example in the app | Message shown |
|---|---|---|
| 1062 duplicate key | Add a member with an existing email | "A member with this email address already exists (BR-01)" |
| 1451 row is referenced | Delete a member who has registrations | "Cannot delete: other records still refer to this one. Archive it instead." |
| 1452 missing parent | A club or member is deleted by someone else while a form is open | "The selected record does not exist in …" |
| 1644 trigger rule | Register for a full event, or a club you are not in | The business rule, e.g. "BR-05: the event is full" |
| 3819 CHECK constraint | Registration deadline after the event date | "The event must start after the registration deadline (BR-03)" |

## Demo script (5 minutes)

Use **Sign out** in the sidebar between steps.

1. **University Admin** (`seda.yilmaz@halic.edu.tr`): **Dashboard** with live KPIs and charts; **SQL queries** → run Q1 (window function) and Q2 (CTE); **Venues → Delete** a venue that has events → **1451**.
2. **Student** (`arda.bulut@ogr.halic.edu.tr`), **Browse events:** "AI Career Day" is full → **BR-05**; "Climbing Wall Taster" → success; register again → **1062 (BR-06)**; "Spring Debate Cup" → refused, he is not in the Debate Club (**BR-04**).
3. **Club admin** (`defne.erdem@ogr.halic.edu.tr`): **Members → Add member** with an existing email → **1062**; **Members → Delete** a member with history → **1451**, then **Edit / archive** → Inactive; **Events** shows only Outdoor Club events: create one whose deadline is after its start → **3819**; publish "Winter Hike Info Session"; cancel an event → all its registrations are cancelled in one transaction.
4. **Organizer** (`efe.tekin@ogr.halic.edu.tr`), **Attendance:** only his own events are listed; mark someone at "Climbing Wall Taster" before it starts → **BR-08**.

## Tools used

| Area | Tool |
|---|---|
| Database | MySQL 8 (InnoDB), MySQL Workbench |
| Application | Python 3, Streamlit, mysql-connector-python, pandas, Altair, Authlib (Microsoft sign-in) |
| Version control | Git, GitHub |
| AI assistance | Claude (Anthropic): helped review the reports. Claude and Gemini (Google) were used in Labs 1 and 2, as described in the AI Developer sections. All AI output was reviewed by the team. |

## Notes

- **Seed data.** All five triggers stay active while `02_data_seed.sql` loads. Past events are inserted as Published, their registrations and attendance are added, and then they are moved to Completed, exactly as in real use.
- **Sign-in.** Email sign-in has no password check: it shows how the app matches a verified university email to a member and applies that member's roles. In a real deployment only the Microsoft (OAuth / OpenID Connect) sign-in would be offered.
