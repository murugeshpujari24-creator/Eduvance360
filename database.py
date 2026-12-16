"""Data-access layer for AI Study Gap Finder.

Everything the application stores lives in a single SQLite file (``study_gap.db``)
next to this module, so accounts, quizzes, feedback and performance records
survive an application restart.

Tables created here
-------------------
users            accounts (student / teacher / admin)
subjects         subjects taught on the platform
topics           topics belonging to a subject
quizzes          a quiz belongs to one subject + one topic
questions        multiple-choice questions of a quiz
attempts         one quiz attempt by one student
attempt_answers  one row per answered question of an attempt
class_feedback   the three-colour classroom feedback (green / yellow / red)
resources        learning resources attached to a subject / topic
doubts           student questions and the assistant / teacher answers
notifications    per-user messages
activity_log     audit trail shown in the administrator dashboard
quiz_results     one summary row per quiz attempt (score + missed topics)
classroom_feedback  three-colour feedback row (color_code / note / source)
mistake_analyses    AI / offline root-cause diagnosis of a student's mistakes
remedial_assignments  remedial task a teacher assigns to one student
subject_teachers    which teacher teaches which subject / section

``notifications`` carries ``message`` and ``link_tab`` in addition to the
original ``title`` / ``body`` pair: ``link_tab`` names the portal page the
notification should open, which is what makes the cross-role interlinking work.

``class_feedback`` is the table the live three-colour form writes to.
``quiz_results`` and ``classroom_feedback`` are the newer, simpler shapes named
in the specification; they are created and seeded here as well, so either shape
can be used without losing anything the application already stores.

The two tables ``feedback`` and ``quiz_answers`` belong to the earlier version of
this project. They are left untouched so no previously entered data is lost.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "study_gap.db"

# Three-colour classroom feedback -------------------------------------------------
GREEN = "green"
YELLOW = "yellow"
RED = "red"
FEEDBACK_STATUSES = (GREEN, YELLOW, RED)

# The ``classroom_feedback`` table stores the colour in upper case.
GREEN_CODE = "GREEN"
YELLOW_CODE = "YELLOW"
RED_CODE = "RED"
COLOR_CODES = (GREEN_CODE, YELLOW_CODE, RED_CODE)

# A remedial task moves from Pending to Completed; nothing else is allowed.
PENDING = "Pending"
COMPLETED = "Completed"
REMEDIAL_STATUSES = (PENDING, COMPLETED)

#: A quiz score below this percentage is treated as a critical learning gap and
#: automatically raises a notification for the subject's teacher.
LOW_SCORE_PERCENT = 55

# ---------------------------------------------------------------- demonstration
# Everything below is demo content. It is written once, only when the table it
# fills is still empty, and every row it creates is marked as demo data.

#: The two institution accounts that always exist. They are created on every
#: start (and their password re-applied), so the credentials below are the ones
#: that sign in. Only a Student can be registered from the public form, so these
#: staff roles can never be self-registered.
#: username, password, role, full name
AUTHORIZED_ACCOUNTS = (
    ("Archana", "Archana@0987", "teacher", "Archana"),
    ("Murugesh", "murugesh@6543", "admin", "Murugesh"),
)

#: Logins that an earlier build seeded by default; they are removed on startup.
RETIRED_USERNAMES = ("admin", "ria")

DEMO_ACCOUNTS = (
    # username, password, role, full name, section
    ("rohan", "stud123", "student", "Rohan Verma", "CSE-A"),
    ("aisha", "stud123", "student", "Aisha Khan", "CSE-A"),
    ("karan", "stud123", "student", "Karan Mehta", "CSE-A"),
)

DEMO_SUBJECTS = (
    # name, code, schedule_time, room, resource_url
    ("Mathematics", "MATH101", "Mon 09:00", "Room 101", "https://www.khanacademy.org/math"),
    ("Python Programming", "PY101", "Tue 10:00", "Lab 2", "https://docs.python.org/3/tutorial/"),
    ("Computer Science", "CS101", "Wed 11:00", "Room 204", "https://www.geeksforgeeks.org/"),
    ("English", "ENG101", "Thu 09:30", "Room 108", "https://learnenglish.britishcouncil.org/"),
)

DEMO_QUESTIONS = (
    (
        "Which symbol assigns a value to a variable?",
        ["=", "==", "=>", ":="],
        0,
        "A single '=' stores a value, while '==' compares two values.",
    ),
    (
        "How many times does the loop 'for i in range(3)' repeat?",
        ["2", "3", "4", "0"],
        1,
        "range(3) produces 0, 1 and 2, so the body runs three times.",
    ),
    (
        "Which keyword defines a function in Python?",
        ["func", "def", "function", "define"],
        1,
        "Python functions start with the 'def' keyword.",
    ),
    (
        "Solve for x:  2x + 3 = 11",
        ["4", "5", "6", "7"],
        0,
        "Subtract 3 to get 2x = 8, then divide by 2 to get x = 4.",
    ),
    (
        "What is the sum of the angles inside a triangle?",
        ["90 degrees", "180 degrees", "270 degrees", "360 degrees"],
        1,
        "Every triangle has interior angles that add up to 180 degrees.",
    ),
)

DEMO_MISSED_TOPICS = ("Variables", "Loops", "Functions", "Algorithms", "Geometry")


def get_connection():
    # ``check_same_thread=False`` lets Streamlit reuse one SQLite file from the
    # different threads it runs the script in. Every call opens and closes its
    # own connection, so no state is shared between them.
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    """Create every table if it does not exist yet. Safe to call on every start."""
    connection = get_connection()
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT,
            class_name TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject_id INTEGER NOT NULL,
            topic_id INTEGER NOT NULL,
            created_by INTEGER,
            duration_min INTEGER NOT NULL DEFAULT 10,
            is_published INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_index INTEGER NOT NULL,
            FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            submitted_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS attempt_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attempt_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            chosen_index INTEGER NOT NULL,
            is_correct INTEGER NOT NULL,
            FOREIGN KEY (attempt_id) REFERENCES attempts (id) ON DELETE CASCADE,
            FOREIGN KEY (question_id) REFERENCES questions (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS class_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            topic_id INTEGER,
            lesson TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER,
            topic_id INTEGER,
            title TEXT NOT NULL,
            url TEXT,
            description TEXT,
            rtype TEXT NOT NULL DEFAULT 'link',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS doubts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER,
            topic_id INTEGER,
            question TEXT NOT NULL,
            answer TEXT,
            answered_by TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT NOT NULL,
            body TEXT,
            message TEXT,
            link_tab TEXT,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            detail TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            missed_topics TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            is_demo INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS classroom_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            color_code TEXT NOT NULL,
            note TEXT,
            source TEXT NOT NULL DEFAULT 'web',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            is_demo INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS mistake_analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            student_name TEXT,
            subject TEXT,
            topic TEXT,
            score REAL,
            wrong_questions TEXT,
            diagnosis TEXT NOT NULL,
            model TEXT,
            source TEXT NOT NULL DEFAULT 'Ollama AI',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS remedial_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER,
            student_id INTEGER NOT NULL,
            subject_id INTEGER,
            task_title TEXT NOT NULL,
            due_date TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (teacher_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS subject_teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            section TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            UNIQUE (subject_id, teacher_id),
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE,
            FOREIGN KEY (teacher_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            employee_id TEXT UNIQUE,
            department TEXT,
            phone TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS teacher_classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL,
            class_name TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            UNIQUE (teacher_id, class_name),
            FOREIGN KEY (teacher_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_topics_subject ON topics (subject_id);
        CREATE INDEX IF NOT EXISTS idx_questions_quiz ON questions (quiz_id);
        CREATE INDEX IF NOT EXISTS idx_attempts_student ON attempts (student_id);
        CREATE INDEX IF NOT EXISTS idx_answers_attempt ON attempt_answers (attempt_id);
        CREATE INDEX IF NOT EXISTS idx_feedback_student ON class_feedback (student_id);
        CREATE INDEX IF NOT EXISTS idx_quiz_results_student ON quiz_results (student_id);
        CREATE INDEX IF NOT EXISTS idx_classroom_feedback_student ON classroom_feedback (student_id);
        CREATE INDEX IF NOT EXISTS idx_mistake_analyses_student ON mistake_analyses (student_id);
        CREATE INDEX IF NOT EXISTS idx_remedial_student ON remedial_assignments (student_id);
        CREATE INDEX IF NOT EXISTS idx_remedial_teacher ON remedial_assignments (teacher_id);
        CREATE INDEX IF NOT EXISTS idx_subject_teachers_subject ON subject_teachers (subject_id);
        CREATE INDEX IF NOT EXISTS idx_teachers_user ON teachers (user_id);
        CREATE INDEX IF NOT EXISTS idx_teacher_classes_teacher ON teacher_classes (teacher_id);
        CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (user_id);
        """
    )
    _migrate_schema(connection)
    connection.commit()
    connection.close()
    _seed_reference_data()
    _ensure_authorized_accounts()


def _ensure_column(connection, table, column, ddl):
    """Run ``ALTER TABLE ... ADD COLUMN`` only when the column is still missing."""
    existing = {row["name"] for row in connection.execute("PRAGMA table_info(%s)" % table)}
    if column not in existing:
        connection.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, ddl))


def _migrate_schema(connection):
    """Add the columns that were introduced after the first release.

    ``ALTER TABLE ... ADD COLUMN`` keeps every existing row, so a database that
    was created by an older version of the application keeps working.
    """
    _ensure_column(connection, "users", "section", "TEXT")
    _ensure_column(connection, "users", "is_demo", "INTEGER NOT NULL DEFAULT 0")
    # ``is_active`` lets an administrator deactivate an account without deleting
    # it and its history; a deactivated account can no longer sign in.
    _ensure_column(connection, "users", "is_active", "INTEGER NOT NULL DEFAULT 1")
    # ``must_change_password`` is set when the administrator issues a temporary
    # password. While it is 1 the account cannot reach its dashboard: the first
    # sign-in is redirected to the Change Password screen.
    _ensure_column(connection, "users", "must_change_password", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(connection, "subjects", "schedule_time", "TEXT")
    _ensure_column(connection, "subjects", "room", "TEXT")
    _ensure_column(connection, "subjects", "resource_url", "TEXT")
    _ensure_column(connection, "questions", "explanation", "TEXT")
    # ``source`` marks where a quiz / question came from, e.g. 'Ollama AI'.
    _ensure_column(connection, "quizzes", "source", "TEXT")
    _ensure_column(connection, "questions", "source", "TEXT")
    # ``message`` / ``link_tab`` let a notification carry the cross-role text and
    # the portal page it should open.
    _ensure_column(connection, "notifications", "message", "TEXT")
    _ensure_column(connection, "notifications", "link_tab", "TEXT")


# --------------------------------------------------------------------------- users

def create_user(username, password_hash, salt, role, full_name, email=None, class_name=None, is_demo=0, must_change_password=0):
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT INTO users
            (username, password_hash, salt, role, full_name, email, class_name, section, is_demo, must_change_password)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            username,
            password_hash,
            salt,
            role,
            full_name,
            email,
            class_name,
            class_name,
            1 if is_demo else 0,
            1 if must_change_password else 0,
        ),
    )
    connection.commit()
    user_id = cursor.lastrowid
    connection.close()
    return user_id


def get_user_by_username(username):
    connection = get_connection()
    row = connection.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    connection.close()
    return dict(row) if row else None


def get_user(user_id):
    connection = get_connection()
    row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    connection.close()
    return dict(row) if row else None


def list_users(role=None):
    connection = get_connection()
    if role:
        rows = connection.execute(
            "SELECT * FROM users WHERE role = ? ORDER BY full_name", (role,)
        ).fetchall()
    else:
        rows = connection.execute("SELECT * FROM users ORDER BY role, full_name").fetchall()
    connection.close()
    return [dict(row) for row in rows]


def delete_user(user_id):
    connection = get_connection()
    connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
    connection.commit()
    connection.close()


def update_password(user_id, password_hash, salt):
    connection = get_connection()
    connection.execute(
        "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
        (password_hash, salt, user_id),
    )
    connection.commit()
    connection.close()


def set_user_active(user_id, is_active):
    """Enable or disable an account. A disabled account cannot sign in."""
    connection = get_connection()
    connection.execute(
        "UPDATE users SET is_active = ? WHERE id = ?",
        (1 if is_active else 0, user_id),
    )
    connection.commit()
    connection.close()


# ---------------------------------------------------------------- subjects & topics

def create_subject(name, code=None, schedule_time=None, room=None, resource_url=None):
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO subjects (name, code, schedule_time, room, resource_url)
        VALUES (?, ?, ?, ?, ?)
        """,
        (name, code, schedule_time, room, resource_url),
    )
    connection.commit()
    row = connection.execute("SELECT id FROM subjects WHERE name = ?", (name,)).fetchone()
    connection.close()
    return row["id"] if row else cursor.lastrowid


def list_subjects():
    connection = get_connection()
    rows = connection.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    connection.close()
    return [dict(row) for row in rows]


def delete_subject(subject_id):
    connection = get_connection()
    connection.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    connection.commit()
    connection.close()


def create_topic(subject_id, name):
    connection = get_connection()
    cursor = connection.execute(
        "INSERT INTO topics (subject_id, name) VALUES (?, ?)", (subject_id, name)
    )
    connection.commit()
    topic_id = cursor.lastrowid
    connection.close()
    return topic_id


def list_topics(subject_id=None):
    connection = get_connection()
    if subject_id:
        rows = connection.execute(
            """
            SELECT t.*, s.name AS subject_name
            FROM topics t JOIN subjects s ON s.id = t.subject_id
            WHERE t.subject_id = ? ORDER BY t.name
            """,
            (subject_id,),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT t.*, s.name AS subject_name
            FROM topics t JOIN subjects s ON s.id = t.subject_id
            ORDER BY s.name, t.name
            """
        ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def delete_topic(topic_id):
    connection = get_connection()
    connection.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    connection.commit()
    connection.close()


# ------------------------------------------------------------------------- quizzes

def create_quiz(title, subject_id, topic_id, created_by=None, duration_min=10, is_published=1, source=None):
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT INTO quizzes (title, subject_id, topic_id, created_by, duration_min, is_published, source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (title, subject_id, topic_id, created_by, duration_min, is_published, source),
    )
    connection.commit()
    quiz_id = cursor.lastrowid
    connection.close()
    return quiz_id


def list_quizzes(subject_id=None, published_only=False):
    query = """
        SELECT q.*, s.name AS subject_name, t.name AS topic_name,
               (SELECT COUNT(*) FROM questions qu WHERE qu.quiz_id = q.id) AS question_count
        FROM quizzes q
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
    """
    conditions = []
    params = []
    if subject_id:
        conditions.append("q.subject_id = ?")
        params.append(subject_id)
    if published_only:
        conditions.append("q.is_published = 1")
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY q.created_at DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def get_quiz(quiz_id):
    connection = get_connection()
    row = connection.execute(
        """
        SELECT q.*, s.name AS subject_name, t.name AS topic_name
        FROM quizzes q
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
        WHERE q.id = ?
        """,
        (quiz_id,),
    ).fetchone()
    connection.close()
    return dict(row) if row else None


def set_quiz_published(quiz_id, is_published):
    connection = get_connection()
    connection.execute(
        "UPDATE quizzes SET is_published = ? WHERE id = ?", (1 if is_published else 0, quiz_id)
    )
    connection.commit()
    connection.close()


def delete_quiz(quiz_id):
    connection = get_connection()
    connection.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
    connection.commit()
    connection.close()


def add_question(quiz_id, text, options, correct_index, explanation=None, source=None):
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO questions (quiz_id, text, option_a, option_b, option_c, option_d, correct_index, explanation, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (quiz_id, text, options[0], options[1], options[2], options[3], correct_index, explanation, source),
    )
    connection.commit()
    connection.close()


def list_questions(quiz_id):
    connection = get_connection()
    rows = connection.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY id", (quiz_id,)
    ).fetchall()
    connection.close()
    result = []
    for row in rows:
        item = dict(row)
        item["options"] = [item["option_a"], item["option_b"], item["option_c"], item["option_d"]]
        result.append(item)
    return result


def delete_question(question_id):
    connection = get_connection()
    connection.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    connection.commit()
    connection.close()


def update_question(question_id, text, options, correct_index, explanation=None):
    """Rewrite one stored question in place (used by the AI Quiz Studio preview)."""
    connection = get_connection()
    connection.execute(
        """
        UPDATE questions
        SET text = ?, option_a = ?, option_b = ?, option_c = ?, option_d = ?,
            correct_index = ?, explanation = ?
        WHERE id = ?
        """,
        (
            text,
            options[0],
            options[1],
            options[2],
            options[3],
            correct_index,
            explanation,
            question_id,
        ),
    )
    connection.commit()
    connection.close()


# ------------------------------------------------------------------------ attempts

def create_attempt(quiz_id, student_id, score, total):
    connection = get_connection()
    cursor = connection.execute(
        "INSERT INTO attempts (quiz_id, student_id, score, total) VALUES (?, ?, ?, ?)",
        (quiz_id, student_id, score, total),
    )
    connection.commit()
    attempt_id = cursor.lastrowid
    connection.close()
    return attempt_id


def save_attempt_answers(attempt_id, entries):
    """entries: list of (question_id, chosen_index, is_correct)."""
    if not entries:
        return
    connection = get_connection()
    connection.executemany(
        """
        INSERT INTO attempt_answers (attempt_id, question_id, chosen_index, is_correct)
        VALUES (?, ?, ?, ?)
        """,
        [(attempt_id, q, c, i) for q, c, i in entries],
    )
    connection.commit()
    connection.close()


def list_attempts(student_id=None, quiz_id=None, subject_id=None):
    query = """
        SELECT a.*, q.title AS quiz_title, q.subject_id, q.topic_id,
               s.name AS subject_name, t.name AS topic_name,
               u.full_name AS student_name, u.username AS student_username
        FROM attempts a
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
        JOIN users u ON u.id = a.student_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("a.student_id = ?")
        params.append(student_id)
    if quiz_id:
        conditions.append("a.quiz_id = ?")
        params.append(quiz_id)
    if subject_id:
        conditions.append("q.subject_id = ?")
        params.append(subject_id)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY a.submitted_at DESC, a.id DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def get_attempt(attempt_id):
    connection = get_connection()
    row = connection.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    connection.close()
    return dict(row) if row else None


def get_attempt_review(attempt_id):
    """Return each answered question with the student choice and the correct option."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT qu.id AS question_id, qu.text, qu.option_a, qu.option_b, qu.option_c,
               qu.option_d, qu.correct_index, aa.chosen_index, aa.is_correct
        FROM attempt_answers aa
        JOIN questions qu ON qu.id = aa.question_id
        WHERE aa.attempt_id = ?
        ORDER BY aa.id
        """,
        (attempt_id,),
    ).fetchall()
    connection.close()
    review = []
    for row in rows:
        item = dict(row)
        item["options"] = [item["option_a"], item["option_b"], item["option_c"], item["option_d"]]
        review.append(item)
    return review


def list_mistakes(student_id, limit=10):
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT qu.text, qu.option_a, qu.option_b, qu.option_c, qu.option_d,
               qu.correct_index, aa.chosen_index, s.name AS subject_name, t.name AS topic_name,
               a.submitted_at
        FROM attempt_answers aa
        JOIN attempts a ON a.id = aa.attempt_id
        JOIN questions qu ON qu.id = aa.question_id
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
        WHERE a.student_id = ? AND aa.is_correct = 0
        ORDER BY a.submitted_at DESC, aa.id DESC
        LIMIT ?
        """,
        (student_id, limit),
    ).fetchall()
    connection.close()
    result = []
    for row in rows:
        item = dict(row)
        item["options"] = [item["option_a"], item["option_b"], item["option_c"], item["option_d"]]
        result.append(item)
    return result


# ------------------------------------------------------------- master/gap analysis

def get_student_topic_stats(student_id):
    """Accuracy per topic for one student, the raw input of the gap engine."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT q.subject_id, s.name AS subject, q.topic_id, t.name AS topic,
               COUNT(*) AS attempts, SUM(aa.is_correct) AS correct
        FROM attempt_answers aa
        JOIN attempts a ON a.id = aa.attempt_id
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
        WHERE a.student_id = ?
        GROUP BY q.subject_id, q.topic_id
        ORDER BY s.name, t.name
        """,
        (student_id,),
    ).fetchall()
    connection.close()
    return [_with_accuracy(dict(row)) for row in rows]


def get_class_topic_stats(subject_id=None):
    """Accuracy per topic across every student, used by the teacher dashboard."""
    query = """
        SELECT q.subject_id, s.name AS subject, q.topic_id, t.name AS topic,
               COUNT(*) AS attempts, SUM(aa.is_correct) AS correct
        FROM attempt_answers aa
        JOIN attempts a ON a.id = aa.attempt_id
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
    """
    params = ()
    if subject_id:
        query += " WHERE q.subject_id = ?"
        params = (subject_id,)
    query += " GROUP BY q.subject_id, q.topic_id ORDER BY s.name, t.name"

    connection = get_connection()
    rows = connection.execute(query, params).fetchall()
    connection.close()
    return [_with_accuracy(dict(row)) for row in rows]


def get_student_topic_history(student_id, topic_id):
    """Every answer of a student inside one topic, oldest first."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT a.id AS attempt_id, a.submitted_at, aa.is_correct, aa.question_id
        FROM attempt_answers aa
        JOIN attempts a ON a.id = aa.attempt_id
        JOIN quizzes q ON q.id = a.quiz_id
        WHERE a.student_id = ? AND q.topic_id = ?
        ORDER BY a.submitted_at, aa.id
        """,
        (student_id, topic_id),
    ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def get_student_attempt_timeline(student_id):
    """Accuracy of each attempt over time, oldest first (progress tracking)."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT a.id, a.submitted_at, a.score, a.total,
               s.name AS subject_name, t.name AS topic_name, q.title AS quiz_title
        FROM attempts a
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN subjects s ON s.id = q.subject_id
        JOIN topics t ON t.id = q.topic_id
        WHERE a.student_id = ?
        ORDER BY a.submitted_at, a.id
        """,
        (student_id,),
    ).fetchall()
    connection.close()
    timeline = []
    for row in rows:
        item = dict(row)
        item["accuracy"] = round(item["score"] / item["total"], 3) if item["total"] else 0.0
        timeline.append(item)
    return timeline


def _with_accuracy(row):
    attempts = row["attempts"]
    correct = row["correct"] or 0
    row["correct"] = correct
    row["accuracy"] = round(correct / attempts, 3) if attempts else 0.0
    return row


# ----------------------------------------------------------- three-colour feedback

def save_class_feedback(student_id, subject_id, topic_id, lesson, status):
    if status not in FEEDBACK_STATUSES:
        raise ValueError("status must be one of %s" % (FEEDBACK_STATUSES,))
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO class_feedback (student_id, subject_id, topic_id, lesson, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (student_id, subject_id, topic_id, lesson, status),
    )
    connection.commit()
    connection.close()


def list_class_feedback(student_id=None, subject_id=None, status=None):
    query = """
        SELECT f.*, u.full_name AS student_name, u.username AS student_username,
               s.name AS subject_name, t.name AS topic_name
        FROM class_feedback f
        JOIN users u ON u.id = f.student_id
        JOIN subjects s ON s.id = f.subject_id
        LEFT JOIN topics t ON t.id = f.topic_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("f.student_id = ?")
        params.append(student_id)
    if subject_id:
        conditions.append("f.subject_id = ?")
        params.append(subject_id)
    if status:
        conditions.append("f.status = ?")
        params.append(status)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY f.created_at DESC, f.id DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def count_feedback_by_status():
    connection = get_connection()
    rows = connection.execute(
        "SELECT status, COUNT(*) AS total FROM class_feedback GROUP BY status"
    ).fetchall()
    connection.close()
    counts = {GREEN: 0, YELLOW: 0, RED: 0}
    for row in rows:
        counts[row["status"]] = row["total"]
    return counts


# ----------------------------------------------------------------------- resources

def add_resource(subject_id, topic_id, title, url, description, rtype="link"):
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO resources (subject_id, topic_id, title, url, description, rtype)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (subject_id, topic_id, title, url, description, rtype),
    )
    connection.commit()
    connection.close()


def list_resources(subject_id=None, topic_id=None):
    query = """
        SELECT r.*, s.name AS subject_name, t.name AS topic_name
        FROM resources r
        LEFT JOIN subjects s ON s.id = r.subject_id
        LEFT JOIN topics t ON t.id = r.topic_id
    """
    conditions = []
    params = []
    if subject_id:
        conditions.append("r.subject_id = ?")
        params.append(subject_id)
    if topic_id:
        conditions.append("r.topic_id = ?")
        params.append(topic_id)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY s.name, t.name, r.title"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def delete_resource(resource_id):
    connection = get_connection()
    connection.execute("DELETE FROM resources WHERE id = ?", (resource_id,))
    connection.commit()
    connection.close()


# -------------------------------------------------------------------------- doubts

def create_doubt(student_id, subject_id, topic_id, question, answer=None, status="open"):
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO doubts (student_id, subject_id, topic_id, question, answer, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (student_id, subject_id, topic_id, question, answer, status),
    )
    connection.commit()
    connection.close()


def list_doubts(student_id=None, status=None):
    query = """
        SELECT d.*, u.full_name AS student_name, s.name AS subject_name, t.name AS topic_name
        FROM doubts d
        JOIN users u ON u.id = d.student_id
        LEFT JOIN subjects s ON s.id = d.subject_id
        LEFT JOIN topics t ON t.id = d.topic_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("d.student_id = ?")
        params.append(student_id)
    if status:
        conditions.append("d.status = ?")
        params.append(status)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY d.created_at DESC, d.id DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def answer_doubt(doubt_id, answer, answered_by):
    connection = get_connection()
    connection.execute(
        "UPDATE doubts SET answer = ?, answered_by = ?, status = 'answered' WHERE id = ?",
        (answer, answered_by, doubt_id),
    )
    connection.commit()
    connection.close()


# ------------------------------------------------------------------- notifications

def add_notification(user_id, title, body=None, message=None, link_tab=None):
    """Insert one notification for ``user_id`` (``None`` broadcasts to everyone).

    ``message`` is the readable cross-role sentence and ``link_tab`` names the
    portal page the notification should open when the reader clicks it.
    """
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO notifications (user_id, title, body, message, link_tab)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, title, body, message or body, link_tab),
    )
    connection.commit()
    connection.close()


def list_notifications(user_id, unread_only=False):
    query = "SELECT * FROM notifications WHERE (user_id = ? OR user_id IS NULL)"
    params = [user_id]
    if unread_only:
        query += " AND is_read = 0"
    query += " ORDER BY created_at DESC, id DESC LIMIT 50"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def count_unread_notifications(user_id):
    """Number of unread notifications - the badge shown on each dashboard."""
    connection = get_connection()
    row = connection.execute(
        "SELECT COUNT(*) FROM notifications WHERE (user_id = ? OR user_id IS NULL) AND is_read = 0",
        (user_id,),
    ).fetchone()
    connection.close()
    return row[0] if row else 0


def mark_notifications_read(user_id):
    connection = get_connection()
    connection.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_id = ? OR user_id IS NULL", (user_id,)
    )
    connection.commit()
    connection.close()


def mark_notification_read(notification_id):
    """Mark one notification as read (used when its link is opened)."""
    connection = get_connection()
    connection.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
    connection.commit()
    connection.close()


def notify_subject_teachers(subject_id=None, title=None, body=None, message=None, link_tab=None,
                            exclude_user_id=None):
    """Send one notification to every teacher linked to ``subject_id``.

    When a subject has no explicit teacher assignment the notification is
    broadcast (``user_id = None``) so no signal is ever silently dropped. The
    number of recipients is returned so the caller can log what happened.
    """
    recipients = [row["id"] for row in teachers_for_subject(subject_id)]
    if exclude_user_id is not None:
        recipients = [user_id for user_id in recipients if user_id != exclude_user_id]

    if not recipients:
        add_notification(None, title, body, message=message, link_tab=link_tab)
        return 0

    for user_id in recipients:
        add_notification(user_id, title, body, message=message, link_tab=link_tab)
    return len(recipients)


# ------------------------------------------------------------------ activity / stats

def log_activity(user_id, action, detail=None):
    connection = get_connection()
    connection.execute(
        "INSERT INTO activity_log (user_id, action, detail) VALUES (?, ?, ?)",
        (user_id, action, detail),
    )
    connection.commit()
    connection.close()


def list_activity(limit=100):
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT al.*, u.full_name AS user_name, u.role AS user_role
        FROM activity_log al
        LEFT JOIN users u ON u.id = al.user_id
        ORDER BY al.created_at DESC, al.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def platform_stats():
    connection = get_connection()
    stats = {
        "students": connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'student'"
        ).fetchone()[0],
        "teachers": connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'teacher'"
        ).fetchone()[0],
        "admins": connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin'"
        ).fetchone()[0],
        "subjects": connection.execute("SELECT COUNT(*) FROM subjects").fetchone()[0],
        "topics": connection.execute("SELECT COUNT(*) FROM topics").fetchone()[0],
        "quizzes": connection.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0],
        "questions": connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
        "attempts": connection.execute("SELECT COUNT(*) FROM attempts").fetchone()[0],
        "feedback": connection.execute("SELECT COUNT(*) FROM class_feedback").fetchone()[0],
        "resources": connection.execute("SELECT COUNT(*) FROM resources").fetchone()[0],
        "doubts": connection.execute("SELECT COUNT(*) FROM doubts").fetchone()[0],
        "open_doubts": connection.execute(
            "SELECT COUNT(*) FROM doubts WHERE status = 'open'"
        ).fetchone()[0],
    }
    connection.close()
    return stats


def legacy_feedback():
    """Read-only access to the feedback table of the previous version."""
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT * FROM feedback ORDER BY id DESC LIMIT 50"
        ).fetchall()
    except sqlite3.OperationalError:
        rows = []
    connection.close()
    return [dict(row) for row in rows]


# ----------------------------------------------- quiz_results (summary shape)

def save_quiz_result(student_id, subject_id, score, missed_topics=None, is_demo=0):
    """Store one summary quiz result (score plus the topics that were missed)."""
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT INTO quiz_results (student_id, subject_id, score, missed_topics, is_demo)
        VALUES (?, ?, ?, ?, ?)
        """,
        (student_id, subject_id, score, missed_topics, 1 if is_demo else 0),
    )
    connection.commit()
    result_id = cursor.lastrowid
    connection.close()
    return result_id


def list_quiz_results(student_id=None, subject_id=None):
    query = """
        SELECT r.*, u.full_name AS student_name, u.username AS student_username,
               s.name AS subject_name
        FROM quiz_results r
        JOIN users u ON u.id = r.student_id
        JOIN subjects s ON s.id = r.subject_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("r.student_id = ?")
        params.append(student_id)
    if subject_id:
        conditions.append("r.subject_id = ?")
        params.append(subject_id)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY r.created_at DESC, r.id DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


# ------------------------------------------------ mistake_analyses (AI tutor)

def save_mistake_analysis(student_name, subject, topic, score, wrong_questions, diagnosis,
                          model=None, source="Ollama AI", student_id=None):
    """Store one root-cause diagnosis for a student's wrong answers.

    ``wrong_questions`` may be a list of question texts; it is stored as one
    newline-separated text column so the row stays easy to read in any SQLite
    viewer.
    """
    if isinstance(wrong_questions, (list, tuple)):
        wrong_questions = "\n".join(str(item) for item in wrong_questions)
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT INTO mistake_analyses
            (student_id, student_name, subject, topic, score, wrong_questions, diagnosis, model, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (student_id, student_name, subject, topic, score, wrong_questions, diagnosis, model, source),
    )
    connection.commit()
    analysis_id = cursor.lastrowid
    connection.close()
    return analysis_id


def list_mistake_analyses(student_id=None, student_name=None, limit=20):
    query = "SELECT * FROM mistake_analyses"
    conditions = []
    params = []
    if student_id:
        conditions.append("student_id = ?")
        params.append(student_id)
    if student_name:
        conditions.append("student_name = ?")
        params.append(student_name)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY created_at DESC, id DESC LIMIT ?"
    params.append(limit)

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


# ------------------------------------- classroom_feedback (three-colour rows)

def save_classroom_feedback(student_id, subject_id, color_code, note=None, source="web", is_demo=0):
    """Store one three-colour feedback row (GREEN / YELLOW / RED)."""
    if color_code not in COLOR_CODES:
        raise ValueError("color_code must be one of %s" % (COLOR_CODES,))
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO classroom_feedback (student_id, subject_id, color_code, note, source, is_demo)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (student_id, subject_id, color_code, note, source, 1 if is_demo else 0),
    )
    connection.commit()
    connection.close()


def list_classroom_feedback(student_id=None, subject_id=None, color_code=None):
    query = """
        SELECT f.*, u.full_name AS student_name, u.username AS student_username,
               s.name AS subject_name
        FROM classroom_feedback f
        JOIN users u ON u.id = f.student_id
        JOIN subjects s ON s.id = f.subject_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("f.student_id = ?")
        params.append(student_id)
    if subject_id:
        conditions.append("f.subject_id = ?")
        params.append(subject_id)
    if color_code:
        conditions.append("f.color_code = ?")
        params.append(color_code)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY f.created_at DESC, f.id DESC"

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def count_classroom_feedback_by_color():
    connection = get_connection()
    rows = connection.execute(
        "SELECT color_code, COUNT(*) AS total FROM classroom_feedback GROUP BY color_code"
    ).fetchall()
    connection.close()
    counts = {code: 0 for code in COLOR_CODES}
    for row in rows:
        counts[row["color_code"]] = row["total"]
    return counts


# -------------------------------------------------- remedial assignments (teacher)
#
# A teacher raises one of these from the AI Risk Alerts card. The student sees it
# on their dashboard together with the notification that is pushed at the same
# moment, which is what links the two portals together.

def create_remedial_assignment(teacher_id, student_id, subject_id, task_title, due_date=None,
                               status=PENDING):
    """Assign one remedial task. Returns the new row id."""
    if status not in REMEDIAL_STATUSES:
        raise ValueError("status must be one of %s" % (REMEDIAL_STATUSES,))
    connection = get_connection()
    cursor = connection.execute(
        """
        INSERT INTO remedial_assignments
            (teacher_id, student_id, subject_id, task_title, due_date, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (teacher_id, student_id, subject_id, task_title, due_date, status),
    )
    connection.commit()
    assignment_id = cursor.lastrowid
    connection.close()
    return assignment_id


def list_remedial_assignments(student_id=None, teacher_id=None, status=None, limit=50):
    query = """
        SELECT ra.*, u.full_name AS student_name, t.full_name AS teacher_name, s.name AS subject_name
        FROM remedial_assignments ra
        LEFT JOIN users u ON u.id = ra.student_id
        LEFT JOIN users t ON t.id = ra.teacher_id
        LEFT JOIN subjects s ON s.id = ra.subject_id
    """
    conditions = []
    params = []
    if student_id:
        conditions.append("ra.student_id = ?")
        params.append(student_id)
    if teacher_id:
        conditions.append("ra.teacher_id = ?")
        params.append(teacher_id)
    if status:
        conditions.append("ra.status = ?")
        params.append(status)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY ra.created_at DESC, ra.id DESC LIMIT ?"
    params.append(limit)

    connection = get_connection()
    rows = connection.execute(query, tuple(params)).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def set_remedial_status(assignment_id, status):
    """Move one remedial task to Pending or Completed."""
    if status not in REMEDIAL_STATUSES:
        raise ValueError("status must be one of %s" % (REMEDIAL_STATUSES,))
    connection = get_connection()
    connection.execute(
        "UPDATE remedial_assignments SET status = ? WHERE id = ?", (status, assignment_id)
    )
    connection.commit()
    connection.close()


def count_remedial_assignments(student_id=None, status=None):
    query = "SELECT COUNT(*) FROM remedial_assignments"
    conditions = []
    params = []
    if student_id:
        conditions.append("student_id = ?")
        params.append(student_id)
    if status:
        conditions.append("status = ?")
        params.append(status)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    connection = get_connection()
    row = connection.execute(query, tuple(params)).fetchone()
    connection.close()
    return row[0] if row else 0


# ------------------------------------------------- subject / teacher assignments

def assign_teacher_to_subject(subject_id, teacher_id, section=None):
    """Link a teacher to a subject (and optionally a section). Idempotent."""
    connection = get_connection()
    connection.execute(
        """
        INSERT OR IGNORE INTO subject_teachers (subject_id, teacher_id, section)
        VALUES (?, ?, ?)
        """,
        (subject_id, teacher_id, section),
    )
    connection.commit()
    connection.close()


def unassign_teacher_from_subject(subject_id, teacher_id):
    """Remove one subject/teacher link (used when the admin edits an account)."""
    connection = get_connection()
    connection.execute(
        "DELETE FROM subject_teachers WHERE subject_id = ? AND teacher_id = ?",
        (subject_id, teacher_id),
    )
    connection.commit()
    connection.close()


def list_subject_teachers(subject_id=None):
    query = """
        SELECT st.*, s.name AS subject_name, u.full_name AS teacher_name, u.username AS teacher_username
        FROM subject_teachers st
        JOIN subjects s ON s.id = st.subject_id
        JOIN users u ON u.id = st.teacher_id
    """
    params = ()
    if subject_id:
        query += " WHERE st.subject_id = ?"
        params = (subject_id,)
    query += " ORDER BY s.name, u.full_name"

    connection = get_connection()
    rows = connection.execute(query, params).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def teachers_for_subject(subject_id=None):
    """Teachers linked to ``subject_id``; every teacher when none is linked."""
    if subject_id:
        connection = get_connection()
        rows = connection.execute(
            """
            SELECT DISTINCT u.* FROM subject_teachers st
            JOIN users u ON u.id = st.teacher_id
            WHERE st.subject_id = ? ORDER BY u.full_name
            """,
            (subject_id,),
        ).fetchall()
        connection.close()
        linked = [dict(row) for row in rows]
        if linked:
            return linked
    return list_users("teacher")


# ------------------------------------------------- teacher management (admin)
#
# A Teacher account is still a row in ``users`` (role = 'teacher'), so the whole
# authentication path keeps working unchanged. The ``teachers`` table stores the
# extra profile fields the administrator types (employee id, department, phone)
# and ``teacher_classes`` records the classes the teacher may open. Which
# subjects a teacher teaches already lives in the existing ``subject_teachers``
# table, so nothing here duplicates it.

def set_must_change_password(user_id, flag):
    """Require (1) or clear (0) the first-login password change for an account."""
    connection = get_connection()
    connection.execute(
        "UPDATE users SET must_change_password = ? WHERE id = ?",
        (1 if flag else 0, user_id),
    )
    connection.commit()
    connection.close()


def upsert_teacher_profile(user_id, employee_id=None, department=None, phone=None):
    """Create or update the profile row that belongs to a teacher account."""
    connection = get_connection()
    connection.execute(
        """
        INSERT INTO teachers (user_id, employee_id, department, phone)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            employee_id = excluded.employee_id,
            department = excluded.department,
            phone = excluded.phone
        """,
        (user_id, employee_id, department, phone),
    )
    connection.commit()
    connection.close()


def get_teacher_profile(user_id):
    connection = get_connection()
    row = connection.execute(
        "SELECT * FROM teachers WHERE user_id = ?", (user_id,)
    ).fetchone()
    connection.close()
    return dict(row) if row else None


def update_teacher_details(user_id, full_name=None, email=None, employee_id=None,
                           department=None, phone=None):
    """Update the users row and the teacher profile in one call."""
    connection = get_connection()
    if full_name is not None:
        connection.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name, user_id))
    if email is not None:
        connection.execute("UPDATE users SET email = ? WHERE id = ?", (email or None, user_id))
    connection.commit()
    connection.close()
    upsert_teacher_profile(user_id, employee_id or None, department or None, phone or None)


def set_teacher_classes(teacher_id, class_names):
    """Replace the set of classes assigned to a teacher."""
    connection = get_connection()
    connection.execute("DELETE FROM teacher_classes WHERE teacher_id = ?", (teacher_id,))
    for name in class_names:
        name = (name or "").strip()
        if name:
            connection.execute(
                "INSERT OR IGNORE INTO teacher_classes (teacher_id, class_name) VALUES (?, ?)",
                (teacher_id, name),
            )
    connection.commit()
    connection.close()


def list_teacher_classes(teacher_id):
    connection = get_connection()
    rows = connection.execute(
        "SELECT class_name FROM teacher_classes WHERE teacher_id = ? ORDER BY class_name",
        (teacher_id,),
    ).fetchall()
    connection.close()
    return [row["class_name"] for row in rows]


def subjects_assigned_to(teacher_id):
    """Subjects explicitly linked to a teacher (may be empty)."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT s.* FROM subject_teachers st
        JOIN subjects s ON s.id = st.subject_id
        WHERE st.teacher_id = ?
        ORDER BY s.name
        """,
        (teacher_id,),
    ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def subjects_for_teacher(teacher_id):
    """Subjects a teacher may work on in the portal.

    When the administrator has not linked any subject yet the whole catalogue is
    returned, so a brand-new account is never faced with an empty portal.
    """
    assigned = subjects_assigned_to(teacher_id)
    return assigned if assigned else list_subjects()


def students_for_teacher(teacher_id):
    """Students in the classes assigned to a teacher.

    Falls back to every student when no class has been assigned yet, so the
    portal still works before the administrator has scoped the account.
    """
    classes = {name.strip().lower() for name in list_teacher_classes(teacher_id)}
    students = list_users("student")
    if not classes:
        return students
    scoped = [
        student
        for student in students
        if (student.get("class_name") or "").strip().lower() in classes
    ]
    return scoped if scoped else students


def list_teachers():
    """Every teacher account with its profile, assigned subjects and classes."""
    connection = get_connection()
    rows = connection.execute(
        """
        SELECT u.*, t.employee_id, t.department, t.phone
        FROM users u
        LEFT JOIN teachers t ON t.user_id = u.id
        WHERE u.role = 'teacher'
        ORDER BY u.full_name
        """
    ).fetchall()
    connection.close()
    teachers = [dict(row) for row in rows]
    for teacher in teachers:
        teacher["subjects"] = subjects_assigned_to(teacher["id"])
        teacher["classes"] = list_teacher_classes(teacher["id"])
    return teachers


# --------------------------------------------------------- authorized staff

def _ensure_authorized_accounts():
    """Create or refresh the Teacher and Admin accounts on every start.

    Older default logins (``admin`` / ``ria``) are removed if present. The two
    authorized accounts are then written with a freshly salted PBKDF2-SHA256
    hash, so the configured password always works and is never stored in clear
    text. Running on every startup also repairs a database that still holds the
    old defaults.
    """
    import auth  # imported locally so this module never imports auth at load time

    for username in RETIRED_USERNAMES:
        existing = get_user_by_username(username)
        if existing:
            delete_user(existing["id"])

    for username, password, role, full_name in AUTHORIZED_ACCOUNTS:
        password_hash, salt = auth.hash_password(password)
        existing = get_user_by_username(username)
        if existing:
            update_password(existing["id"], password_hash, salt)
            set_user_active(existing["id"], 1)
        else:
            create_user(
                username, password_hash, salt, role, full_name, None, None, is_demo=0
            )


# ------------------------------------------------------------ demo seed helpers

def _seed_reference_data():
    """Write the demonstration records the first time the application starts.

    Every block runs only while the table it fills is still empty, so real data
    is never overwritten. All rows created here are marked as demo data
    (``is_demo = 1``) or live in the ``CSE-A`` demonstration section.
    """
    import auth  # imported locally so this module never imports auth at load time

    # 1. the demonstration accounts ------------------------------------------
    for username, password, role, full_name, section in DEMO_ACCOUNTS:
        if get_user_by_username(username):
            continue
        password_hash, salt = auth.hash_password(password)
        create_user(username, password_hash, salt, role, full_name, None, section, is_demo=1)

    # 2. four subjects with their weekly schedule ----------------------------
    if not list_subjects():
        for name, code, schedule, room, url in DEMO_SUBJECTS:
            create_subject(name, code, schedule, room, url)

    # 3. one quiz holding the five sample questions --------------------------
    if not list_quizzes():
        subject_id = list_subjects()[0]["id"]
        topic_id = create_topic(subject_id, "Fundamentals")
        quiz_id = create_quiz("Sample Quiz - Fundamentals (DEMO)", subject_id, topic_id)
        for text, options, correct_index, explanation in DEMO_QUESTIONS:
            add_question(quiz_id, text, options, correct_index, explanation)

    students = list_users("student")
    subjects = list_subjects()

    # 4. demo quiz results ---------------------------------------------------
    if students and subjects and not list_quiz_results():
        for index, student in enumerate(students):
            for offset in (0, 1):
                save_quiz_result(
                    student["id"],
                    subjects[(index + offset) % len(subjects)]["id"],
                    score=4 - offset,
                    missed_topics=DEMO_MISSED_TOPICS[(index + offset) % len(DEMO_MISSED_TOPICS)],
                    is_demo=1,
                )

    # 5. demo three-colour classroom feedback --------------------------------
    if students and subjects and not list_classroom_feedback():
        for index, student in enumerate(students):
            save_classroom_feedback(
                student["id"],
                subjects[index % len(subjects)]["id"],
                COLOR_CODES[index % len(COLOR_CODES)],
                note="Demo feedback row - not a real student response.",
                source="web",
                is_demo=1,
            )
