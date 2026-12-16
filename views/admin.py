"""Administrator dashboard.

Sidebar pages
-------------
    Overview            - platform-wide KPI cards and Plotly charts
    Teacher Management  - create / edit / activate / reset every teacher account
    User Directory      - searchable, filterable directory of every account
    Manage Subjects     - create subjects / topics (schedule time, room, resource URL)
    Activity Log        - the audit trail of everything that happened on the platform
    Demo Data           - load the clearly-labelled demonstration dataset

Every number comes from SQLite through :mod:`database`; nothing is invented.
Accounts seeded for the demonstration are labelled ``DEMO`` and accounts created
inside the application are labelled ``LIVE`` so the two can never be confused.
"""

import re
import secrets
import string

import streamlit as st

import ai_engine as ai
import auth
import database as db
import demo_data
import styles
import ui
from i18n import t

NAV_ITEMS = (
    "Overview",
    "Teacher Management",
    "User Directory",
    "Manage Subjects",
    "Activity Log",
    "Demo Data",
)

#: Account roles in display order.
ROLE_ORDER = ("student", "teacher", "admin")


def _announce(title, message):
    """Admin -> All Roles fan-out.

    Every student and teacher receives the update, each with the ``link_tab``
    that exists in their own portal, so the notification opens the page where
    the new subject or topic has just appeared (Teachers -> Create Quiz,
    Students -> Take Quiz).
    """
    for student in db.list_users("student"):
        db.add_notification(student["id"], title, message, link_tab="Take Quiz")
    for teacher in db.list_users("teacher"):
        db.add_notification(teacher["id"], title, message, link_tab="Create Quiz")


# ------------------------------------------------------------------ navigation

def render_sidebar_nav():
    """Sidebar navigation for the Admin Dashboard (called from the app sidebar)."""
    st.markdown("### %s" % t("menu"))
    st.radio("Navigation", NAV_ITEMS, key="admin_nav", label_visibility="collapsed")


def render(user):
    """Draw the Administrator Dashboard for ``user``."""
    page = st.session_state.get("admin_nav", NAV_ITEMS[0])
    if page == "Teacher Management":
        _teacher_management(user)
    elif page == "User Directory":
        _directory(user)
    elif page == "Manage Subjects":
        _subjects(user)
    elif page == "Activity Log":
        _activity()
    elif page == "Demo Data":
        _demo(user)
    else:
        _overview()


# ------------------------------------------------------------ teacher management
#
# Everything a teacher can do starts here. Only the administrator creates these
# accounts; there is no public teacher registration. A new account is created
# with a temporary password and flagged ``must_change_password``, so the teacher
# is forced to choose a private password the first time they sign in.

def _generate_username(full_name, taken):
    """A unique username built from the teacher's name."""
    base = re.sub(r"[^a-z0-9]", "", (full_name or "teacher").lower()) or "teacher"
    candidate = base
    suffix = 1
    while candidate in taken:
        suffix += 1
        candidate = "%s%d" % (base, suffix)
    return candidate


def _generate_password():
    """A random temporary password (letters + digits, 10 characters)."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(10))


def _parse_class_names(text):
    """Split a free-text class list into clean names (comma or semicolon)."""
    return [
        part.strip()
        for part in (text or "").replace(";", ",").split(",")
        if part.strip()
    ]


def _teacher_management(user):
    ui.page_header(
        "Teacher Management",
        "Create and control every teacher account. Only the administrator can issue "
        "teacher logins - there is no public teacher registration.",
    )
    _teacher_credentials_notice()

    teachers = db.list_teachers()
    active = sum(1 for teacher in teachers if teacher.get("is_active", 1))
    pending = sum(1 for teacher in teachers if teacher.get("must_change_password"))
    ui.metric_row(
        [
            {"label": "Total Teachers", "value": len(teachers), "note": "accounts provisioned"},
            {"label": "Active", "value": active, "note": "can sign in"},
            {"label": "Inactive", "value": len(teachers) - active, "note": "sign-in blocked"},
            {"label": "First Login Pending", "value": pending, "note": "must change password"},
        ]
    )

    _add_teacher_card(user)
    _teacher_table(teachers)
    _manage_teacher_card(user, teachers)


def _teacher_credentials_notice():
    """Show a newly created teacher's temporary credentials exactly once."""
    creds = st.session_state.get("teacher_created")
    if not creds:
        return
    with st.container(border=True):
        styles.card_marker()
        st.success("Teacher account created for %s." % creds["full_name"])
        st.markdown(
            "Hand these temporary credentials to the teacher. **This is the only time the "
            "password is shown - only a secure hash is stored afterwards.**"
        )
        st.markdown(
            "- Username: `%s`\n- Temporary password: `%s`\n- Employee ID: %s"
            % (creds["username"], creds["password"], creds.get("employee_id") or "-")
        )
        st.caption("The teacher must change this password the first time they sign in.")
        if st.button("Dismiss", key="tm_dismiss_creds", width="stretch"):
            st.session_state.pop("teacher_created", None)
            st.rerun()


def _add_teacher_card(user):
    subjects = db.list_subjects()
    subject_by_id = {subject["id"]: subject["name"] for subject in subjects}
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Add a teacher",
            "Enter the details and assign subjects and classes. Leave the username or "
            "temporary password blank to let the system generate them.",
        )
        with st.form("admin_add_teacher", clear_on_submit=True):
            left, right = st.columns(2)
            with left:
                full_name = st.text_input("Full name", key="tm_full_name")
                employee_id = st.text_input("Employee ID", key="tm_employee")
                email = st.text_input("Email", key="tm_email")
                department = st.text_input("Department", key="tm_department")
            with right:
                username = st.text_input("Username (optional)", key="tm_username")
                temp_password = st.text_input(
                    "Temporary password (optional)", type="password", key="tm_password"
                )
                phone = st.text_input("Phone (optional)", key="tm_phone")
                classes = st.text_input(
                    "Assigned classes (comma separated)",
                    placeholder="e.g. CSE-A, CSE-B",
                    key="tm_classes",
                )
            chosen_subjects = st.multiselect(
                "Assigned subjects",
                list(subject_by_id),
                format_func=lambda key: subject_by_id[key],
                key="tm_subjects",
            )
            created = st.form_submit_button(
                "Create teacher account", type="primary", width="stretch"
            )

        if created:
            _create_teacher(
                user, full_name, employee_id, email, username, temp_password,
                department, phone, chosen_subjects, classes,
            )


def _create_teacher(user, full_name, employee_id, email, username, temp_password,
                    department, phone, subject_ids, classes):
    full_name = (full_name or "").strip()
    if not full_name:
        st.warning("Please enter the teacher's full name.")
        return

    existing = {row["username"] for row in db.list_users()}
    username = (username or "").strip() or _generate_username(full_name, existing)
    if username in existing:
        st.error("That username is already taken. Choose another one.")
        return
    password = (temp_password or "").strip() or _generate_password()

    user_id, error = auth.register_user(
        username,
        password,
        "teacher",
        full_name,
        (email or "").strip() or None,
        None,
        must_change_password=True,
    )
    if error:
        st.error(error)
        return

    db.upsert_teacher_profile(
        user_id,
        (employee_id or "").strip() or None,
        (department or "").strip() or None,
        (phone or "").strip() or None,
    )
    for subject_id in subject_ids:
        db.assign_teacher_to_subject(subject_id, user_id)
    db.set_teacher_classes(user_id, _parse_class_names(classes))

    db.log_activity(user["id"], "teacher_created", "%s (%s)" % (username, full_name))
    db.add_notification(
        user_id,
        "Your teacher account is ready",
        "The administrator created your account. Change the temporary password after signing in.",
    )
    st.session_state["teacher_created"] = {
        "full_name": full_name,
        "username": username,
        "password": password,
        "employee_id": (employee_id or "").strip(),
    }
    st.rerun()


def _teacher_table(teachers):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Registered teachers", "%d teacher account(s)." % len(teachers))
        if not teachers:
            ui.empty_state("No teacher accounts yet - create the first one above.")
            return

        search_col, status_col = st.columns([2, 1])
        with search_col:
            needle = st.text_input(
                t("search"),
                key="tm_search",
                placeholder="Name, username, employee ID or email",
            ).strip().lower()
        with status_col:
            status_filter = st.selectbox(
                "Status",
                ("all", "active", "pending", "inactive"),
                format_func=lambda key: {
                    "all": "All",
                    "active": "Active",
                    "pending": "First login pending",
                    "inactive": "Inactive",
                }[key],
                key="tm_status_filter",
            )

        def keep(teacher):
            if needle:
                haystack = " ".join(
                    [
                        teacher["full_name"] or "",
                        teacher["username"] or "",
                        teacher.get("employee_id") or "",
                        teacher["email"] or "",
                        teacher.get("department") or "",
                    ]
                ).lower()
                if needle not in haystack:
                    return False
            if status_filter == "active" and not teacher.get("is_active", 1):
                return False
            if status_filter == "inactive" and teacher.get("is_active", 1):
                return False
            if status_filter == "pending" and not teacher.get("must_change_password"):
                return False
            return True

        filtered = [teacher for teacher in teachers if keep(teacher)]
        ui.table(
            [
                "#",
                t("full_name"),
                "Employee ID",
                t("username"),
                t("email"),
                t("department"),
                t("subjects"),
                "Classes",
                t("status"),
                "First login",
            ],
            [
                [
                    index,
                    teacher["full_name"],
                    teacher.get("employee_id") or "-",
                    teacher["username"],
                    teacher["email"] or "-",
                    teacher.get("department") or "-",
                    ", ".join(subject["name"] for subject in teacher["subjects"]) or "-",
                    ", ".join(teacher["classes"]) or "-",
                    t("active") if teacher.get("is_active", 1) else t("inactive"),
                    "Password change required"
                    if teacher.get("must_change_password")
                    else "Done",
                ]
                for index, teacher in enumerate(filtered, start=1)
            ],
            empty_message="No teachers match this filter.",
        )


def _manage_teacher_card(user, teachers):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Edit / manage a teacher",
            "Update details, re-assign subjects and classes, suspend access or reset the password.",
        )
        if not teachers:
            ui.empty_state("No teacher accounts to manage yet.")
            return

        by_id = {
            teacher["id"]: "%s (%s)" % (teacher["full_name"], teacher["username"])
            for teacher in teachers
        }
        teacher_id = st.selectbox(
            t("teacher"), list(by_id), format_func=lambda key: by_id[key], key="tm_manage_pick"
        )
        teacher = next(row for row in teachers if row["id"] == teacher_id)
        is_active = bool(teacher.get("is_active", 1))
        st.caption(
            "%s: **%s** | First login: **%s** | Employee ID: %s"
            % (
                t("status"),
                t("active") if is_active else t("inactive"),
                "must change password" if teacher.get("must_change_password") else "done",
                teacher.get("employee_id") or "-",
            )
        )

        subjects = db.list_subjects()
        subject_by_id = {subject["id"]: subject["name"] for subject in subjects}
        assigned_ids = [subject["id"] for subject in teacher["subjects"]]

        with st.form("admin_edit_teacher_%d" % teacher_id):
            left, right = st.columns(2)
            with left:
                full_name = st.text_input(
                    t("full_name"), teacher["full_name"], key="tme_full_%d" % teacher_id
                )
                employee_id = st.text_input(
                    "Employee ID", teacher.get("employee_id") or "", key="tme_emp_%d" % teacher_id
                )
                email = st.text_input(
                    t("email"), teacher["email"] or "", key="tme_email_%d" % teacher_id
                )
            with right:
                department = st.text_input(
                    t("department"), teacher.get("department") or "", key="tme_dept_%d" % teacher_id
                )
                phone = st.text_input(
                    "Phone", teacher.get("phone") or "", key="tme_phone_%d" % teacher_id
                )
                classes = st.text_input(
                    "Assigned classes (comma separated)",
                    ", ".join(teacher["classes"]),
                    key="tme_classes_%d" % teacher_id,
                )
            chosen_subjects = st.multiselect(
                "Assigned subjects",
                list(subject_by_id),
                default=[sid for sid in assigned_ids if sid in subject_by_id],
                format_func=lambda key: subject_by_id[key],
                key="tme_subjects_%d" % teacher_id,
            )
            saved = st.form_submit_button(t("save"), type="primary", width="stretch")

        if saved:
            if not full_name.strip():
                st.warning("Full name cannot be empty.")
            else:
                db.update_teacher_details(
                    teacher_id,
                    full_name.strip(),
                    email.strip(),
                    employee_id.strip(),
                    department.strip(),
                    phone.strip(),
                )
                for subject_id in subject_by_id:
                    if subject_id in chosen_subjects:
                        db.assign_teacher_to_subject(subject_id, teacher_id)
                    else:
                        db.unassign_teacher_from_subject(subject_id, teacher_id)
                db.set_teacher_classes(teacher_id, _parse_class_names(classes))
                db.log_activity(user["id"], "teacher_updated", teacher["username"])
                st.success("Details updated for %s." % full_name.strip())
                st.rerun()

        action_col, reset_col = st.columns(2)
        with action_col:
            toggle_label = t("deactivate") if is_active else t("activate")
            if st.button(toggle_label, key="tm_toggle_%d" % teacher_id, width="stretch"):
                db.set_user_active(teacher_id, not is_active)
                db.log_activity(
                    user["id"],
                    "teacher_deactivated" if is_active else "teacher_activated",
                    teacher["username"],
                )
                st.success(
                    "%s is now %s."
                    % (teacher["username"], t("inactive") if is_active else t("active"))
                )
                st.rerun()
        with reset_col:
            new_password = st.text_input(
                t("new_password"), type="password", key="tm_new_pw_%d" % teacher_id
            )
            if st.button(t("reset_password"), key="tm_reset_%d" % teacher_id, width="stretch"):
                if not new_password.strip():
                    st.warning("Enter a temporary password to reset.")
                else:
                    error = auth.change_password(
                        teacher_id, new_password.strip(), must_change=True
                    )
                    if error:
                        st.error(error)
                    else:
                        db.log_activity(user["id"], "teacher_password_reset", teacher["username"])
                        st.success(
                            "Password reset for %s. They must change it at the next sign-in."
                            % teacher["username"]
                        )
                        st.rerun()


# ---------------------------------------------------------------------- overview

def _overview():
    ui.page_header(
        t("platform_statistics"),
        "Platform-wide totals for accounts, subjects, quiz activity and classroom feedback.",
    )
    if demo_data.demo_data_present():
        ui.demo_notice()

    stats = db.platform_stats()
    total_users = stats["students"] + stats["teachers"] + stats["admins"]
    # Quizzes taken flanks both tables: "attempts" (teacher quizzes) and the
    # simpler "quiz_results" rows written by the Student Portal.
    quizzes_taken = stats["attempts"] + len(db.list_quiz_results())
    # Feedback signals across both feedback tables.
    signals = stats["feedback"] + sum(db.count_classroom_feedback_by_color().values())

    ui.metric_row(
        [
            {
                "label": "Total Registered Users",
                "value": total_users,
                "note": "%d students, %d teachers, %d admins"
                % (stats["students"], stats["teachers"], stats["admins"]),
            },
            {
                "label": "Active Subjects",
                "value": stats["subjects"],
                "note": "%d topics, %d quizzes" % (stats["topics"], stats["quizzes"]),
            },
            {
                "label": "Total Quizzes Taken",
                "value": quizzes_taken,
                "note": "%d quiz questions authored" % stats["questions"],
            },
            {
                "label": "Feedback Signals Logged",
                "value": signals,
                "note": "GREEN / YELLOW / RED responses",
            },
        ]
    )

    left, right = st.columns(2)
    with left:
        counts = {role: 0 for role in ROLE_ORDER}
        for row in db.list_users():
            counts[row["role"]] = counts.get(row["role"], 0) + 1
        ui.donut_chart(
            [t("students"), t("teachers"), t("admins")],
            [counts["student"], counts["teacher"], counts["admin"]],
            colours=[ui.BLUE, ui.NAVY_2, ui.GREEN],
            title=t("user_management"),
        )
    with right:
        feedback = db.count_feedback_by_status()
        ui.donut_chart(
            [t("green"), t("yellow"), t("red")],
            [feedback[db.GREEN], feedback[db.YELLOW], feedback[db.RED]],
            colours=[ui.GREEN, ui.YELLOW, ui.RED],
            title=t("class_feedback_overview"),
        )

    report = ai.analyse_class()
    if report["topics"]:
        ui.horizontal_bar(
            ["%s - %s" % (item["subject"], item["topic"]) for item in report["topics"][:8]],
            [item["accuracy"] for item in report["topics"][:8]],
            colours=[ui.LEVEL_COLORS[item["level"]] for item in report["topics"][:8]],
            percent=True,
            title=t("class_topic_gaps"),
        )
    else:
        ui.empty_state("No quiz attempts recorded yet.")


# ---------------------------------------------------------------- user directory

def _directory(user):
    ui.page_header(
        t("user_management"),
        "Search every account and filter by role. DEMO marks a seeded demonstration "
        "account, LIVE marks an account created inside the application.",
    )
    if demo_data.demo_data_present():
        ui.demo_notice()

    filter_col, search_col = st.columns([1, 2])
    with filter_col:
        role_choice = st.selectbox(
            t("role"),
            ("all",) + ROLE_ORDER,
            format_func=lambda key: t("all") if key == "all" else t(key),
            key="admin_role_filter",
        )
    with search_col:
        needle = st.text_input(
            t("search"),
            key="admin_user_search",
            placeholder="Name, username, email or class",
        ).strip().lower()

    users = db.list_users() if role_choice == "all" else db.list_users(role_choice)
    if needle:
        users = [
            row
            for row in users
            if needle in (row["full_name"] or "").lower()
            or needle in (row["username"] or "").lower()
            or needle in (row["email"] or "").lower()
            or needle in (row["class_name"] or "").lower()
        ]

    st.caption("Showing %d account(s)." % len(users))
    ui.table(
        [
            "#",
            t("full_name"),
            t("username"),
            t("role"),
            t("email"),
            t("class_name"),
            "Data",
            t("status"),
            "Created",
        ],
        [
            [
                index,
                row["full_name"],
                row["username"],
                t(row["role"]),
                row["email"] or "-",
                row["class_name"] or "-",
                "DEMO" if row.get("is_demo") else "LIVE",
                t("active") if row.get("is_active", 1) else t("inactive"),
                (row["created_at"] or "")[:10],
            ]
            for index, row in enumerate(users, start=1)
        ],
        empty_message="No accounts match this filter.",
    )

    # Admin -> provisioning. Students self-register from the public form and
    # teacher accounts are created on the Teacher Management page, so the only
    # staff accounts provisioned here are additional administrators.
    _create_admin_card(user)
    _manage_accounts(user)


def _create_admin_card(user):
    """Provision an additional Administrator account.

    Teacher accounts are created on the Teacher Management page; this card is
    only for a second administrator. The password is hashed with PBKDF2-SHA256
    by :func:`auth.register_user`, so the new admin can sign in immediately.
    """
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Create Administrator Account",
            "Provision another Administrator. Teacher accounts are created on the "
            "Teacher Management page.",
        )
        with st.form("admin_create_admin"):
            left, right = st.columns(2)
            with left:
                full_name = st.text_input(t("full_name"))
                department = st.text_input(
                    t("department"), placeholder=t("ph_department")
                )
            with right:
                username = st.text_input(t("username"), key="admin_staff_username")
                temp_password = st.text_input(
                    t("temp_password"), type="password", key="admin_staff_password"
                )
            created = st.form_submit_button(t("add"), type="primary", width="stretch")

        if created:
            if not full_name.strip() or not username.strip() or not temp_password:
                st.warning(t("fields_required"))
            else:
                user_id, error = auth.register_user(
                    username,
                    temp_password,
                    "admin",
                    full_name,
                    None,
                    department.strip() or None,
                )
                if error:
                    st.error(error)
                else:
                    db.log_activity(
                        user["id"], "staff_created", "%s (%s)" % (username, "admin")
                    )
                    db.add_notification(
                        user_id,
                        "Welcome to AI Study Gap Finder",
                        "Your administrator account was created.",
                    )
                    st.success(t("staff_created") % (username, t("admin")))


def _manage_accounts(user):
    """Reset a password, suspend access, or remove an account entirely.

    Deactivating keeps the account and its history but blocks sign-in (see
    :func:`auth.authenticate`); removing deletes the row. The signed-in
    administrator can never target their own account from here.
    """
    others = [row for row in db.list_users() if row["id"] != user["id"]]
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            t("manage_accounts"),
            "Reset a password, suspend sign-in, or remove an account.",
        )
        if not others:
            ui.empty_state("No other accounts to manage yet.")
            return

        by_id = {
            row["id"]: "%s (%s) - %s" % (row["full_name"], row["username"], t(row["role"]))
            for row in others
        }
        target_id = st.selectbox(
            t("username"),
            list(by_id),
            format_func=lambda key: by_id[key],
            key="manage_target",
        )
        target = next(row for row in others if row["id"] == target_id)
        is_active = bool(target.get("is_active", 1))
        st.caption(
            "%s: **%s**" % (t("status"), t("active") if is_active else t("inactive"))
        )

        reset_col, toggle_col, remove_col = st.columns(3)
        with reset_col:
            new_password = st.text_input(
                t("new_password"), type="password", key="manage_new_pw"
            )
            if st.button(t("reset_password"), key="manage_reset_btn", width="stretch"):
                error = auth.change_password(target_id, new_password)
                if error:
                    st.error(error)
                else:
                    db.log_activity(user["id"], "password_reset", target["username"])
                    st.success(t("password_reset") % target["username"])
                    st.rerun()
        with toggle_col:
            st.write("")
            st.write("")
            toggle_label = t("deactivate") if is_active else t("activate")
            if st.button(toggle_label, key="manage_toggle_btn", width="stretch"):
                db.set_user_active(target_id, not is_active)
                db.log_activity(
                    user["id"],
                    "account_deactivated" if is_active else "account_activated",
                    target["username"],
                )
                st.success(
                    t("account_status_changed")
                    % (target["username"], t("inactive") if is_active else t("active"))
                )
                st.rerun()
        with remove_col:
            st.write("")
            st.write("")
            if st.button(t("delete"), key="manage_remove_btn", width="stretch"):
                db.delete_user(target_id)
                db.log_activity(
                    user["id"],
                    "user_deleted",
                    "%s (%s)" % (target["full_name"], target["role"]),
                )
                st.success(t("account_removed") % target["username"])
                st.rerun()


# ---------------------------------------------------------------------- subjects

def _subjects(user):
    ui.page_header(
        t("subject_management"),
        "Create a subject with its weekly schedule, room and study resource link, "
        "then add the topics that belong to it.",
    )

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Add a subject", "Every field except the subject name is optional.")
        with st.form("admin_add_subject"):
            col_a, col_b = st.columns(2)
            with col_a:
                name = st.text_input(t("subject"))
                code = st.text_input("Subject code (optional)")
                schedule = st.text_input("Schedule time", placeholder="e.g. Mon 09:00")
            with col_b:
                room = st.text_input("Room", placeholder="e.g. Room 204")
                resource_url = st.text_input("Study resource URL", placeholder="https://...")
            add_subject = st.form_submit_button(t("add"), type="primary")
        if add_subject:
            if name.strip():
                db.create_subject(
                    name.strip(),
                    code.strip() or None,
                    schedule.strip() or None,
                    room.strip() or None,
                    resource_url.strip() or None,
                )
                db.log_activity(user["id"], "subject_added", name.strip())
                _announce(
                    "New subject added",
                    "Admin added subject '%s'. It is available in your portal now." % name.strip(),
                )
                st.success("Subject '%s' saved." % name.strip())
                st.rerun()
            else:
                st.warning("Please enter a subject name.")

    subjects = db.list_subjects()
    if subjects:
        ui.table(
            ["#", t("subject"), "Code", "Schedule", "Room", "Resource"],
            [
                [
                    index,
                    row["name"],
                    row["code"] or "-",
                    row["schedule_time"] or "-",
                    row["room"] or "-",
                    row["resource_url"] or "-",
                ]
                for index, row in enumerate(subjects, start=1)
            ],
        )
    else:
        ui.empty_state("No subjects yet - add the first one above.")

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Add a topic", "Topics group the quizzes and feedback under a subject.")
        if not subjects:
            ui.empty_state("Add a subject first.")
        else:
            subject_by_id = {row["id"]: row["name"] for row in subjects}
            with st.form("admin_add_topic"):
                subject_id = st.selectbox(
                    t("select_subject"),
                    list(subject_by_id),
                    format_func=lambda key: subject_by_id[key],
                )
                topic_name = st.text_input(t("topic"))
                add_topic = st.form_submit_button(t("add"), type="primary")
            if add_topic:
                if topic_name.strip():
                    db.create_topic(subject_id, topic_name.strip())
                    db.log_activity(user["id"], "topic_added", topic_name.strip())
                    _announce(
                        "New topic added",
                        "Admin added topic '%s' under '%s'. It is available in your portal now."
                        % (topic_name.strip(), subject_by_id[subject_id]),
                    )
                    st.success("Topic '%s' saved." % topic_name.strip())
                    st.rerun()
                else:
                    st.warning("Please enter a topic name.")

    topics = db.list_topics()
    if topics:
        ui.table(
            [t("subject"), t("topic")],
            [[row["subject_name"], row["name"]] for row in topics],
        )

    _assign_teacher_card(subjects)


def _assign_teacher_card(subjects):
    """Link a teacher to a subject (and section) - Admin -> Teacher / Student.

    The assignment is what routes a student's RED signal or low score to the
    right teacher, so making it here takes effect in every portal at once.
    """
    teachers = db.list_users("teacher")
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Assign a teacher to a section",
            "That teacher then receives this subject's risk alerts and can build its quizzes.",
        )
        if not subjects or not teachers:
            ui.empty_state(
                "Add a subject and create a teacher first (Teacher Management page)."
            )
        else:
            subject_by_id = {row["id"]: row["name"] for row in subjects}
            teacher_by_id = {row["id"]: row["full_name"] for row in teachers}
            with st.form("admin_assign_teacher"):
                subject_id = st.selectbox(
                    t("select_subject"), list(subject_by_id), format_func=lambda key: subject_by_id[key]
                )
                teacher_id = st.selectbox(
                    t("teacher"), list(teacher_by_id), format_func=lambda key: teacher_by_id[key]
                )
                section = st.text_input(t("class_name"), placeholder="e.g. CSE-A")
                add_assignment = st.form_submit_button("Assign teacher", type="primary")
            if add_assignment:
                db.assign_teacher_to_subject(subject_id, teacher_id, section.strip() or None)
                db.add_notification(
                    teacher_id,
                    "New subject assigned to you",
                    "Admin assigned you to '%s'%s."
                    % (subject_by_id[subject_id], " (%s)" % section.strip() if section.strip() else ""),
                    link_tab="Create Quiz",
                )
                db.log_activity(teacher_id, "teacher_assigned", subject_by_id[subject_id])
                _announce(
                    "New teacher assigned",
                    "%s now teaches '%s'. It is available in your portal now."
                    % (teacher_by_id[teacher_id], subject_by_id[subject_id]),
                )
                st.success("%s assigned to '%s'." % (teacher_by_id[teacher_id], subject_by_id[subject_id]))
                st.rerun()

    links = db.list_subject_teachers()
    if links:
        ui.table(
            [t("subject"), t("teacher"), "Section"],
            [[row["subject_name"], row["teacher_name"], row["section"] or "-"] for row in links],
        )


# ---------------------------------------------------------------------- activity

def _activity():
    ui.page_header(
        t("activity"),
        "Newest first. Every sign-in, creation, deletion and submission is recorded.",
    )
    rows = db.list_activity(limit=100)
    if not rows:
        ui.empty_state("No activity recorded yet.")
        return
    ui.table(
        ["#", "When", t("full_name"), t("role"), "Action", "Detail"],
        [
            [
                index,
                (row["created_at"] or "")[:16],
                row["user_name"] or "-",
                t(row["user_role"]) if row["user_role"] else "-",
                row["action"],
                (row["detail"] or "-")[:60],
            ]
            for index, row in enumerate(rows, start=1)
        ],
    )


# --------------------------------------------------------------------- demo data

def _demo(user):
    ui.page_header(
        t("loading_demo"),
        "Optional sample class. Everything created here is clearly labelled DEMO DATA.",
    )
    ui.demo_notice()
    if demo_data.demo_data_present():
        st.success("Demonstration data is already loaded.")
    else:
        st.write(
            "Load a ready-made class of demonstration students, quizzes, attempts "
            "and classroom feedback."
        )
        if st.button(t("loading_demo")):
            summary = demo_data.seed_demo_data()
            if summary:
                db.log_activity(user["id"], "demo_seed", "Loaded by administrator")
                st.success(
                    "Demonstration data loaded: %d students, %d quizzes, %d attempts."
                    % (len(summary["students"]), summary["quizzes"], summary["attempts"])
                )
                st.rerun()
            else:
                st.warning("Demonstration data could not be created (it may already exist).")

    ui.iot_notice()
