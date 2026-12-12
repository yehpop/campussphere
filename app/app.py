"""CampusSphere: University Club & Event Management System.

A Streamlit client for the live MySQL database `campussphere`.
Run:  streamlit run app/app.py   (see README.md)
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


def members_df():
    return safe_query("SELECT member_id, CONCAT(first_name, ' ', last_name, ' (', student_number, ')') AS label, "
                      "membership_status FROM Members ORDER BY first_name, last_name")


def clubs_df():
    return safe_query("SELECT club_id, CONCAT(club_code, ' - ', club_name) AS label FROM Clubs ORDER BY club_code")


def events_df(where="1=1"):
    return safe_query(f"SELECT e.event_id, CONCAT('#', e.event_id, ' ', e.title, ' [', e.event_status, ']') AS label "
                      f"FROM Events e WHERE {where} ORDER BY e.event_datetime")


# ---------------------------------------------------------------- pages
def page_dashboard():
    st.header("Live Analytics Dashboard")
    st.caption("Every number below is computed by MySQL from the views v_club_participation, "
               "v_event_capacity_and_attendance and v_member_activity at the moment the page loads.")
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
    clubs = safe_query("SELECT club_code, club_name, events_held, active_registrations, attended_count, "
                       "absent_count, attendance_rate_pct FROM v_club_participation ORDER BY club_code")
    with left:
        st.subheader("Attendance rate by club")
        data = clubs.dropna(subset=["attendance_rate_pct"]).copy()
        data["attendance_rate_pct"] = data["attendance_rate_pct"].astype(float)
        st.altair_chart(alt.Chart(data).mark_bar().encode(
            x=alt.X("attendance_rate_pct:Q", title="Attendance rate (%)", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("club_code:N", sort="-x", title=None),
            tooltip=["club_name", "attended_count", "absent_count", "attendance_rate_pct"]),
            use_container_width=True)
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
            tooltip=["title", "seats", "count"]), use_container_width=True)

    st.subheader("Club participation (v_club_participation)")
    st.dataframe(clubs, hide_index=True, use_container_width=True)
    st.subheader("Most active members (v_member_activity)")
    st.dataframe(safe_query("SELECT member_name, department, active_registrations, cancelled_registrations, "
                            "events_attended, attendance_rate_pct FROM v_member_activity "
                            "ORDER BY events_attended DESC, active_registrations DESC LIMIT 10"),
                 hide_index=True, use_container_width=True)


def page_members():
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
            f"AND membership_status IN ({','.join(['%s'] * len(status)) or 'NULL'}) ORDER BY member_id",
            [like, like, like, *status])
        st.dataframe(df, hide_index=True, use_container_width=True)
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
            role = c1.selectbox("System role", ["Student", "University_Admin"])
            if st.form_submit_button("Create member"):
                run(lambda: db.execute((
                    "INSERT INTO Members (student_number, first_name, last_name, email, phone, department, system_role) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (sn.strip(), fn, ln, email.strip(), phone.strip() or None, dept, role))),
                    f"Member {fn} {ln} created.")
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
            run(lambda: db.execute(("DELETE FROM Members WHERE member_id = %s", (mid,))), "Member deleted.")


def page_clubs():
    st.header("Clubs & memberships")
    flash()
    tab_list, tab_new, tab_mem, tab_edit = st.tabs(["Clubs", "Add club", "Club members", "Edit club"])
    fields = safe_query("SELECT field_id, field_name FROM Fields ORDER BY field_name")
    with tab_list:
        st.dataframe(safe_query("""
            SELECT c.club_id, c.club_code, c.club_name, c.category,
                   GROUP_CONCAT(f.field_name ORDER BY f.field_name SEPARATOR ', ') AS fields,
                   (SELECT COUNT(*) FROM Club_Memberships cm WHERE cm.club_id = c.club_id AND cm.status = 'Active') AS active_members,
                   c.founded_date, c.is_active
            FROM Clubs c
            LEFT JOIN Club_Fields cf ON cf.club_id = c.club_id
            LEFT JOIN Fields f       ON f.field_id = cf.field_id
            GROUP BY c.club_id ORDER BY c.club_code"""), hide_index=True, use_container_width=True)
    with tab_new:
        with st.form("new_club"):
            c1, c2 = st.columns(2)
            code = c1.text_input("Club code *")
            name = c2.text_input("Club name *")
            cat = c1.selectbox("Category", ["Academic", "Cultural", "Sports", "Volunteering", "Technology", "Arts"])
            founded = c2.date_input("Founded", date.today())
            chosen = st.multiselect("Fields (a club can have several)", fields.field_name.tolist())
            desc = st.text_area("Description")
            if st.form_submit_button("Create club"):
                ids = [int(fields.loc[fields.field_name == f, "field_id"].iloc[0]) for f in chosen]
                stmts = [("INSERT INTO Clubs (club_code, club_name, category, description, founded_date) "
                          "VALUES (%s, %s, %s, %s, %s)", (code.strip(), name.strip(), cat, desc or None, founded))]
                stmts += [("INSERT INTO Club_Fields (club_id, field_id) VALUES (LAST_INSERT_ID(), %s)", (fid,))
                          for fid in ids[:1]]
                stmts += [("INSERT INTO Club_Fields (club_id, field_id) "
                           "SELECT club_id, %s FROM Clubs WHERE club_code = %s", (fid, code.strip())) for fid in ids[1:]]
                run(lambda: db.execute(stmts), f"Club {code} created.")
    with tab_mem:
        cl = clubs_df()
        club = st.selectbox("Club", list(options(cl, "club_id", "label")), key="mem_club")
        cid = options(cl, "club_id", "label")[club]
        st.dataframe(safe_query("""
            SELECT cm.club_membership_id, CONCAT(m.first_name, ' ', m.last_name) AS member, m.email,
                   cm.club_role, cm.status, cm.joined_club_date
            FROM Club_Memberships cm JOIN Members m ON m.member_id = cm.member_id
            WHERE cm.club_id = %s ORDER BY FIELD(cm.club_role, 'President', 'Club_Admin', 'Event_Organizer', 'Member'),
                  m.first_name""", (cid,)), hide_index=True, use_container_width=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Add a member to this club**")
            m = members_df()
            who = st.selectbox("Student", list(options(m, "member_id", "label")), key="add_cm_member")
            role = st.selectbox("Role", ["Member", "Event_Organizer", "Club_Admin", "President"], key="add_cm_role")
            if st.button("Add to club"):
                run(lambda: db.execute(("INSERT INTO Club_Memberships (club_id, member_id, club_role) VALUES (%s, %s, %s)",
                                        (cid, options(m, "member_id", "label")[who], role))), "Member added to the club.")
        with c2:
            st.markdown("**Change role or status**")
            cm = safe_query("SELECT cm.club_membership_id, CONCAT(m.first_name, ' ', m.last_name, ' - ', cm.club_role, "
                            "' (', cm.status, ')') AS label FROM Club_Memberships cm JOIN Members m USING (member_id) "
                            "WHERE cm.club_id = %s ORDER BY m.first_name", (cid,))
            if not cm.empty:
                sel = st.selectbox("Membership", list(options(cm, "club_membership_id", "label")), key="cm_sel")
                new_role = st.selectbox("New role", ["Member", "Event_Organizer", "Club_Admin", "President"], key="cm_role")
                new_status = st.selectbox("New status", ["Active", "Alumni", "Revoked"], key="cm_status")
                if st.button("Update membership"):
                    run(lambda: db.execute(("UPDATE Club_Memberships SET club_role = %s, status = %s "
                                            "WHERE club_membership_id = %s",
                                            (new_role, new_status, options(cm, "club_membership_id", "label")[sel]))),
                        "Membership updated.")
    with tab_edit:
        cl = clubs_df()
        club = st.selectbox("Club", list(options(cl, "club_id", "label")), key="edit_club")
        cid = options(cl, "club_id", "label")[club]
        row = safe_query("SELECT * FROM Clubs WHERE club_id = %s", (cid,)).iloc[0]
        current = safe_query("SELECT f.field_name FROM Club_Fields cf JOIN Fields f USING (field_id) WHERE cf.club_id = %s",
                             (cid,)).field_name.tolist()
        with st.form("edit_club_form"):
            name = st.text_input("Club name", row.club_name)
            desc = st.text_area("Description", row.description or "")
            active = st.checkbox("Club is active (untick to archive)", bool(row.is_active))
            chosen = st.multiselect("Fields", fields.field_name.tolist(), default=current)
            if st.form_submit_button("Save club"):
                ids = [int(fields.loc[fields.field_name == f, "field_id"].iloc[0]) for f in chosen]
                stmts = [("UPDATE Clubs SET club_name = %s, description = %s, is_active = %s WHERE club_id = %s",
                          (name.strip(), desc or None, active, cid)),
                         ("DELETE FROM Club_Fields WHERE club_id = %s", (cid,))]
                stmts += [("INSERT INTO Club_Fields (club_id, field_id) VALUES (%s, %s)", (cid, fid)) for fid in ids]
                run(lambda: db.execute(stmts), "Club updated.")


def page_events():
    st.header("Events")
    flash()
    tab_list, tab_new, tab_status, tab_org, tab_del = st.tabs(
        ["Events", "Create event", "Publish / complete / cancel", "Organizers", "Delete draft"])
    with tab_list:
        st.dataframe(safe_query("""
            SELECT v.event_id, v.title, c.club_code AS club, ve.venue_name AS venue, v.event_datetime,
                   v.registration_deadline, v.event_status, v.max_capacity, v.active_registrations,
                   v.available_capacity, v.attended_count, v.absent_count, v.not_marked_count
            FROM v_event_capacity_and_attendance v
            JOIN Events e  ON e.event_id  = v.event_id
            JOIN Clubs c   ON c.club_id   = e.club_id
            JOIN Venues ve ON ve.venue_id = e.venue_id
            ORDER BY v.event_datetime"""), hide_index=True, use_container_width=True)
    with tab_new:
        cl = clubs_df()
        club = st.selectbox("Host club", list(options(cl, "club_id", "label")), key="ev_club")
        cid = options(cl, "club_id", "label")[club]
        admins = safe_query("SELECT m.member_id, CONCAT(m.first_name, ' ', m.last_name, ' (', cm.club_role, ')') AS label "
                            "FROM Club_Memberships cm JOIN Members m USING (member_id) WHERE cm.club_id = %s "
                            "AND cm.status = 'Active' AND cm.club_role IN ('Club_Admin', 'President')", (cid,))
        venues = safe_query("SELECT venue_id, CONCAT(venue_name, ' (', physical_capacity, ' seats)') AS label "
                            "FROM Venues WHERE is_accessible ORDER BY venue_name")
        if admins.empty:
            st.warning("This club has no active Club_Admin or President, so nobody can create its events (BR-11).")
        else:
            with st.form("new_event"):
                title = st.text_input("Title *")
                c1, c2 = st.columns(2)
                admin = c1.selectbox("Created by (club admin)", list(options(admins, "member_id", "label")))
                venue = c2.selectbox("Venue", list(options(venues, "venue_id", "label")))
                ed = c1.date_input("Event date", date.today() + timedelta(days=30))
                et = c2.time_input("Event time", time(14, 0))
                dd = c1.date_input("Registration deadline (date)", date.today() + timedelta(days=27))
                dt = c2.time_input("Registration deadline (time)", time(23, 59))
                cap = c1.number_input("Max capacity", value=30, step=1)
                desc = st.text_area("Description")
                if st.form_submit_button("Create event (as Draft)"):
                    run(lambda: db.execute((
                        "INSERT INTO Events (club_id, venue_id, created_by_admin_id, title, description, "
                        "event_datetime, registration_deadline, max_capacity) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (cid, options(venues, "venue_id", "label")[venue], options(admins, "member_id", "label")[admin],
                         title, desc or None, datetime.combine(ed, et), datetime.combine(dd, dt), int(cap)))),
                        f"Event '{title}' created as Draft.")
    with tab_status:
        ev = events_df("e.event_status IN ('Draft', 'Published')")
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
            admins = safe_query("SELECT DISTINCT m.member_id, CONCAT(m.first_name, ' ', m.last_name) AS label "
                                "FROM Club_Memberships cm JOIN Members m USING (member_id) JOIN Events e ON e.club_id = cm.club_id "
                                "WHERE e.event_id = %s AND cm.status = 'Active' AND cm.club_role IN ('Club_Admin', 'President')",
                                (eid,))
            with c3:
                who = st.selectbox("Cancelling admin", list(options(admins, "member_id", "label")), key="cancel_admin")
                if st.button("Cancel event", type="primary") and who:
                    run(lambda: db.call_cancel_event(eid, options(admins, "member_id", "label")[who]),
                        "Event cancelled; all its active registrations were cancelled in the same transaction.")
            st.caption("Allowed: Draft → Published / Cancelled, Published → Completed / Cancelled. "
                       "Anything else is refused by the trigger trg_before_event_update (BR-09).")
    with tab_org:
        ev = events_df("e.event_status IN ('Draft', 'Published')")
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
            st.dataframe(orgs, hide_index=True, use_container_width=True)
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
        ev = events_df()
        choice = st.selectbox("Event to delete", list(options(ev, "event_id", "label")), key="del_ev")
        if st.button("Delete event", type="primary") and choice:
            run(lambda: db.execute(("DELETE FROM Events WHERE event_id = %s", (options(ev, "event_id", "label")[choice],))),
                "Event deleted.")


def page_registrations():
    st.header("Registrations")
    flash()
    tab_reg, tab_list, tab_cancel = st.tabs(["Register", "Registrations", "Cancel"])
    with tab_reg:
        st.caption("Registration runs in one transaction: SELECT ... FOR UPDATE locks the event row, the active "
                   "seats are counted, then the row is inserted and the trigger re-checks BR-04, BR-05 and BR-06.")
        ev = safe_query("SELECT v.event_id, CONCAT('#', v.event_id, ' ', v.title, ' - ', v.available_capacity, "
                        "' seats left') AS label FROM v_event_capacity_and_attendance v "
                        "WHERE v.event_status = 'Published' ORDER BY v.event_datetime")
        m = members_df()
        c1, c2 = st.columns(2)
        e_choice = c1.selectbox("Event", list(options(ev, "event_id", "label")), key="reg_ev")
        m_choice = c2.selectbox("Student", list(options(m, "member_id", "label")), key="reg_m")
        if st.button("Register", type="primary") and e_choice and m_choice:
            run(lambda: db.register(options(ev, "event_id", "label")[e_choice], options(m, "member_id", "label")[m_choice]),
                "Registered successfully.")
    with tab_list:
        ev = events_df()
        choice = st.selectbox("Event", list(options(ev, "event_id", "label")), key="list_ev")
        st.dataframe(safe_query("""
            SELECT r.registration_id, CONCAT(m.first_name, ' ', m.last_name) AS student, m.email,
                   r.registered_at, r.registration_status, r.cancelled_at,
                   CONCAT(a.first_name, ' ', a.last_name) AS cancelled_by_admin, r.cancellation_reason
            FROM Registrations r
            JOIN Members m      ON m.member_id = r.member_id
            LEFT JOIN Members a ON a.member_id = r.cancelled_by_admin_id
            WHERE r.event_id = %s ORDER BY r.registered_at""", (options(ev, "event_id", "label")[choice],)),
            hide_index=True, use_container_width=True)
    with tab_cancel:
        regs = safe_query("""
            SELECT r.registration_id, r.event_id,
                   CONCAT('#', r.registration_id, ' ', m.first_name, ' ', m.last_name, ' - ', e.title,
                          IF(NOW() > e.registration_deadline, ' (after deadline)', '')) AS label
            FROM Registrations r JOIN Members m USING (member_id) JOIN Events e USING (event_id)
            WHERE r.registration_status = 'Active' AND e.event_status = 'Published'
            ORDER BY e.event_datetime, m.first_name""")
        if regs.empty:
            st.info("No active registrations for open events.")
            return
        choice = st.selectbox("Registration", list(options(regs, "registration_id", "label")), key="cancel_reg")
        rid = options(regs, "registration_id", "label")[choice]
        reason = st.text_input("Reason (optional)")
        admins = safe_query("SELECT DISTINCT m.member_id, CONCAT(m.first_name, ' ', m.last_name) AS label "
                            "FROM Registrations r JOIN Events e USING (event_id) "
                            "JOIN Club_Memberships cm ON cm.club_id = e.club_id JOIN Members m ON m.member_id = cm.member_id "
                            "WHERE r.registration_id = %s AND cm.status = 'Active' "
                            "AND cm.club_role IN ('Club_Admin', 'President')", (rid,))
        as_admin = st.checkbox("Cancel as a club admin (required after the deadline, BR-07)")
        admin = st.selectbox("Admin", list(options(admins, "member_id", "label")), key="cancel_reg_admin") if as_admin else None
        if st.button("Cancel registration", type="primary"):
            admin_id = options(admins, "member_id", "label")[admin] if admin else None
            run(lambda: db.execute((
                "UPDATE Registrations SET registration_status = 'Cancelled', cancelled_at = NOW(), "
                "cancelled_by_admin_id = %s, cancellation_reason = %s WHERE registration_id = %s",
                (admin_id, reason or None, rid))), "Registration cancelled. The row is kept as history.")


def page_attendance():
    st.header("Attendance check-in")
    flash()
    ev = events_df("e.event_status IN ('Published', 'Completed')")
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
    st.dataframe(roster.drop(columns=["attendance_id"]), hide_index=True, use_container_width=True)
    orgs = safe_query("SELECT m.member_id, CONCAT(m.first_name, ' ', m.last_name, ' - ', eo.organizer_role) AS label "
                      "FROM Event_Organizers eo JOIN Members m ON m.member_id = eo.organizer_member_id "
                      "WHERE eo.event_id = %s", (eid,))
    if orgs.empty:
        st.warning("No organizer is assigned to this event, so nobody may record attendance (BR-11).")
        return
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
            org = st.selectbox("Recorded by (assigned organizer)", list(options(orgs, "member_id", "label")))
            if st.button("Save attendance", type="primary"):
                rid = int(unmarked.loc[unmarked.student == who, "registration_id"].iloc[0])
                run(lambda: db.execute((
                    "INSERT INTO Attendance_Records (registration_id, attendance_status, recorded_by_organizer_id, "
                    "verification_method) VALUES (%s, %s, %s, %s)",
                    (rid, status, options(orgs, "member_id", "label")[org], method))), f"{who}: {status}.")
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
    st.caption("The trigger trg_before_attendance_insert refuses attendance before the event starts or for a "
               "cancelled registration (BR-08). Try it on a Published event that has not started yet.")


QUERIES = {
    "Q1. Club leaderboard (RANK window function)": """
SELECT club_name, events_held, attended_count, attendance_rate_pct,
       RANK() OVER (ORDER BY attendance_rate_pct DESC) AS club_rank
FROM v_club_participation
WHERE events_held > 0""",
    "Q2. Most engaged students (CTE + DENSE_RANK)": """
WITH engagement AS (
    SELECT CONCAT(m.first_name, ' ', m.last_name) AS member_name, m.department,
           COUNT(*) AS events_attended, COUNT(DISTINCT e.club_id) AS clubs_attended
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
    "Q3. Weekly registrations with running total": """
SELECT YEARWEEK(registered_at, 3) AS iso_week, MIN(DATE(registered_at)) AS week_start,
       COUNT(*) AS new_registrations,
       SUM(COUNT(*)) OVER (ORDER BY YEARWEEK(registered_at, 3)) AS running_total
FROM Registrations
GROUP BY YEARWEEK(registered_at, 3)
ORDER BY iso_week""",
    "Q4. Clubs with fewer than 6 active members (GROUP BY + HAVING, LEFT JOIN)": """
SELECT c.club_code, c.club_name, COUNT(cm.club_membership_id) AS active_members
FROM Clubs c
LEFT JOIN Club_Memberships cm ON cm.club_id = c.club_id AND cm.status = 'Active'
GROUP BY c.club_id, c.club_code, c.club_name
HAVING COUNT(cm.club_membership_id) < 6
ORDER BY active_members""",
    "Q5. Clubs by academic field (M:N via Club_Fields)": """
SELECT f.field_name, GROUP_CONCAT(c.club_code ORDER BY c.club_code SEPARATOR ', ') AS clubs
FROM Fields f
LEFT JOIN Club_Fields cf ON cf.field_id = f.field_id
LEFT JOIN Clubs c        ON c.club_id   = cf.club_id
GROUP BY f.field_id, f.field_name
ORDER BY f.field_name""",
}


def page_sql():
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
                st.dataframe(df, hide_index=True, use_container_width=True)
                st.caption(f"{len(df)} rows")
            except db.DbError as e:
                show_error(e)


def page_profile():
    st.header("My profile")
    flash()
    st.caption("A student's own view. Without a login screen, pick the student you are acting as.")
    m = safe_query("SELECT member_id, CONCAT(first_name, ' ', last_name, ' (', student_number, ')') AS label "
                   "FROM Members WHERE system_role = 'Student' ORDER BY first_name, last_name")
    who = st.selectbox("Acting as", list(options(m, "member_id", "label")), key="me")
    mid = options(m, "member_id", "label")[who]
    me = safe_query("SELECT * FROM Members WHERE member_id = %s", (mid,)).iloc[0]
    c = st.columns(4)
    c[0].metric("Status", me.membership_status)
    c[1].metric("Department", me.department)
    act = safe_query("SELECT active_registrations, events_attended, attendance_rate_pct FROM v_member_activity "
                     "WHERE member_id = %s", (mid,)).iloc[0]
    c[2].metric("Active registrations", int(act.active_registrations))
    c[3].metric("Events attended", int(act.events_attended))
    st.subheader("My clubs")
    st.dataframe(safe_query("SELECT c.club_name, cm.club_role, cm.status, cm.joined_club_date "
                            "FROM Club_Memberships cm JOIN Clubs c ON c.club_id = cm.club_id "
                            "WHERE cm.member_id = %s ORDER BY c.club_name", (mid,)),
                 hide_index=True, use_container_width=True)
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
                 use_container_width=True)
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


def page_venues():
    st.header("Venues")
    flash()
    tab_list, tab_new, tab_edit, tab_del = st.tabs(["Venues", "Add venue", "Edit / archive", "Delete"])
    with tab_list:
        st.dataframe(safe_query("""
            SELECT v.venue_id, v.venue_name, v.building_name, v.room_number, v.physical_capacity, v.is_accessible,
                   COUNT(e.event_id) AS events_booked
            FROM Venues v LEFT JOIN Events e ON e.venue_id = v.venue_id
            GROUP BY v.venue_id ORDER BY v.venue_name"""), hide_index=True, use_container_width=True)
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


PAGES = {
    "Dashboard": page_dashboard,
    "My profile": page_profile,
    "Members": page_members,
    "Clubs & memberships": page_clubs,
    "Venues": page_venues,
    "Events": page_events,
    "Registrations": page_registrations,
    "Attendance": page_attendance,
    "SQL queries": page_sql,
}

st.sidebar.title("🎓 CampusSphere")
st.sidebar.caption("University Club & Event Management")
page = st.sidebar.radio("Go to", list(PAGES))
try:
    st.sidebar.caption(f"Connected to MySQL {db.scalar('SELECT VERSION()')} · database `{db.CONFIG['database']}`")
except db.DbError as e:
    st.sidebar.error("Not connected")
    show_error(e)
    st.stop()
PAGES[page]()
