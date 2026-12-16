"""Translation dictionary for the application shell (English + Kannada).

This module is the single, clean place that stores the labels used by the login
page, the registration page and the sidebar. It is intentionally tiny and
dependency free so it can be read at a glance.

Usage::

    from translations import t, set_language, LANGUAGES

    set_language("kn")          # switch the whole shell to Kannada
    label = t("sign_in")        # -> "ಸೈನ್ ಇನ್"

If a key is not present in the selected language the English value is returned,
so the interface never renders an empty label.
"""

#: Codes shown in the sidebar language toggle, in display order.
LANGUAGES = {"en": "English", "kn": "ಕನ್ನಡ"}

DEFAULT_LANGUAGE = "en"

TRANSLATIONS = {
    "en": {
        # Brand
        "app_title": "AI Study Gap Finder",
        "tagline": "Smart Learning and Classroom Feedback System",
        # Hero banner
        "hero_title": "Find learning gaps early. Teach with clarity.",
        "hero_subtitle": (
            "AI-assisted gap analysis, personalised revision plans and three-colour "
            "classroom feedback in one professional workspace."
        ),
        # Login card
        "login_title": "Sign in",
        "login_subtitle": "Use your username and password to continue.",
        # Registration card
        "register_title": "Student registration",
        "register_subtitle": "Create a student account to start tracking progress.",
        # Form fields
        "username": "Username",
        "password": "Password",
        "create_username": "Create Username",
        "create_password": "Create Password",
        "confirm_password": "Confirm password",
        "full_name": "Full Name",
        "email": "Email (optional)",
        "class_name": "Class / Section",
        "sign_in": "Sign in",
        "create_student_account": "Create student account",
        "student": "Student",
        "teacher": "Teacher",
        "admin": "Admin",
        # Authentication page (single centered card)
        "auth_tab_sign_in": "Sign In",
        "auth_tab_register": "Create Student Account",
        "demo_credentials_expander": "Demo Evaluator Credentials (Click to View)",
        "ph_username": "Enter your username",
        "ph_password": "Enter your password",
        "ph_full_name": "e.g. Rohan Kumar",
        "ph_create_username": "Choose a username",
        "ph_email": "you@example.com",
        "ph_class_name": "e.g. CSE - 3A",
        "ph_create_password": "Create a strong password",
        "ph_confirm_password": "Re-enter the password",
        "usn_roll": "USN / Roll Number",
        "ph_usn": "e.g. 1RV21CS001 / CSE-A",
        "password_too_short": "Password must be at least 6 characters.",
        "faculty_admin_note": "Faculty & Admin accounts are provisioned by the Institution Administrator.",
        # Admin account provisioning
        "create_staff_title": "Create Faculty / Admin Account",
        "create_staff_note": "Provision an authorised Teacher or Admin account. It can sign in immediately with the temporary password.",
        "department": "Department / Subjects",
        "ph_department": "e.g. Computer Science / DBMS",
        "temp_password": "Temporary Password",
        "manage_accounts": "Manage accounts",
        "reset_password": "Reset password",
        "new_password": "New password",
        "deactivate": "Deactivate",
        "activate": "Activate",
        "status": "Status",
        "active": "Active",
        "inactive": "Inactive",
        "staff_created": "Account created for %s (%s).",
        "password_reset": "Password updated for %s.",
        "account_status_changed": "Account %s is now %s.",
        "account_removed": "Account %s was removed.",
        # Demo accounts card
        "demo_accounts_title": "Demo accounts",
        "demo_accounts_note": (
            "Sample accounts seeded by database.py. Press Sign in to open a portal "
            "in one click, or copy the username and password."
        ),
        # Messages
        "wrong_credentials": "Incorrect username or password. Please try again.",
        "password_mismatch": "The two passwords do not match.",
        "fields_required": "Username, full name and password are required.",
        "account_ready": "Account created. You are now signed in.",
        "welcome_notification_title": "Welcome to AI Study Gap Finder",
        "welcome_notification_body": "Your account is ready. Start with a quiz to build your profile.",
        "admin_bootstrap_note": "Default administrator created: %s / %s - please change the password after signing in.",
        # Demo data
        "demo_data_badge": "DEMO DATA",
        "demo_section_title": "Demonstration data",
        "demo_section_note": "Optional sample class, quizzes and feedback for a quick demonstration.",
        "demo_already_loaded": "Demonstration data is already loaded.",
        "load_demo": "Load demonstration data",
        # Sidebar
        "language": "Language",
        "menu": "Menu",
        "notifications": "Notifications",
        "no_notifications": "No notifications yet.",
        "mark_all_read": "Mark all as read",
        "logout": "Logout",
        "logged_in_as": "Signed in as",
        "student_portal": "Student Portal",
        "teacher_portal": "Teacher Portal",
        "admin_dashboard": "Admin Dashboard",
        # ESP32 standby status
        "esp32_title": "ESP32 Hardware",
        "esp32_standby": "Standby - not connected",
        "esp32_mode": "Web Simulation Mode",
        "esp32_note": (
            "Feedback buttons run in the web interface and are saved to the local "
            "database. No wireless device is connected in this build."
        ),
        "security_note": "Passwords are stored as salted PBKDF2-SHA256 hashes.",
    },
    "kn": {
        # Brand
        "app_title": "ಎಐ ಸ್ಟಡಿ ಗ್ಯಾಪ್ ಫೈಂಡರ್",
        "tagline": "ಸ್ಮಾರ್ಟ್ ಕಲಿಕೆ ಮತ್ತು ತರಗತಿ ಪ್ರತಿಕ್ರಿಯೆ ವ್ಯವಸ್ಥೆ",
        # Hero banner
        "hero_title": "ಕಲಿಕೆಯ ಕೊರತೆಗಳನ್ನು ಮೊದಲೇ ಗುರುತಿಸಿ. ಸ್ಪಷ್ಟವಾಗಿ ಕಲಿಸಿ.",
        "hero_subtitle": (
            "ಎಐ ಆಧಾರಿತ ಕೊರತೆ ವಿಶ್ಲೇಷಣೆ, ವೈಯಕ್ತಿಕ ಪುನರಾವರ್ತನೆ ಯೋಜನೆ ಮತ್ತು ತ್ರಿ-ಬಣ್ಣದ "
            "ತರಗತಿ ಪ್ರತಿಕ್ರಿಯೆ ಒಂದೇ ವೇದಿಕೆಯಲ್ಲಿ."
        ),
        # Login card
        "login_title": "ಸೈನ್ ಇನ್",
        "login_subtitle": "ಮುಂದುವರಿಯಲು ನಿಮ್ಮ ಬಳಕೆದಾರ ಹೆಸರು ಮತ್ತು ಗುಪ್ತಪದವನ್ನು ಬಳಸಿ.",
        # Registration card
        "register_title": "ವಿದ್ಯಾರ್ಥಿ ನೋಂದಣಿ",
        "register_subtitle": "ಪ್ರಗತಿ ಟ್ರ್ಯಾಕ್ ಮಾಡಲು ವಿದ್ಯಾರ್ಥಿ ಖಾತೆ ರಚಿಸಿ.",
        # Form fields
        "username": "ಬಳಕೆದಾರ ಹೆಸರು",
        "password": "ಗುಪ್ತಪದ",
        "create_username": "ಹೊಸ ಬಳಕೆದಾರ ಹೆಸರು",
        "create_password": "ಹೊಸ ಗುಪ್ತಪದ",
        "confirm_password": "ಗುಪ್ತಪದ ದೃಢೀಕರಣ",
        "full_name": "ಪೂರ್ಣ ಹೆಸರು",
        "email": "ಇಮೇಲ್ (ಐಚ್ಛಿಕ)",
        "class_name": "ತರಗತಿ / ವಿಭಾಗ",
        "sign_in": "ಸೈನ್ ಇನ್",
        "create_student_account": "ವಿದ್ಯಾರ್ಥಿ ಖಾತೆ ತೆರೆಯಿರಿ",
        "student": "ವಿದ್ಯಾರ್ಥಿ",
        "teacher": "ಶಿಕ್ಷಕ",
        "admin": "ನಿರ್ವಾಹಕ",
        # Authentication page (single centered card)
        "auth_tab_sign_in": "ಸೈನ್ ಇನ್",
        "auth_tab_register": "ವಿದ್ಯಾರ್ಥಿ ಖಾತೆ ರಚಿಸಿ",
        "demo_credentials_expander": "ನಮೂನಾ ಪರೀಕ್ಷಕರ ಖಾತೆ ವಿವರ (ವೀಕ್ಷಿಸಲು ಕ್ಲಿಕ್ ಮಾಡಿ)",
        "ph_username": "ನಿಮ್ಮ ಬಳಕೆದಾರ ಹೆಸರು ನಮೂದಿಸಿ",
        "ph_password": "ನಿಮ್ಮ ಗುಪ್ತಪದ ನಮೂದಿಸಿ",
        "ph_full_name": "ಉದಾ. ರೋಹನ್ ಕುಮಾರ್",
        "ph_create_username": "ಒಂದು ಬಳಕೆದಾರ ಹೆಸರು ಆಯ್ಕೆಮಾಡಿ",
        "ph_email": "you@example.com",
        "ph_class_name": "ಉದಾ. CSE - 3A",
        "ph_create_password": "ಬಲವಾದ ಗುಪ್ತಪದ ರಚಿಸಿ",
        "ph_confirm_password": "ಗುಪ್ತಪದವನ್ನು ಮತ್ತೆ ನಮೂದಿಸಿ",
        "usn_roll": "ಯುಎಸ್‌ಎನ್ / ರೋಲ್ ನಂಬರ್",
        "ph_usn": "ಉದಾ. 1RV21CS001 / CSE-A",
        "password_too_short": "ಗುಪ್ತಪದ ಕನಿಷ್ಠ 6 ಅಕ್ಷರಗಳಿರಬೇಕು.",
        "faculty_admin_note": "ಶಿಕ್ಷಕ ಮತ್ತು ನಿರ್ವಾಹಕ ಖಾತೆಗಳನ್ನು ಸಂಸ್ಥೆಯ ನಿರ್ವಾಹಕರೇ ರಚಿಸುತ್ತಾರೆ.",
        # Admin account provisioning
        "create_staff_title": "ಶಿಕ್ಷಕ / ನಿರ್ವಾಹಕ ಖಾತೆ ರಚಿಸಿ",
        "create_staff_note": "ಅಧಿಕೃತ ಶಿಕ್ಷಕ ಅಥವಾ ನಿರ್ವಾಹಕ ಖಾತೆಯನ್ನು ರಚಿಸಿ. ತಾತ್ಕಾಲಿಕ ಗುಪ್ತಪದದಿಂದ ತಕ್ಷಣ ಸೈನ್ ಇನ್ ಮಾಡಬಹುದು.",
        "department": "ವಿಭಾಗ / ವಿಷಯಗಳು",
        "ph_department": "ಉದಾ. ಕಂಪ್ಯೂಟರ್ ಸೈನ್ಸ್ / DBMS",
        "temp_password": "ತಾತ್ಕಾಲಿಕ ಗುಪ್ತಪದ",
        "manage_accounts": "ಖಾತೆಗಳ ನಿರ್ವಹಣೆ",
        "reset_password": "ಗುಪ್ತಪದ ಮರುಹೊಂದಿಸಿ",
        "new_password": "ಹೊಸ ಗುಪ್ತಪದ",
        "deactivate": "ನಿಷ್ಕ್ರಿಯಗೊಳಿಸಿ",
        "activate": "ಸಕ್ರಿಯಗೊಳಿಸಿ",
        "status": "ಸ್ಥಿತಿ",
        "active": "ಸಕ್ರಿಯ",
        "inactive": "ನಿಷ್ಕ್ರಿಯ",
        "staff_created": "%s (%s) ಗಾಗಿ ಖಾತೆ ರಚಿಸಲಾಗಿದೆ.",
        "password_reset": "%s ನ ಗುಪ್ತಪದ ನವೀಕರಿಸಲಾಗಿದೆ.",
        "account_status_changed": "%s ಖಾತೆ ಈಗ %s.",
        "account_removed": "%s ಖಾತೆಯನ್ನು ತೆಗೆದುಹಾಕಲಾಗಿದೆ.",
        # Demo accounts card
        "demo_accounts_title": "ನಮೂನಾ ಖಾತೆಗಳು",
        "demo_accounts_note": (
            "database.py ನಿಂದ ಸೃಷ್ಟಿಸಿದ ನಮೂನಾ ಖಾತೆಗಳು. ಒಂದೇ ಕ್ಲಿಕ್‌ನಲ್ಲಿ ಸೈನ್ ಇನ್ ಆಗಲು "
            "ಬಟನ್ ಒತ್ತಿ, ಅಥವಾ ಬಳಕೆದಾರ ಹೆಸರು ಮತ್ತು ಗುಪ್ತಪದವನ್ನು ನಕಲಿಸಿ."
        ),
        # Messages
        "wrong_credentials": "ತಪ್ಪಾದ ಬಳಕೆದಾರ ಹೆಸರು ಅಥವಾ ಗುಪ್ತಪದ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
        "password_mismatch": "ಎರಡೂ ಗುಪ್ತಪದಗಳು ಹೊಂದಿಕೆಯಾಗುತ್ತಿಲ್ಲ.",
        "fields_required": "ಬಳಕೆದಾರ ಹೆಸರು, ಪೂರ್ಣ ಹೆಸರು ಮತ್ತು ಗುಪ್ತಪದ ಅಗತ್ಯವಿದೆ.",
        "account_ready": "ಖಾತೆ ರಚಿಸಲಾಗಿದೆ. ಈಗ ನೀವು ಸೈನ್ ಇನ್ ಆಗಿದ್ದೀರಿ.",
        "welcome_notification_title": "ಎಐ ಸ್ಟಡಿ ಗ್ಯಾಪ್ ಫೈಂಡರ್‌ಗೆ ಸ್ವಾಗತ",
        "welcome_notification_body": "ನಿಮ್ಮ ಖಾತೆ ಸಿದ್ಧವಾಗಿದೆ. ಪ್ರೊಫೈಲ್ ನಿರ್ಮಿಸಲು ಕ್ವಿಜ್‌ನಿಂದ ಪ್ರಾರಂಭಿಸಿ.",
        "admin_bootstrap_note": "ಡೀಫಾಲ್ಟ್ ನಿರ್ವಾಹಕ ರಚಿಸಲಾಗಿದೆ: %s / %s - ಸೈನ್ ಇನ್ ಆದ ನಂತರ ಗುಪ್ತಪದ ಬದಲಾಯಿಸಿ.",
        # Demo data
        "demo_data_badge": "ನಮೂನಾ ಡೇಟಾ",
        "demo_section_title": "ನಮೂನಾ ಡೇಟಾ",
        "demo_section_note": "ತ್ವರಿತ ಪ್ರದರ್ಶನಕ್ಕಾಗಿ ಐಚ್ಛಿಕ ನಮೂನಾ ತರಗತಿ, ಕ್ವಿಜ್ ಮತ್ತು ಪ್ರತಿಕ್ರಿಯೆ.",
        "demo_already_loaded": "ನಮೂನಾ ಡೇಟಾ ಈಗಾಗಲೇ ಲೋಡ್ ಆಗಿದೆ.",
        "load_demo": "ನಮೂನಾ ಡೇಟಾ ಲೋಡ್ ಮಾಡಿ",
        # Sidebar
        "language": "ಭಾಷೆ",
        "menu": "ಮೆನು",
        "notifications": "ಅಧಿಸೂಚನೆಗಳು",
        "no_notifications": "ಇನ್ನೂ ಯಾವುದೇ ಅಧಿಸೂಚನೆಗಳಿಲ್ಲ.",
        "mark_all_read": "ಎಲ್ಲವನ್ನೂ ಓದಿದೆ ಎಂದು ಗುರುತಿಸಿ",
        "logout": "ಲಾಗ್ ಔಟ್",
        "logged_in_as": "ಸೈನ್ ಇನ್ ಆಗಿರುವವರು",
        "student_portal": "ವಿದ್ಯಾರ್ಥಿ ಪೋರ್ಟಲ್",
        "teacher_portal": "ಶಿಕ್ಷಕ ಪೋರ್ಟಲ್",
        "admin_dashboard": "ನಿರ್ವಾಹಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
        # ESP32 standby status
        "esp32_title": "ESP32 ಹಾರ್ಡ್‌ವೇರ್",
        "esp32_standby": "ಸ್ಟ್ಯಾಂಡ್‌ಬೈ - ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ",
        "esp32_mode": "ವೆಬ್ ಸಿಮ್ಯುಲೇಶನ್ ಮೋಡ್",
        "esp32_note": (
            "ಪ್ರತಿಕ್ರಿಯೆ ಬಟನ್‌ಗಳು ವೆಬ್ ಇಂಟರ್‌ಫೇಸ್‌ನಲ್ಲಿ ಕಾರ್ಯನಿರ್ವಹಿಸುತ್ತವೆ ಮತ್ತು ಸ್ಥಳೀಯ "
            "ಡೇಟಾಬೇಸ್‌ಗೆ ಉಳಿಸಲಾಗುತ್ತದೆ. ಈ ಆವೃತ್ತಿಯಲ್ಲಿ ಯಾವುದೇ ವೈರ್‌ಲೆಸ್ ಸಾಧನ ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ."
        ),
        "security_note": "ಗುಪ್ತಪದಗಳನ್ನು ಉಪ್ಪುಸಹಿತ PBKDF2-SHA256 ಹ್ಯಾಶ್ ಆಗಿ ಸಂಗ್ರಹಿಸಲಾಗುತ್ತದೆ.",
    },
}

_current = DEFAULT_LANGUAGE


def set_language(code):
    """Select the active language. Unknown codes fall back to English."""
    global _current
    _current = code if code in TRANSLATIONS else DEFAULT_LANGUAGE
    return _current


def get_language():
    """Return the currently selected language code."""
    return _current


def t(key, default=None):
    """Translate ``key`` for the active language with an English fallback."""
    language = TRANSLATIONS.get(_current, TRANSLATIONS[DEFAULT_LANGUAGE])
    if key in language:
        return language[key]
    if key in TRANSLATIONS[DEFAULT_LANGUAGE]:
        return TRANSLATIONS[DEFAULT_LANGUAGE][key]
    return default if default is not None else key
