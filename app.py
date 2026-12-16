"""AI Study Gap Finder - application entry point.

Run it with::

    .\\.venv\\Scripts\\python.exe -m streamlit run app.py

The file is intentionally thin. It initialises the database, applies the SaaS
theme, renders the sidebar (language toggle, Ollama model picker and the ESP32
standby status) and then shows either the centered sign-in / student-registration
card or the portal that matches the signed-in role.

Every signed-in page opens with the same header bar: the portal name on the left,
a live Ollama status pill and the notifications bell on the right. The bell reads
the same ``notifications`` table that the cross-role triggers write to, so a
remedial task assigned by a teacher appears here within one rerun.
"""

import streamlit as st

import auth
import database as db
import esp32_bridge
import i18n
import ollama_service
import styles
from translations import LANGUAGES, set_language, t
from views import admin as admin_view
from views import student as student_view
from views import teacher as teacher_view

st.set_page_config(
    page_title="AI Study Gap Finder",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 1. Data first: create the schema and seed demo reference data when empty.
db.init_db()

# 2. Theme: soft slate canvas, white cards, royal-blue primary buttons.
styles.apply_saas_theme()

# 3. Language: the shell dictionary (translations.py) and the portal dictionary
#    (i18n.py) share one code so the sidebar toggle translates the whole app.
if "language" not in st.session_state:
    st.session_state["language"] = "en"
set_language(st.session_state["language"])
i18n.set_language(st.session_state["language"])

if "user" not in st.session_state:
    st.session_state["user"] = None


def _language_toggle():
    """English / Kannada toggle. Switching it reruns the whole page."""
    codes = list(LANGUAGES)
    chosen = st.radio(
        t("language"),
        codes,
        format_func=lambda code: LANGUAGES[code],
        horizontal=True,
        key="language",
    )
    set_language(chosen)
    i18n.set_language(chosen)


def _register_student(full_name, usn, username, password, confirm):
    """Create a real student account. Saved with ``is_demo = 0`` and persisted.

    This form is the only public way to create an account, and it always writes
    ``role = 'student'``: a visitor can never self-register as a Teacher or an
    Admin. Those roles are provisioned from the Administrator dashboard.
    """
    if not (username or "").strip() or not (full_name or "").strip() or not password:
        st.error(t("fields_required"))
        return
    if password != confirm:
        st.error(t("password_mismatch"))
        return
    if len(password) < 6:
        st.error(t("password_too_short"))
        return

    # auth.register_user hashes the password with PBKDF2-SHA256 and defaults to
    # is_demo=0, so a registration made here is a real record, not demo data.
    # The role is hard-coded to "student" - it is never read from user input.
    user_id, error = auth.register_user(
        username, password, "student", full_name, None, usn or None
    )
    if error:
        st.error(error)
        return

    db.log_activity(user_id, "register", "Registered as student")
    db.add_notification(user_id, t("welcome_notification_title"), t("welcome_notification_body"))
    st.session_state["user"] = db.get_user(user_id)
    st.rerun()


def _login_form():
    """Sign-in form, rendered inside the first tab of the centered auth card.

    One form serves every role: the account's role is read from the database
    after the credentials check, never from anything the user types, so a
    visitor can never choose to open a portal they do not own.
    """
    with st.form("login_form"):
        username = st.text_input(t("username"), placeholder=t("ph_username"))
        password = st.text_input(
            t("password"), type="password", placeholder=t("ph_password")
        )
        submitted = st.form_submit_button(t("sign_in"), type="primary", width="stretch")
    if submitted:
        user = auth.authenticate(username, password)
        if user:
            st.session_state["user"] = user
            db.log_activity(user["id"], "login", "Signed in as %s" % user["role"])
            st.rerun()
        else:
            st.error(t("wrong_credentials"))
    st.caption(
        "Forgot your password? Teachers and staff should ask the Institution "
        "Administrator to reset it. Students can create a new account on the "
        "next tab."
    )


def _registration_form():
    """Student registration form, rendered inside the second tab of the card.

    Only a student may self-register here ("Student" is fixed, not a choice);
    the faculty note below the form explains where Teacher / Admin accounts
    come from.
    """
    with st.form("register_form"):
        full_name = st.text_input(t("full_name"), placeholder=t("ph_full_name"))
        usn = st.text_input(t("usn_roll"), placeholder=t("ph_usn"))
        username = st.text_input(
            t("create_username"), key="reg_username", placeholder=t("ph_create_username")
        )
        password = st.text_input(
            t("create_password"),
            type="password",
            key="reg_password",
            placeholder=t("ph_create_password"),
        )
        confirm = st.text_input(
            t("confirm_password"),
            type="password",
            key="reg_confirm",
            placeholder=t("ph_confirm_password"),
        )
        created = st.form_submit_button(
            t("create_student_account"), type="primary", width="stretch"
        )
    if created and st.session_state.get("user") is None:
        _register_student(full_name, usn, username, password, confirm)
    st.caption(t("faculty_admin_note"))


def _login_and_register():
    """One clean, centered authentication card on the soft slate canvas."""
    st.write("")

    # Narrow centered column so a single white card sits in the middle of the page.
    _left, card_col, _right = st.columns([1.2, 1.6, 1.2])
    with card_col:
        with st.container(border=True):
            styles.card_marker()
            styles.auth_header(t("app_title"), t("tagline"))
            sign_in_tab, register_tab = st.tabs(
                [t("auth_tab_sign_in"), t("auth_tab_register")]
            )
            with sign_in_tab:
                _login_form()
            with register_tab:
                _registration_form()


#: Where each portal keeps the page selected in its sidebar. Used to turn a
#: notification's ``link_tab`` into a real jump to that page.
PORTAL_NAV_KEYS = {"student": "student_nav", "teacher": "teacher_nav", "admin": "admin_nav"}

#: The pages that actually exist per role, so a cross-role notification can never
#: point a reader at a page their portal does not have.
PORTAL_PAGES = {
    "student": student_view.NAV_ITEMS,
    "teacher": teacher_view.NAV_ITEMS,
    "admin": admin_view.NAV_ITEMS,
}


def _notification_centre(user):
    """Notification list. A notification with a ``link_tab`` opens that page.

    This is the visible end of the cross-role interlinking: the Student -> Teacher
    and Teacher -> Student, Admin -> All triggers all write here, and clicking the
    link selects the matching sidebar page in the reader's own portal.
    """
    notifications = db.list_notifications(user["id"])
    unread = db.count_unread_notifications(user["id"])
    st.markdown("### %s (%d)" % (t("notifications"), unread))
    if not notifications:
        st.caption(t("no_notifications"))
        return

    nav_key = PORTAL_NAV_KEYS.get(user["role"])
    pages = PORTAL_PAGES.get(user["role"], ())
    for item in notifications[:6]:
        st.markdown("**%s**" % item["title"])
        body = item.get("message") or item.get("body")
        if body:
            st.caption(body)
        link = item.get("link_tab")
        if nav_key and link in pages:
            if st.button("Open %s" % link, key="notif_open_%d" % item["id"], width="stretch"):
                st.session_state[nav_key] = link
                db.mark_notification_read(item["id"])
                st.rerun()
        st.caption(item["created_at"][:16])

    if unread and st.button(t("mark_all_read"), width="stretch"):
        db.mark_notifications_read(user["id"])
        st.rerun()


#: Portal page title per role, reused by the sidebar menu and the header bar.
PORTAL_TITLES = {
    "student": "student_portal",
    "teacher": "teacher_portal",
    "admin": "admin_dashboard",
}


def _portal_title(user):
    """Translated portal name shown above the menu and in the header bar."""
    return t(PORTAL_TITLES.get(user["role"], "dashboard"))


def _ollama_status():
    """Ping the local Ollama server once and remember the answer.

    The ping times out after a second, so it is performed once per session and
    cached in ``session_state``; the sidebar's recheck button clears the cache
    and pings again so the header pill always reflects the real server.
    """
    if "ollama_status" not in st.session_state:
        st.session_state["ollama_status"] = ollama_service.check_ollama_status()
    return st.session_state["ollama_status"]


def _ollama_model_selector():
    """Sidebar dropdown that picks the model every AI feature will call."""
    online, models = _ollama_status()
    choices = list(models) if models else list(ollama_service.RECOMMENDED_MODELS)
    recommended = ollama_service.recommend_model(models)
    if recommended not in choices:
        recommended = choices[0]
    # Seed the widget's value the first time, then leave the user's choice alone.
    if st.session_state.get("ollama_model") not in choices:
        st.session_state["ollama_model"] = recommended

    st.markdown("**Ollama AI model**")
    st.selectbox(
        "Ollama AI model",
        choices,
        key="ollama_model",
        label_visibility="collapsed",
        help="Local model used for quiz generation, mistake diagnosis and the Doubt Assistant.",
    )
    if online:
        st.caption("Server: %s" % ollama_service.OLLAMA_HOST)
    else:
        st.caption("Ollama is offline - quiz generation falls back to the offline generator.")
    if st.button("Recheck AI status", key="ollama_recheck", width="stretch"):
        st.session_state.pop("ollama_status", None)
        st.rerun()


def _notification_bell(user, unread):
    """Header bell: the unread cross-role alerts, with a mark-all-read action.

    Reads the same ``notifications`` table the cross-role triggers write to, so
    a remedial task from a teacher or a RED alert from a student appears here
    within one rerun.
    """
    label = "🔔 %d" % unread if unread else "🔔"
    with st.popover(label):
        st.markdown(
            '<div class="saas-notif-title">%s</div>' % t("notifications"),
            unsafe_allow_html=True,
        )
        notifications = db.list_notifications(user["id"])
        if not notifications:
            st.caption(t("no_notifications"))
            return

        nav_key = PORTAL_NAV_KEYS.get(user["role"])
        pages = PORTAL_PAGES.get(user["role"], ())
        for item in notifications[:8]:
            st.markdown(
                '<div class="saas-notif-title">%s</div>' % item["title"],
                unsafe_allow_html=True,
            )
            body = item.get("message") or item.get("body")
            if body:
                st.markdown(
                    '<div class="saas-notif-body">%s</div>' % body, unsafe_allow_html=True
                )
            st.markdown(
                '<div class="saas-notif-time">%s</div>' % item["created_at"][:16],
                unsafe_allow_html=True,
            )
            link = item.get("link_tab")
            if nav_key and link in pages:
                if st.button("Open %s" % link, key="bell_open_%d" % item["id"], width="stretch"):
                    st.session_state[nav_key] = link
                    db.mark_notification_read(item["id"])
                    st.rerun()

        if unread and st.button(t("mark_all_read"), key="bell_mark_all", width="stretch"):
            db.mark_notifications_read(user["id"])
            st.rerun()


def _header_bar(user):
    """Slim bar above every portal page: portal name, live AI pill, bell."""
    online, _models = _ollama_status()
    unread = db.count_unread_notifications(user["id"])
    title_col, pill_col, bell_col = st.columns([3.6, 2.2, 0.9], vertical_alignment="center")
    with title_col:
        styles.top_bar(
            _portal_title(user),
            "Signed in as %s - %s" % (user["full_name"], t(user["role"])),
        )
    with pill_col:
        st.markdown(
            styles.ai_status_pill(online, st.session_state.get("ollama_model")),
            unsafe_allow_html=True,
        )
    with bell_col:
        _notification_bell(user, unread)
    st.markdown("---")


def _sidebar(user):
    """Brand, language toggle, ESP32 standby status and (when signed in) the menu."""
    with st.sidebar:
        styles.sidebar_brand(t("app_title"), t("tagline"))
        _language_toggle()
        st.markdown("---")

        # ESP32 hardware is NOT connected - the status card states this plainly.
        status = esp32_bridge.get_esp32_status()
        styles.esp32_status_card(
            t("esp32_title"), t("esp32_standby"), t("esp32_mode"), t("esp32_note")
        )
        st.caption("Mode: %s" % status["mode"])

        st.markdown("---")
        # Model picker for every AI surface; the header pill reports its status.
        _ollama_model_selector()

        if user is None:
            return

        st.markdown("---")
        st.markdown("**%s**" % _portal_title(user))

        # Each portal adds its own sidebar navigation here.
        if user["role"] == "teacher":
            teacher_view.render_sidebar_nav()
        elif user["role"] == "student":
            student_view.render_sidebar_nav()
        elif user["role"] == "admin":
            admin_view.render_sidebar_nav()

        st.markdown("---")
        _notification_centre(user)

        st.markdown("---")
        st.caption("%s: **%s**" % (t("logged_in_as"), user["full_name"]))
        st.caption("%s" % t(user["role"]))
        if st.button(t("logout"), width="stretch"):
            db.log_activity(user["id"], "logout", "Signed out")
            st.session_state["user"] = None
            st.rerun()


def _force_password_change(user):
    """First-login screen: the account must choose a new password.

    An account created by the administrator carries ``must_change_password = 1``
    and cannot reach its portal until the temporary password has been replaced.
    ``auth.change_password`` clears the flag, so the next sign-in goes straight
    to the dashboard.
    """
    _header_bar(user)
    _left, card_col, _right = st.columns([1.2, 1.6, 1.2])
    with card_col:
        with st.container(border=True):
            styles.card_marker()
            styles.card_title(
                "Change your password",
                "This is your first sign-in with the temporary password issued by the "
                "administrator. Set a private password to continue.",
            )
            with st.form("force_password_change"):
                new_password = st.text_input(
                    t("new_password"), type="password", placeholder=t("ph_create_password")
                )
                confirm = st.text_input(
                    t("confirm_password"),
                    type="password",
                    placeholder=t("ph_confirm_password"),
                )
                submitted = st.form_submit_button(
                    t("save"), type="primary", width="stretch"
                )
            if submitted:
                if not new_password:
                    st.error(t("fields_required"))
                elif new_password != confirm:
                    st.error(t("password_mismatch"))
                elif len(new_password) < 6:
                    st.error(t("password_too_short"))
                else:
                    error = auth.change_password(user["id"], new_password)
                    if error:
                        st.error(error)
                    else:
                        db.log_activity(user["id"], "password_changed", "First-login change")
                        st.session_state["user"] = db.get_user(user["id"])
                        st.success("Password updated. Opening your dashboard...")
                        st.rerun()


def _portal(user):
    # First sign-in with a temporary password: change it before anything else.
    if user.get("must_change_password"):
        _force_password_change(user)
        return
    # One header bar for every signed-in role: portal name, live AI pill, bell.
    _header_bar(user)
    if user["role"] == "student":
        student_view.render(user)
    elif user["role"] == "teacher":
        teacher_view.render(user)
    elif user["role"] == "admin":
        admin_view.render(user)
    else:
        st.error("Unknown role: %s" % user["role"])


current_user = st.session_state.get("user")
_sidebar(current_user)
if current_user is None:
    _login_and_register()
else:
    _portal(current_user)
