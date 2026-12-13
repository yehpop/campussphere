"""CampusSphere: University Club & Event Management System.

A Streamlit client for the live MySQL database `campussphere`.
Run:  streamlit run app.py   (see README.md)

Sign-in matches the university email to Members.email (Assignment 1, section 2.1.2).
Optionally, "Sign in with Microsoft" verifies the email with the university's
Microsoft 365 account first (see README.md, "Optional: Sign in with Microsoft").
The pages and the records a user can see depend on their roles (BR-11).
"""
from datetime import datetime, date, time, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import db

st.set_page_config(page_title="CampusSphere", page_icon="🎓", layout="wide")


# ---------------------------------------------------------------- helpers
def show_error(e):
    st.error(e.message if isinstance(e, db.DbError) else str(e))


def run(action, success):
    """Run a database action; show success or the translated MySQL error."""
    try:
        action()
        st.session_state["flash"] = ("success", success)
        st.rerun()
    except db.DbError as e:
        show_error(e)


def flash():
    msg = st.session_state.pop("flash", None)
    if msg:
        st.success(msg[1])


def safe_query(sql, params=None):
    try:
        return db.query(sql, params)
    except db.DbError as e:
        show_error(e)
        st.stop()


def options(df, key, label):
    """Map a DataFrame to {label: id} for selectboxes."""
    return {row[label]: row[key] for _, row in df.iterrows()}


def in_list(ids):
    """SQL placeholders for an IN (...) list; an empty list matches nothing."""
    return ",".join(["%s"] * len(ids)) if ids else "NULL"


def members_df():
    return safe_query("SELECT member_id, CONCAT(first_name, ' ', last_name, ' (', student_number, ')') AS label, "
                      "membership_status FROM Members ORDER BY first_name, last_name")


def clubs_df(club_ids=None):
    """All clubs, or only the clubs in club_ids."""
    if club_ids is None:
        return safe_query("SELECT club_id, CONCAT(club_code, ' - ', club_name) AS label FROM Clubs ORDER BY club_code")
    return safe_query(f"SELECT club_id, CONCAT(club_code, ' - ', club_name) AS label FROM Clubs "
                      f"WHERE club_id IN ({in_list(club_ids)}) ORDER BY club_code", club_ids)


def events_df(club_ids, where="1=1"):
    """Events hosted by the given clubs (the user's own clubs)."""
    return safe_query(f"SELECT e.event_id, CONCAT('#', e.event_id, ' ', e.title, ' [', e.event_status, ']') AS label "
                      f"FROM Events e WHERE e.club_id IN ({in_list(club_ids)}) AND {where} "
                      f"ORDER BY e.event_datetime", club_ids)


# ---------------------------------------------------------------- sign-in
def microsoft_configured():
    """True when .streamlit/secrets.toml holds an [auth.microsoft] section."""
    try:
        return "auth" in st.secrets and "microsoft" in st.secrets["auth"]
    except Exception:
        return False


def find_member(email):
    df = db.query("SELECT member_id, membership_status FROM Members WHERE LOWER(email) = LOWER(%s)",
                  ((email or "").strip(),))
    return None if df.empty else df.iloc[0]


def sign_in(email, via):
    """Match the email to Members.email. Returns an error message, or None on success."""
    row = find_member(email)
    if row is None:
        return f"No CampusSphere member uses the email {email}."
    if row.membership_status == "Inactive":
        return "This account is Inactive (archived), so it cannot sign in."
    st.session_state["member_id"] = int(row.member_id)
    st.session_state["via"] = via
    return None


def sign_out():
    via = st.session_state.pop("via", None)
    st.session_state.pop("member_id", None)
    if via == "microsoft" and st.user.is_logged_in:
        st.logout()
    st.rerun()


def current_user():
    """The signed-in member with their roles, read fresh from the database on every page load."""
    mid = st.session_state.get("member_id")
    if mid is None:
        return None
    me = safe_query("SELECT member_id, first_name, last_name, email, system_role, membership_status "
                    "FROM Members WHERE member_id = %s", (mid,))
    if me.empty or me.iloc[0].membership_status == "Inactive":
        st.session_state.pop("member_id", None)
        return None
    me = me.iloc[0]
    admin = safe_query("SELECT club_id FROM Club_Memberships WHERE member_id = %s AND status = 'Active' "
                       "AND club_role IN ('Club_Admin', 'President')", (mid,))
    org = safe_query("SELECT event_id FROM Event_Organizers WHERE organizer_member_id = %s", (mid,))
    return {
        "id": int(me.member_id),
        "name": f"{me.first_name} {me.last_name}",
        "email": me.email,
        "status": me.membership_status,
        "is_student": me.system_role == "Student",
        "is_uadmin": me.system_role == "University_Admin",
        "admin_clubs": [int(x) for x in admin.club_id],
        "org_events": [int(x) for x in org.event_id],
    }


def role_labels(u):
    labels = ["University Admin"] if u["is_uadmin"] else ["Student"]
    if u["admin_clubs"]:
        labels.append("Club admin")
    if u["org_events"]:
        labels.append("Event organizer")
    return ", ".join(labels)


DEMO_ACCOUNTS = [
    ("Student (Outdoor Club member)", "arda.bulut@ogr.halic.edu.tr"),
    ("Club admin (President, Outdoor Club)", "defne.erdem@ogr.halic.edu.tr"),
    ("Club admin (President, IEEE)", "ayse.demir@ogr.halic.edu.tr"),
    ("Event organizer (Outdoor Club events)", "efe.tekin@ogr.halic.edu.tr"),
    ("University Admin", "seda.yilmaz@halic.edu.tr"),
    ("Suspended student", "kerem.polat@ogr.halic.edu.tr"),
]


def page_sign_in():
    st.title("🎓 CampusSphere")
    st.caption("University Club & Event Management")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Sign in")
        ms_email = st.session_state.get("ms_rejected")
        if microsoft_configured():
            if st.button("Sign in with Microsoft (university account)", type="primary"):
                st.login("microsoft")
            if ms_email:
                st.error(f"Microsoft verified {ms_email}, but no active CampusSphere member uses that email. "
                         "Ask a club admin to add you, or sign out of Microsoft and try another account.")
                if st.button("Sign out of Microsoft"):
                    st.session_state.pop("ms_rejected", None)
                    st.logout()
            st.caption("Or sign in with your university email below.")
        with st.form("email_sign_in"):
            email = st.text_input("University email")
            if st.form_submit_button("Sign in", type="secondary" if microsoft_configured() else "primary"):
                err = sign_in(email, "email")
                if err:
                    st.error(err)
                else:
                    st.rerun()
        st.caption("Sign-in matches your email to Members.email, as planned in Assignment 1. "
                   "CampusSphere stores no passwords.")
    with right:
        st.subheader("Demo accounts")
        st.caption("Sample members from 02_data_seed.sql, one per role.")
        labels = {f"{role}: {email}": email for role, email in DEMO_ACCOUNTS}
        pick = st.selectbox("Account", list(labels), key="demo_pick")
        if st.button("Sign in as this account"):
            err = sign_in(labels[pick], "email")
            if err:
                st.error(err)
            else:
                st.rerun()


# ---------------------------------------------------------------- pages
def page_dashboard(u):
    st.header("Live Analytics Dashboard")
    st.caption("Every number below is computed by MySQL from the views v_club_participation, "
               "v_event_capacity_and_attendance at the moment the page loads.")
    k = safe_query("""
        SELECT (SELECT COUNT(*) FROM Members WHERE membership_status = 'Active')            AS active_members,
               (SELECT COUNT(*) FROM Clubs WHERE is_active)                                AS active_clubs,
               (SELECT COUNT(*) FROM Events WHERE event_status = 'Published')              AS open_events,
               (SELECT COUNT(*) FROM Registrations WHERE registration_status = 'Active')   AS active_registrations,
               (SELECT ROUND(100 * SUM(attended_count) / NULLIF(SUM(active_registrations), 0), 1)
                  FROM v_event_capacity_and_attendance WHERE event_status = 'Completed')   AS attendance_rate
    """).iloc[0]
    c = st.columns(5)
    c[0].metric("Active members", int(k.active_members))
    c[1].metric("Active clubs", int(k.active_clubs))
    c[2].metric("Open events", int(k.open_events))
    c[3].metric("Active registrations", int(k.active_registrations))
    c[4].metric("Attendance rate (completed events)", f"{k.attendance_rate or 0}%")

    left, right = st.columns(2)
    clubs = safe_query("SELECT club_code, club_name, completed_events, open_events, cancelled_events, "
                       "completed_active_registrations, total_attended, total_absent, attendance_rate_pct "
                       "FROM v_club_participation ORDER BY club_code")
    with left:
        st.subheader("Attendance rate by club")
        data = clubs.dropna(subset=["attendance_rate_pct"]).copy()
        data["attendance_rate_pct"] = data["attendance_rate_pct"].astype(float)
        st.altair_chart(alt.Chart(data).mark_bar().encode(
            x=alt.X("attendance_rate_pct:Q", title="Attendance rate (%)", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("club_code:N", sort="-x", title=None),
            tooltip=["club_name", "total_attended", "total_absent", "attendance_rate_pct"]),
            width="stretch")
    events = safe_query("SELECT event_id, title, max_capacity, active_registrations, available_capacity "
                        "FROM v_event_capacity_and_attendance WHERE event_status = 'Published' ORDER BY event_datetime")
    with right:
        st.subheader("Seats taken in open events")
        long = events.melt(id_vars=["title"], value_vars=["active_registrations", "available_capacity"],
                           var_name="seats", value_name="count")
        long["seats"] = long["seats"].map({"active_registrations": "Taken", "available_capacity": "Free"})
        long["count"] = long["count"].astype(int)
        st.altair_chart(alt.Chart(long).mark_bar().encode(
            x=alt.X("count:Q", stack="zero", title="Seats"),
            y=alt.Y("title:N", title=None, axis=alt.Axis(labelLimit=220)),
            color=alt.Color("seats:N", scale=alt.Scale(domain=["Taken", "Free"], range=["#4C78A8", "#D5DEEA"]),
                            legend=alt.Legend(title=None, orient="bottom")),
            tooltip=["title", "seats", "count"]), width="stretch")

    st.subheader("Club participation (v_club_participation)")
    st.dataframe(clubs, hide_index=True, width="stretch")
    st.subheader("Most active members")
    st.dataframe(safe_query("""
        SELECT CONCAT(m.first_name, ' ', m.last_name) AS member_name, m.department,
               COUNT(DISTINCT CASE WHEN r.registration_status = 'Active' THEN r.registration_id END) AS active_registrations,
               COUNT(DISTINCT CASE WHEN r.registration_status = 'Cancelled' THEN r.registration_id END) AS cancelled_registrations,
               COUNT(DISTINCT CASE WHEN a.attendance_status = 'Attended' THEN a.attendance_id END) AS events_attended
        FROM Members m
        LEFT JOIN Registrations r      ON r.member_id = m.member_id
        LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
        GROUP BY m.member_id, m.first_name, m.last_name, m.department
        HAVING active_registrations > 0
        ORDER BY events_attended DESC, active_registrations DESC LIMIT 10"""),
                 hide_index=True, width="stretch")


def page_members(u):
    st.header("Members")
    flash()
    tab_list, tab_new, tab_edit, tab_del = st.tabs(["List", "Add member", "Edit / archive", "Delete"])
    with tab_list:
        term = st.text_input("Search by name, email or student number")
        status = st.multiselect("Status", ["Active", "Inactive", "Suspended"], default=["Active", "Inactive", "Suspended"])
        like = f"%{term}%"
        df = safe_query(
            "SELECT member_id, student_number, first_name, last_name, email, phone, department, join_date, "
            "system_role, membership_status FROM Members "
            "WHERE (CONCAT(first_name, ' ', last_name) LIKE %s OR email LIKE %s OR student_number LIKE %s) "
            f"AND membership_status IN ({in_list(status)}) ORDER BY member_id",
            [like, like, like, *status])
        st.dataframe(df, hide_index=True, width="stretch")
        st.caption(f"{len(df)} members")
    with tab_new:
        with st.form("new_member", clear_on_submit=False):
            c1, c2 = st.columns(2)
            sn = c1.text_input("Student number *")
            email = c2.text_input("University email *")
            fn = c1.text_input("First name *")
            ln = c2.text_input("Last name *")
            dept = c1.text_input("Department *")
            phone = c2.text_input("Phone (optional)")
            if st.form_submit_button("Create member"):
                run(lambda: db.execute((
                    "INSERT INTO Members (student_number, first_name, last_name, email, phone, department, join_date) "
                    "VALUES (%s, %s, %s, %s, %s, %s, CURDATE())",
                    (sn.strip(), fn, ln, email.strip(), phone.strip() or None, dept))),
                    f"Member {fn} {ln} created.")
        st.caption("New accounts are Students. University_Admin accounts are created by the university.")
    with tab_edit:
        m = members_df()
        choice = st.selectbox("Member", list(options(m, "member_id", "label")), key="edit_member")
        if choice:
            mid = options(m, "member_id", "label")[choice]
            row = safe_query("SELECT * FROM Members WHERE member_id = %s", (mid,)).iloc[0]
            with st.form("edit_member_form"):
                c1, c2 = st.columns(2)
                email = c1.text_input("Email", row.email)
                phone = c2.text_input("Phone", row.phone or "")
                dept = c1.text_input("Department", row.department)
                status = c2.selectbox("Membership status", ["Active", "Inactive", "Suspended"],
                                      index=["Active", "Inactive", "Suspended"].index(row.membership_status))
                if st.form_submit_button("Save changes"):
                    run(lambda: db.execute((
                        "UPDATE Members SET email = %s, phone = %s, department = %s, membership_status = %s "
                        "WHERE member_id = %s", (email.strip(), phone.strip() or None, dept, status, mid))),
                        "Member updated.")
            st.info("Archiving = setting the status to Inactive. History (registrations, attendance) is kept (BR-12).")
    with tab_del:
        st.warning("Physical delete only works for a member with no club memberships, registrations or attendance. "
                   "Otherwise MySQL refuses it (ON DELETE RESTRICT, error 1451): archive the member instead.")
        m = members_df()
        choice = st.selectbox("Member to delete", list(options(m, "member_id", "label")), key="del_member")
        if st.button("Delete member", type="primary") and choice:
            mid = options(m, "member_id", "label")[choice]
            if mid == u["id"]:
                st.error("You cannot delete your own account.")
            else:
                run(lambda: db.execute(("DELETE FROM Members WHERE member_id = %s", (mid,))), "Member deleted.")


def page_club_members(u):
    st.header("Club members")
    flash()
    cl = clubs_df(None if u["is_uadmin"] else u["admin_clubs"])
    if not u["is_uadmin"]:
        st.caption("You manage the clubs where you are an Active Club_Admin or President (BR-11).")
    club = st.selectbox("Club", list(options(cl, "club_id", "label")), key="mem_club")
    cid = options(cl, "club_id", "label")[club]
    st.dataframe(safe_query("""
        SELECT cm.club_membership_id, CONCAT(m.first_name, ' ', m.last_name) AS member, m.email,
               cm.club_role, cm.status, cm.joined_club_date
        FROM Club_Memberships cm JOIN Members m ON m.member_id = cm.member_id
        WHERE cm.club_id = %s ORDER BY FIELD(cm.club_role, 'President', 'Club_Admin', 'Event_Organizer', 'Member'),
              m.first_name""", (cid,)), hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Add a member to this club**")
        m = safe_query("SELECT member_id, CONCAT(first_name, ' ', last_name, ' (', student_number, ')') AS label "
                       "FROM Members WHERE system_role = 'Student' AND member_id NOT IN "
                       "(SELECT member_id FROM Club_Memberships WHERE club_id = %s) ORDER BY first_name, last_name", (cid,))
        who = st.selectbox("Student", list(options(m, "member_id", "label")), key="add_cm_member")
        role = st.selectbox("Role", ["Member", "Event_Organizer", "Club_Admin", "President"], key="add_cm_role")
        if st.button("Add to club") and who:
            run(lambda: db.execute(("INSERT INTO Club_Memberships (club_id, member_id, club_role, joined_club_date) VALUES (%s, %s, %s, CURDATE())",
                                    (cid, options(m, "member_id", "label")[who], role))), "Member added to the club.")
    with c2:
        st.markdown("**Change role or status**")
        cm = safe_query("SELECT cm.club_membership_id, cm.member_id, CONCAT(m.first_name, ' ', m.last_name, ' - ', "
                        "cm.club_role, ' (', cm.status, ')') AS label FROM Club_Memberships cm JOIN Members m USING (member_id) "
                        "WHERE cm.club_id = %s ORDER BY m.first_name", (cid,))
        if not cm.empty:
            sel = st.selectbox("Membership", list(options(cm, "club_membership_id", "label")), key="cm_sel")
            new_role = st.selectbox("New role", ["Member", "Event_Organizer", "Club_Admin", "President"], key="cm_role")
            new_status = st.selectbox("New status", ["Active", "Alumni", "Revoked"], key="cm_status")
            if st.button("Update membership"):
                cmid = options(cm, "club_membership_id", "label")[sel]
                if int(cm.loc[cm.club_membership_id == cmid, "member_id"].iloc[0]) == u["id"] and not u["is_uadmin"]:
                    st.error("You cannot change your own role or status. Ask another admin of the club.")
                else:
                    run(lambda: db.execute(("UPDATE Club_Memberships SET club_role = %s, status = %s "
                                            "WHERE club_membership_id = %s", (new_role, new_status, cmid))),
                        "Membership updated. Alumni / Revoked keeps the history (soft delete).")


def page_clubs(u):
    st.header("Clubs")
    flash()
    tab_list, tab_new, tab_edit = st.tabs(["Clubs", "Add club", "Edit / archive club"])
    with tab_list:
        st.dataframe(safe_query("""
            SELECT c.club_id, c.club_code, c.club_name, c.category,
                   (SELECT COUNT(*) FROM Club_Memberships cm WHERE cm.club_id = c.club_id AND cm.status = 'Active') AS active_members,
                   c.founded_date, c.is_active
            FROM Clubs c ORDER BY c.club_code"""), hide_index=True, width="stretch")
    with tab_new:
        with st.form("new_club"):
            c1, c2 = st.columns(2)
            code = c1.text_input("Club code *")
            name = c2.text_input("Club name *")
            cat = c1.selectbox("Category (one umbrella category per club)",
                               ["Academic", "Cultural", "Sports", "Volunteering", "Technology", "Arts"])
            founded = c2.date_input("Founded", date.today())
            desc = st.text_area("Description")
            if st.form_submit_button("Create club"):
                run(lambda: db.execute(("INSERT INTO Clubs (club_code, club_name, category, description, founded_date) "
                                        "VALUES (%s, %s, %s, %s, %s)",
                                        (code.strip(), name.strip(), cat, desc or None, founded))),
                    f"Club {code} created. Appoint its President on the Club members page.")
    with tab_edit:
        cl = clubs_df()
        club = st.selectbox("Club", list(options(cl, "club_id", "label")), key="edit_club")
        cid = options(cl, "club_id", "label")[club]
        row = safe_query("SELECT * FROM Clubs WHERE club_id = %s", (cid,)).iloc[0]
        with st.form("edit_club_form"):
            name = st.text_input("Club name", row.club_name)
            desc = st.text_area("Description", row.description or "")
            active = st.checkbox("Club is active (untick to archive)", bool(row.is_active))
            if st.form_submit_button("Save club"):
                run(lambda: db.execute(("UPDATE Clubs SET club_name = %s, description = %s, is_active = %s "
                                        "WHERE club_id = %s", (name.strip(), desc or None, active, cid))),
                    "Club updated.")


def page_events(u):
    st.header("Events")
    flash()
    mine = u["admin_clubs"]
    st.caption("Only the events of the clubs where you are an Active Club_Admin or President (BR-11).")
    tab_list, tab_new, tab_status, tab_org, tab_del = st.tabs(
        ["Events", "Create event", "Publish / complete / cancel", "Organizers", "Delete draft"])
    with tab_list:
        st.dataframe(safe_query(f"""
            SELECT v.event_id, v.title, c.club_code AS club, ve.venue_name AS venue, v.event_datetime,
                   v.registration_deadline, v.event_status, v.max_capacity, v.active_registrations,
                   v.available_capacity, v.attended_count, v.absent_count, v.not_marked_count
            FROM v_event_capacity_and_attendance v
            JOIN Events e  ON e.event_id  = v.event_id
            JOIN Clubs c   ON c.club_id   = e.club_id
            JOIN Venues ve ON ve.venue_id = e.venue_id
            WHERE e.club_id IN ({in_list(mine)})
            ORDER BY v.event_datetime""", mine), hide_index=True, width="stretch")
    with tab_new:
        cl = clubs_df(mine)
        club = st.selectbox("Host club", list(options(cl, "club_id", "label")), key="ev_club")
        cid = options(cl, "club_id", "label")[club]
        venues = safe_query("SELECT venue_id, CONCAT(venue_name, ' (', physical_capacity, ' seats)') AS label, "
                            "physical_capacity FROM Venues WHERE is_accessible ORDER BY venue_name")
        club_active = safe_query("SELECT is_active FROM Clubs WHERE club_id = %s", (cid,))
        if not club_active.empty and not bool(club_active.iloc[0]["is_active"]):
            st.warning("This club is archived (is_active = FALSE), so it cannot host new events.")
        else:
            with st.form("new_event"):
                title = st.text_input("Title *")
                c1, c2 = st.columns(2)
                venue = c1.selectbox("Venue", list(options(venues, "venue_id", "label")))
                cap = c2.number_input("Max capacity", value=30, step=1)
                ed = c1.date_input("Event date", date.today() + timedelta(days=30))
                et = c2.time_input("Event time", time(14, 0))
                dd = c1.date_input("Registration deadline (date)", date.today() + timedelta(days=27))
                dt = c2.time_input("Registration deadline (time)", time(23, 59))
                desc = st.text_area("Description")
                st.caption(f"Created by: {u['name']} (stored in created_by_admin_id)")
                if st.form_submit_button("Create event (as Draft)"):
                    room = int(venues.loc[venues["label"] == venue, "physical_capacity"].iloc[0])
                    note = (f" Warning: max capacity {int(cap)} is larger than the room ({room} seats); "
                            "check the venue." if int(cap) > room else "")
                    run(lambda: db.execute((
                        "INSERT INTO Events (club_id, venue_id, created_by_admin_id, title, description, "
                        "event_datetime, registration_deadline, max_capacity) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (cid, options(venues, "venue_id", "label")[venue], u["id"],
                         title, desc or None, datetime.combine(ed, et), datetime.combine(dd, dt), int(cap)))),
                        f"Event '{title}' created as Draft.{note}")
    with tab_status:
        ev = events_df(mine, "e.event_status IN ('Draft', 'Published')")
        if ev.empty:
            st.info("No Draft or Published events.")
        else:
            choice = st.selectbox("Event", list(options(ev, "event_id", "label")), key="status_ev")
            eid = options(ev, "event_id", "label")[choice]
            c1, c2, c3 = st.columns(3)
            if c1.button("Publish"):
                run(lambda: db.execute(("UPDATE Events SET event_status = 'Published' WHERE event_id = %s", (eid,))),
                    "Event published.")
            if c2.button("Mark Completed"):
                run(lambda: db.execute(("UPDATE Events SET event_status = 'Completed' WHERE event_id = %s", (eid,))),
                    "Event marked Completed.")
            if c3.button("Cancel event", type="primary"):
                run(lambda: db.call_cancel_event(eid, u["id"]),
                    "Event cancelled; all its active registrations were cancelled in the same transaction.")
            st.caption("Allowed: Draft → Published / Cancelled, Published → Completed / Cancelled. "
                       "Anything else is refused by the trigger trg_before_event_update (BR-09). "
                       "Cancelling runs CALL cancel_event(event, you).")
    with tab_org:
        ev = events_df(mine, "e.event_status IN ('Draft', 'Published')")
        if ev.empty:
            st.info("No Draft or Published events.")
        else:
            choice = st.selectbox("Event", list(options(ev, "event_id", "label")), key="org_ev")
            eid = options(ev, "event_id", "label")[choice]
            orgs = safe_query("""
                SELECT eo.assignment_id, CONCAT(m.first_name, ' ', m.last_name) AS organizer,
                       eo.organizer_role, eo.assigned_at
                FROM Event_Organizers eo JOIN Members m ON m.member_id = eo.organizer_member_id
                WHERE eo.event_id = %s ORDER BY eo.assigned_at""", (eid,))
            st.dataframe(orgs, hide_index=True, width="stretch")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Assign an organizer**")
                cand = safe_query("""
                    SELECT m.member_id, CONCAT(m.first_name, ' ', m.last_name, ' (', cm.club_role, ')') AS label
                    FROM Events e
                    JOIN Club_Memberships cm ON cm.club_id = e.club_id AND cm.status = 'Active'
                    JOIN Members m ON m.member_id = cm.member_id
                    WHERE e.event_id = %s
                      AND m.member_id NOT IN (SELECT organizer_member_id FROM Event_Organizers WHERE event_id = %s)
                    ORDER BY FIELD(cm.club_role, 'Event_Organizer', 'Club_Admin', 'President', 'Member'),
                             m.first_name""", (eid, eid))
                who = st.selectbox("Club member", list(options(cand, "member_id", "label")), key="org_who")
                role = st.text_input("Organizer role", "Check-in Officer", key="org_role")
                if st.button("Assign organizer") and who:
                    run(lambda: db.execute(("INSERT INTO Event_Organizers (event_id, organizer_member_id, organizer_role) "
                                            "VALUES (%s, %s, %s)", (eid, options(cand, "member_id", "label")[who], role))),
                        "Organizer assigned.")
            with c2:
                st.markdown("**Change role or remove**")
                if orgs.empty:
                    st.info("No organizers assigned yet.")
                else:
                    labels = {f"{r.organizer} - {r.organizer_role}": r.assignment_id for r in orgs.itertuples()}
                    sel = st.selectbox("Assignment", list(labels), key="org_sel")
                    new_role = st.text_input("New role", key="org_new_role")
                    b1, b2 = st.columns(2)
                    if b1.button("Update role") and new_role.strip():
                        run(lambda: db.execute(("UPDATE Event_Organizers SET organizer_role = %s WHERE assignment_id = %s",
                                                (new_role.strip(), labels[sel]))), "Role updated.")
                    if b2.button("Remove organizer"):
                        run(lambda: db.execute(("DELETE FROM Event_Organizers WHERE assignment_id = %s", (labels[sel],))),
                            "Organizer removed.")
    with tab_del:
        st.warning("Only an event with no registrations can be deleted (ON DELETE RESTRICT). Its organizer "
                   "assignments are removed automatically (ON DELETE CASCADE). Other events should be cancelled.")
        ev = events_df(mine)
        choice = st.selectbox("Event to delete", list(options(ev, "event_id", "label")), key="del_ev")
        if st.button("Delete event", type="primary") and choice:
            run(lambda: db.execute(("DELETE FROM Events WHERE event_id = %s", (options(ev, "event_id", "label")[choice],))),
                "Event deleted.")


def page_browse(u):
    st.header("Events open for registration")
    flash()
    mid = u["id"]
    ev = safe_query("""
        SELECT v.event_id, v.title, c.club_code AS club, ve.venue_name AS venue, v.event_datetime,
               v.registration_deadline, v.available_capacity AS seats_left, v.max_capacity,
               IF(cm.status = 'Active', 'Yes', 'No') AS my_club,
               IF(r.registration_id IS NULL, '', 'Registered') AS me
        FROM v_event_capacity_and_attendance v
        JOIN Events e  ON e.event_id  = v.event_id
        JOIN Clubs c   ON c.club_id   = e.club_id
        JOIN Venues ve ON ve.venue_id = e.venue_id
        LEFT JOIN Club_Memberships cm ON cm.club_id = e.club_id AND cm.member_id = %s
        LEFT JOIN Registrations r ON r.event_id = e.event_id AND r.member_id = %s AND r.registration_status = 'Active'
        WHERE v.event_status = 'Published'
        ORDER BY v.event_datetime""", (mid, mid))
    st.dataframe(ev.drop(columns=["event_id"]), hide_index=True, width="stretch")
    if ev.empty:
        st.info("No events are open right now.")
        return
    labels = {f"#{r.event_id} {r.title} ({r.seats_left} seats left)": r.event_id for r in ev.itertuples()}
    choice = st.selectbox("Event", list(labels), key="browse_ev")
    if st.button("Register", type="primary"):
        run(lambda: db.register(labels[choice], mid), "Registered successfully.")
    st.caption("Registration runs in one transaction: SELECT ... FOR UPDATE locks the event row, the active seats "
               "are counted, then the row is inserted. The database re-checks every rule: you must be an Active "
               "member of the host club (BR-04), there must be a free seat (BR-05), and you cannot hold two active "
               "registrations for one event (BR-06).")


def page_registrations(u):
    st.header("Registrations")
    flash()
    mine = u["admin_clubs"]
    tab_list, tab_cancel = st.tabs(["Registrations", "Cancel a registration"])
    with tab_list:
        ev = events_df(mine)
        choice = st.selectbox("Event", list(options(ev, "event_id", "label")), key="list_ev")
        if choice:
            st.dataframe(safe_query("""
                SELECT r.registration_id, CONCAT(m.first_name, ' ', m.last_name) AS student, m.email,
                       r.registered_at, r.registration_status, r.cancelled_at,
                       CONCAT(a.first_name, ' ', a.last_name) AS cancelled_by_admin, r.cancellation_reason
                FROM Registrations r
                JOIN Members m      ON m.member_id = r.member_id
                LEFT JOIN Members a ON a.member_id = r.cancelled_by_admin_id
                WHERE r.event_id = %s ORDER BY r.registered_at""", (options(ev, "event_id", "label")[choice],)),
                hide_index=True, width="stretch")
    with tab_cancel:
        regs = safe_query(f"""
            SELECT r.registration_id,
                   CONCAT('#', r.registration_id, ' ', m.first_name, ' ', m.last_name, ' - ', e.title,
                          IF(NOW() > e.registration_deadline, ' (after deadline)', '')) AS label
            FROM Registrations r JOIN Members m USING (member_id) JOIN Events e USING (event_id)
            WHERE r.registration_status = 'Active' AND e.event_status = 'Published'
              AND e.club_id IN ({in_list(mine)})
            ORDER BY e.event_datetime, m.first_name""", mine)
        if regs.empty:
            st.info("No active registrations for your clubs' open events.")
            return
        choice = st.selectbox("Registration", list(options(regs, "registration_id", "label")), key="cancel_reg")
        rid = options(regs, "registration_id", "label")[choice]
        reason = st.text_input("Reason (optional)")
        if st.button("Cancel registration", type="primary"):
            run(lambda: db.execute((
                "UPDATE Registrations SET registration_status = 'Cancelled', cancelled_at = NOW(), "
                "cancelled_by_admin_id = %s, cancellation_reason = %s WHERE registration_id = %s",
                (u["id"], reason or None, rid))), "Registration cancelled. The row is kept as history.")
        st.caption(f"The cancellation is recorded with you ({u['name']}) in cancelled_by_admin_id, which BR-07 "
                   "requires after the registration deadline.")


def page_attendance(u):
    st.header("Attendance check-in")
    flash()
    st.caption("Only the events you are assigned to in Event_Organizers (BR-11).")
    mine = u["org_events"]
    ev = safe_query(f"SELECT e.event_id, CONCAT('#', e.event_id, ' ', e.title, ' [', e.event_status, ']') AS label "
                    f"FROM Events e WHERE e.event_id IN ({in_list(mine)}) "
                    f"AND e.event_status IN ('Published', 'Completed') ORDER BY e.event_datetime", mine)
    if ev.empty:
        st.info("None of your assigned events is Published or Completed.")
        return
    choice = st.selectbox("Event", list(options(ev, "event_id", "label")), key="att_ev")
    eid = options(ev, "event_id", "label")[choice]
    roster = safe_query("""
        SELECT r.registration_id, CONCAT(m.first_name, ' ', m.last_name) AS student, m.student_number,
               a.attendance_id, a.attendance_status, a.check_in_datetime, a.verification_method
        FROM Registrations r
        JOIN Members m ON m.member_id = r.member_id
        LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
        WHERE r.event_id = %s AND r.registration_status = 'Active'
        ORDER BY m.first_name""", (eid,))
    st.dataframe(roster.drop(columns=["attendance_id"]), hide_index=True, width="stretch")
    unmarked = roster[roster.attendance_id.isna()]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Record attendance**")
        if unmarked.empty:
            st.info("Everyone on the roster has been marked.")
        else:
            who = st.selectbox("Student", unmarked.student.tolist(), key="att_who")
            status = st.radio("Status", ["Attended", "Absent"], horizontal=True)
            method = st.selectbox("Verification", ["QR_Scan", "Manual_Roster", "ID_Card"])
            if st.button("Save attendance", type="primary"):
                rid = int(unmarked.loc[unmarked.student == who, "registration_id"].iloc[0])
                run(lambda: db.execute((
                    "INSERT INTO Attendance_Records (registration_id, attendance_status, recorded_by_organizer_id, "
                    "verification_method) VALUES (%s, %s, %s, %s)",
                    (rid, status, u["id"], method))), f"{who}: {status}.")
    with c2:
        st.markdown("**Correct a record**")
        marked = roster[roster.attendance_id.notna()]
        if marked.empty:
            st.info("No attendance recorded yet.")
        else:
            who2 = st.selectbox("Student", marked.student.tolist(), key="att_fix")
            new = st.radio("Change to", ["Attended", "Absent"], horizontal=True, key="att_fix_status")
            if st.button("Update attendance"):
                aid = int(marked.loc[marked.student == who2, "attendance_id"].iloc[0])
                run(lambda: db.execute(("UPDATE Attendance_Records SET attendance_status = %s WHERE attendance_id = %s",
                                        (new, aid))), "Attendance updated.")
    st.caption("Recorded by you (recorded_by_organizer_id). The trigger trg_before_attendance_insert refuses "
               "attendance before the event starts or for a cancelled registration (BR-08).")


QUERIES = {
    'Q1. Club leaderboard: attendance rate per club, ranked (window function RANK).': """
SELECT club_name,
       completed_events,
       total_attended,
       attendance_rate_pct,
       RANK() OVER (ORDER BY attendance_rate_pct DESC) AS club_rank
FROM v_club_participation
WHERE completed_events > 0""",
    'Q2. Most engaged students overall (CTE + DENSE_RANK): events attended, clubs they attended with, and their rank.': """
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
LIMIT 10""",
    'Q3. Registration growth: registrations per week with a running total (window SUM ... OVER ORDER BY).': """
SELECT YEARWEEK(registered_at, 3)                                AS iso_week,
       MIN(DATE(registered_at))                                  AS week_start,
       COUNT(*)                                                  AS new_registrations,
       SUM(COUNT(*)) OVER (ORDER BY YEARWEEK(registered_at, 3))  AS running_total
FROM Registrations
GROUP BY YEARWEEK(registered_at, 3)
ORDER BY iso_week""",
    'Q4. Events that are almost full (>= 80% of capacity) - capacity planning (BR-05, BR-10).': """
SELECT title,
       event_datetime,
       max_capacity,
       active_registrations,
       available_capacity,
       ROUND(100 * active_registrations / max_capacity, 1) AS fill_pct
FROM v_event_capacity_and_attendance
WHERE event_status = 'Published'
  AND active_registrations >= 0.8 * max_capacity
ORDER BY fill_pct DESC""",
    'Q5. No-show analysis: members registered for 2+ completed events and their absence rate, compared with the overall average (CTE + window AVG).': """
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
ORDER BY absence_pct DESC""",
    'Q6. Clubs and active member distribution by category (GROUP_CONCAT + LEFT JOIN).': """
SELECT c.category,
       COUNT(DISTINCT c.club_id)                                            AS club_count,
       GROUP_CONCAT(DISTINCT c.club_code ORDER BY c.club_code SEPARATOR ', ') AS clubs,
       COUNT(DISTINCT CASE WHEN cm.status = 'Active' THEN cm.member_id END) AS active_members
FROM Clubs c
LEFT JOIN Club_Memberships cm ON cm.club_id = c.club_id
GROUP BY c.category
ORDER BY active_members DESC, c.category""",
    'Q7. KVKK / GDPR PII-masked member directory (read-only reporting compliance).': """
SELECT member_id,
       masked_student_number,
       masked_full_name,
       masked_email,
       masked_phone,
       department,
       membership_status
FROM v_members_masked
ORDER BY member_id
LIMIT 10""",
}


def page_sql(u):
    st.header("Key SQL queries (live)")
    st.caption("Runs the selected query on the live database. Used in the presentation to execute key SQL.")
    name = st.selectbox("Query", list(QUERIES))
    sql = st.text_area("SQL (read-only queries)", QUERIES[name].strip(), height=260, key=name)
    if st.button("Run query", type="primary"):
        if not sql.strip().upper().startswith(("SELECT", "WITH")):
            st.error("Only SELECT / WITH queries can be run here. Use the other pages to change data.")
        else:
            try:
                df = db.query(sql)
                st.dataframe(df, hide_index=True, width="stretch")
                st.caption(f"{len(df)} rows")
            except db.DbError as e:
                show_error(e)


def page_profile(u):
    st.header("My profile")
    flash()
    mid = u["id"]
    me = safe_query("SELECT * FROM Members WHERE member_id = %s", (mid,)).iloc[0]
    c = st.columns(4)
    c[0].metric("Status", me.membership_status)
    c[1].metric("Department", me.department)
    act = safe_query("""
        SELECT COUNT(DISTINCT CASE WHEN r.registration_status = 'Active' THEN r.registration_id END) AS active_registrations,
               COUNT(DISTINCT CASE WHEN a.attendance_status = 'Attended' THEN a.attendance_id END) AS events_attended
        FROM Registrations r
        LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
        WHERE r.member_id = %s""", (mid,)).iloc[0]
    c[2].metric("Active registrations", int(act.active_registrations))
    c[3].metric("Events attended", int(act.events_attended))
    st.subheader("My clubs")
    st.dataframe(safe_query("SELECT c.club_name, cm.club_role, cm.status, cm.joined_club_date "
                            "FROM Club_Memberships cm JOIN Clubs c ON c.club_id = cm.club_id "
                            "WHERE cm.member_id = %s ORDER BY c.club_name", (mid,)),
                 hide_index=True, width="stretch")
    st.subheader("My registrations")
    regs = safe_query("""
        SELECT r.registration_id, e.title, e.event_datetime, e.event_status, r.registration_status,
               COALESCE(a.attendance_status, IF(e.event_status = 'Completed' AND r.registration_status = 'Active',
                        'Not marked', '')) AS attendance,
               e.registration_deadline
        FROM Registrations r
        JOIN Events e ON e.event_id = r.event_id
        LEFT JOIN Attendance_Records a ON a.registration_id = r.registration_id
        WHERE r.member_id = %s ORDER BY e.event_datetime DESC""", (mid,))
    st.dataframe(regs.drop(columns=["registration_id", "registration_deadline"]), hide_index=True,
                 width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Cancel one of my registrations**")
        open_regs = regs[(regs.registration_status == "Active") & (regs.event_status == "Published")]
        if open_regs.empty:
            st.info("No active registrations for upcoming events.")
        else:
            sel = st.selectbox("Registration", open_regs.title.tolist(), key="my_cancel")
            if st.button("Cancel my registration"):
                rid = int(open_regs.loc[open_regs.title == sel, "registration_id"].iloc[0])
                run(lambda: db.execute((
                    "UPDATE Registrations SET registration_status = 'Cancelled', cancelled_at = NOW(), "
                    "cancellation_reason = 'Cancelled by the student' WHERE registration_id = %s AND member_id = %s",
                    (rid, mid))), "Registration cancelled.")
            st.caption("After the deadline only a club admin may cancel (BR-07): the trigger refuses it here.")
    with c2:
        st.markdown("**Update my phone number**")
        phone = st.text_input("Phone", me.phone or "", key="my_phone")
        if st.button("Save phone"):
            run(lambda: db.execute(("UPDATE Members SET phone = %s WHERE member_id = %s", (phone.strip() or None, mid))),
                "Phone number saved.")
        st.caption("Name and email come from the university and cannot be changed here.")


def page_venues(u):
    st.header("Venues")
    flash()
    tab_list, tab_new, tab_edit, tab_del = st.tabs(["Venues", "Add venue", "Edit / archive", "Delete"])
    with tab_list:
        st.dataframe(safe_query("""
            SELECT v.venue_id, v.venue_name, v.building_name, v.room_number, v.physical_capacity, v.is_accessible,
                   COUNT(e.event_id) AS events_booked
            FROM Venues v LEFT JOIN Events e ON e.venue_id = v.venue_id
            GROUP BY v.venue_id ORDER BY v.venue_name"""), hide_index=True, width="stretch")
    with tab_new:
        with st.form("new_venue"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Venue name *")
            building = c2.text_input("Building *")
            room = c1.text_input("Room *")
            cap = c2.number_input("Physical capacity", value=40, step=1)
            if st.form_submit_button("Create venue"):
                run(lambda: db.execute(("INSERT INTO Venues (venue_name, building_name, room_number, physical_capacity) "
                                        "VALUES (%s, %s, %s, %s)", (name.strip(), building.strip(), room.strip(), int(cap)))),
                    f"Venue {name} created.")
    venues = safe_query("SELECT venue_id, CONCAT(venue_name, ' (', building_name, ' ', room_number, ')') AS label "
                        "FROM Venues ORDER BY venue_name")
    with tab_edit:
        sel = st.selectbox("Venue", list(options(venues, "venue_id", "label")), key="edit_venue")
        vid = options(venues, "venue_id", "label")[sel]
        row = safe_query("SELECT * FROM Venues WHERE venue_id = %s", (vid,)).iloc[0]
        with st.form("edit_venue_form"):
            cap = st.number_input("Physical capacity", value=int(row.physical_capacity), step=1)
            ok = st.checkbox("Open for bookings (untick to archive)", bool(row.is_accessible))
            if st.form_submit_button("Save venue"):
                run(lambda: db.execute(("UPDATE Venues SET physical_capacity = %s, is_accessible = %s WHERE venue_id = %s",
                                        (int(cap), ok, vid))), "Venue updated.")
    with tab_del:
        st.warning("A venue that has events cannot be deleted (ON DELETE RESTRICT, error 1451). Archive it instead.")
        sel = st.selectbox("Venue to delete", list(options(venues, "venue_id", "label")), key="del_venue")
        if st.button("Delete venue", type="primary") and sel:
            run(lambda: db.execute(("DELETE FROM Venues WHERE venue_id = %s", (options(venues, "venue_id", "label")[sel],))),
                "Venue deleted.")


# ---------------------------------------------------------------- navigation
def pages_for(u):
    """Which pages a user sees, from their roles (BR-11)."""
    admin, uadmin, org = bool(u["admin_clubs"]), u["is_uadmin"], bool(u["org_events"])
    pages = {}
    if uadmin or admin:
        pages["Dashboard"] = page_dashboard
    if u["is_student"]:
        pages["Browse events"] = page_browse
        pages["My profile"] = page_profile
    if admin:
        pages["Members"] = page_members
    if admin or uadmin:
        pages["Club members"] = page_club_members
    if uadmin:
        pages["Clubs"] = page_clubs
        pages["Venues"] = page_venues
    if admin:
        pages["Events"] = page_events
        pages["Registrations"] = page_registrations
    if org:
        pages["Attendance"] = page_attendance
    if uadmin or admin:
        pages["SQL queries"] = page_sql
    return pages


st.sidebar.title("🎓 CampusSphere")
st.sidebar.caption("University Club & Event Management")
try:
    st.sidebar.caption(f"Connected to MySQL {db.scalar('SELECT VERSION()')} · database `{db.CONFIG['database']}`")
except db.DbError as e:
    st.sidebar.error("Not connected")
    show_error(e)
    st.stop()

# A finished Microsoft sign-in comes back here with a verified email.
if microsoft_configured() and st.user.is_logged_in and "member_id" not in st.session_state:
    ms_email = st.user.get("email") or st.user.get("preferred_username")
    if sign_in(ms_email, "microsoft"):
        st.session_state["ms_rejected"] = ms_email
    else:
        st.session_state.pop("ms_rejected", None)

user = current_user()
if user is None:
    page_sign_in()
    st.stop()

st.sidebar.markdown(f"**{user['name']}**  \n{user['email']}  \n_{role_labels(user)}_")
if user["status"] == "Suspended":
    st.sidebar.warning("Your account is Suspended: you cannot register for events (BR-04).")
if st.sidebar.button("Sign out"):
    sign_out()
PAGES = pages_for(user)
page = st.sidebar.radio("Go to", list(PAGES))
PAGES[page](user)
