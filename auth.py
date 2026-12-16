"""Password hashing and account helpers.

Passwords are never stored in plain text. Each account keeps a random salt and a
PBKDF2-SHA256 hash (both hex encoded). Only the standard library is used, so the
application has no extra dependency for authentication.
"""

import hashlib
import hmac
import os

from database import (
    create_user,
    get_user_by_username,
    set_must_change_password,
    update_password,
)

ITERATIONS = 200_000
ROLES = ("student", "teacher", "admin")


def hash_password(password, salt=None):
    """Return (hash_hex, salt_hex) for a password."""
    if salt is None:
        salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    ).hex()
    return digest, salt


def verify_password(password, password_hash, salt):
    """Constant-time comparison of a login attempt against the stored hash."""
    digest, _ = hash_password(password, salt)
    return hmac.compare_digest(digest, password_hash)


def register_user(username, password, role, full_name, email=None, class_name=None,
                  must_change_password=False):
    """Create an account. Returns (user_id, error_message).

    ``must_change_password`` is set when an administrator issues a temporary
    password: the account then has to pick a new password at its first sign-in.
    """
    username = (username or "").strip()
    full_name = (full_name or "").strip()

    if not username or not password or not full_name:
        return None, "Username, password and full name are required."
    if role not in ROLES:
        return None, "Role must be student, teacher or admin."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."
    if get_user_by_username(username):
        return None, "That username is already taken."

    password_hash, salt = hash_password(password)
    user_id = create_user(
        username,
        password_hash,
        salt,
        role,
        full_name,
        email,
        class_name,
        must_change_password=must_change_password,
    )
    return user_id, None


def authenticate(username, password):
    """Return the user dict when the credentials are correct, otherwise None.

    A deactivated account (``is_active = 0``) is rejected even with the right
    password, so an administrator can suspend access without deleting history.
    """
    user = get_user_by_username((username or "").strip())
    if not user:
        return None
    if not user.get("is_active", 1):
        return None
    if verify_password(password or "", user["password_hash"], user["salt"]):
        return user
    return None


def change_password(user_id, new_password, must_change=False):
    """Set a new password.

    By default the first-login flag is cleared (the user has chosen their own
    password). An administrator reset passes ``must_change=True`` so the teacher
    is asked to choose a private password again at the next sign-in.
    """
    if len(new_password) < 6:
        return "Password must be at least 6 characters."
    password_hash, salt = hash_password(new_password)
    update_password(user_id, password_hash, salt)
    set_must_change_password(user_id, must_change)
    return None
