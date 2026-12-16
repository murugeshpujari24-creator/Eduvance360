"""Demonstration data.

Everything created here is clearly marked as demonstration content:

* every demo account lives in the class ``DEMO-CSE-A`` and uses an
  ``@demo.local`` e-mail address,
* demo quizzes have "(DEMO)" in the title,
* classroom feedback rows carry the lesson name "DEMO lesson".

The interface shows a DEMO banner whenever demo data is present, so a
demonstration can never be mistaken for real student records.

Seeding is idempotent: if the demo teacher already exists the function stops.
"""

import random
from datetime import datetime, timedelta

import auth
import database as db

DEMO_CLASS = "DEMO-CSE-A"
DEMO_EMAIL_DOMAIN = "demo.local"
DEMO_TEACHER = "teacher1"
DEMO_PASSWORD = "teacher123"
DEMO_STUDENT_PASSWORD = "student123"

DEMO_SUBJECTS = {
    "Python": ["Variables", "Loops", "Functions"],
    "Mathematics": ["Algebra", "Geometry"],
    "Java": ["Data Types", "Methods"],
    "Computer Science": ["Algorithms", "Data Structures"],
}

# topic -> list of (question, [4 options], correct index)
DEMO_QUESTIONS = {
    "Variables": [
        ("Which symbol assigns a value to a variable in Python?", ["=", "==", "=>", ":="], 0),
        ("What is the result type of 5 / 2 in Python 3?", ["int (2)", "float (2.5)", "string", "error"], 1),
        ("Which name is a valid Python variable?", ["2total", "total marks", "total_marks", "total-marks"], 2),
    ],
    "Loops": [
        ("Which loop repeats while a condition stays true?", ["for", "while", "repeat", "loop"], 1),
        ("How many times does range(3) iterate?", ["2", "3", "4", "0"], 1),
        ("Which statement stops a loop immediately?", ["skip", "stop", "break", "exit"], 2),
    ],
    "Functions": [
        ("Which keyword defines a function in Python?", ["func", "def", "function", "define"], 1),
        ("What does a function return when it has no return statement?", ["0", "None", "empty string", "error"], 1),
        ("What is a parameter?", ["A value passed into a function", "A loop counter", "A file name", "An error"], 0),
    ],
    "Algebra": [
        ("Solve for x: 2x + 3 = 11", ["4", "5", "6", "7"], 0),
        ("Expand (x + 2)(x + 3)", ["x^2 + 5x + 6", "x^2 + 6x + 5", "x^2 + 5x + 5", "x^2 + 6x + 6"], 0),
        ("Factorise x^2 - 9", ["(x-3)(x+3)", "(x-9)(x+1)", "(x-3)^2", "(x+3)^2"], 0),
    ],
    "Geometry": [
        ("What is the sum of the angles in a triangle?", ["90 degrees", "180 degrees", "270 degrees", "360 degrees"], 1),
        ("The area of a circle is:", ["2 * pi * r", "pi * r^2", "pi * d", "r^2"], 1),
        ("A right angle measures:", ["45 degrees", "60 degrees", "90 degrees", "180 degrees"], 2),
    ],
    "Data Types": [
        ("Which Java type stores a whole number?", ["int", "String", "boolean", "char"], 0),
        ("How many bytes does a Java int use?", ["1", "2", "4", "8"], 2),
        ("Which type stores true or false?", ["int", "char", "boolean", "double"], 2),
    ],
    "Methods": [
        ("Which keyword sends a value back from a method?", ["break", "return", "exit", "throw"], 1),
        ("Which is the correct Java entry point signature?", [
            "public void main()",
            "public static void main(String[] args)",
            "static main(String args)",
            "void main(String[] args)",
        ], 1),
        ("Method overloading means:", [
            "Same name, different parameters",
            "Same name, same parameters",
            "Different classes",
            "Private methods",
        ], 0),
    ],
    "Algorithms": [
        ("Which search works only on a sorted list?", ["Linear search", "Binary search", "Depth-first search", "Random search"], 1),
        ("The time complexity of binary search is:", ["O(n)", "O(log n)", "O(n^2)", "O(1)"], 1),
        ("Which sorting algorithm repeatedly swaps neighbours?", ["Merge sort", "Bubble sort", "Heap sort", "Radix sort"], 1),
    ],
    "Data Structures": [
        ("Which structure is Last In First Out (LIFO)?", ["Queue", "Stack", "Array", "Tree"], 1),
        ("Which structure is First In First Out (FIFO)?", ["Stack", "Queue", "Heap", "Graph"], 1),
        ("A hash table is mainly used for:", ["Ordered traversal", "Fast lookups by key", "Sorting", "Recursion"], 1),
    ],
}

# student username -> (full name, {topic: probability of answering correctly})
DEMO_STUDENTS = {
    "student1": ("Aarav Sharma", {
        "Variables": 0.95, "Loops": 0.85, "Functions": 0.8,
        "Algebra": 0.35, "Geometry": 0.5,
    }),
    "student2": ("Diya Patel", {
        "Variables": 0.6, "Loops": 0.3, "Functions": 0.35,
        "Algorithms": 0.5,
    }),
    "student3": ("Kabir Rao", {
        "Variables": 0.75, "Loops": 0.7, "Functions": 0.6,
        "Algebra": 0.65, "Geometry": 0.7,
    }),
    "student4": ("Meera Iyer", {
        "Variables": 1.0, "Loops": 0.95, "Functions": 0.95,
        "Algebra": 0.9, "Geometry": 0.9, "Data Types": 0.95, "Methods": 0.9,
    }),
    "student5": ("Rohan Kumar", {
        "Algorithms": 0.25, "Data Structures": 0.35,
        "Data Types": 0.6, "Methods": 0.5,
    }),
}

# Second attempt improvement added to the base probability.
DEMO_IMPROVEMENT = {"student2": 0.2, "student5": 0.15}


def demo_data_present():
    """True when the demo teacher account exists."""
    return auth.get_user_by_username(DEMO_TEACHER) is not None


def seed_demo_data():
    """Create the demonstration accounts, quizzes, attempts and feedback.

    Returns a summary dictionary, or None when the demo data is already present.
    """
    if demo_data_present():
        return None

    random.seed(20261216)  # deterministic demo data

    teacher_id, error = _create_user(
        DEMO_TEACHER, DEMO_PASSWORD, "teacher", "Ms. Ananya Rao"
    )
    if error:
        return None

    subject_ids = {}
    topic_ids = {}
    for subject_name, topics in DEMO_SUBJECTS.items():
        subject_id = db.create_subject(subject_name)
        subject_ids[subject_name] = subject_id
        for topic_name in topics:
            topic_ids[topic_name] = db.create_topic(subject_id, topic_name)

    quiz_ids = {}
    for subject_name, topics in DEMO_SUBJECTS.items():
        for topic_name in topics:
            quiz_id = db.create_quiz(
                "%s - %s (DEMO)" % (topic_name, subject_name),
                subject_ids[subject_name],
                topic_ids[topic_name],
                teacher_id,
                duration_min=10,
                is_published=1,
            )
            quiz_ids[topic_name] = quiz_id
            for text, options, correct in DEMO_QUESTIONS[topic_name]:
                db.add_question(quiz_id, text, options, correct)

    student_ids = {}
    for username, (full_name, _) in DEMO_STUDENTS.items():
        student_id, error = _create_user(
            username, DEMO_STUDENT_PASSWORD, "student", full_name,
            email="%s@%s" % (username, DEMO_EMAIL_DOMAIN),
            class_name=DEMO_CLASS,
        )
        if not error:
            student_ids[username] = student_id

    attempts = _seed_attempts(student_ids, quiz_ids)
    feedback_count = _seed_feedback(student_ids, subject_ids, topic_ids)
    _seed_resources(subject_ids, topic_ids)
    _seed_doubts(student_ids, subject_ids, topic_ids)
    _seed_notifications(student_ids, teacher_id)

    db.log_activity(teacher_id, "demo_seed", "Demonstration data created")

    return {
        "teacher": DEMO_TEACHER,
        "teacher_password": DEMO_PASSWORD,
        "students": sorted(student_ids),
        "student_password": DEMO_STUDENT_PASSWORD,
        "attempts": attempts,
        "feedback": feedback_count,
        "subjects": len(subject_ids),
        "topics": len(topic_ids),
        "quizzes": len(quiz_ids),
    }


def _create_user(username, password, role, full_name, email=None, class_name=None):
    if auth.get_user_by_username(username):
        return auth.get_user_by_username(username)["id"], None
    return auth.register_user(username, password, role, full_name, email, class_name)


def _seed_attempts(student_ids, quiz_ids):
    """Create two attempts per (student, quiz) on different days."""
    created = 0
    now = datetime.now()
    for username, (_, skills) in DEMO_STUDENTS.items():
        student_id = student_ids.get(username)
        if not student_id:
            continue
        for topic_name, probability in skills.items():
            quiz_id = quiz_ids.get(topic_name)
            if not quiz_id:
                continue
            questions = db.list_questions(quiz_id)
            improvement = DEMO_IMPROVEMENT.get(username, 0.0)
            for round_index, days_ago in enumerate((6, 2)):
                chance = min(1.0, probability + (improvement if round_index == 1 else 0.0))
                score = 0
                entries = []
                for question in questions:
                    correct = random.random() < chance
                    chosen = question["correct_index"] if correct else _wrong_option(question)
                    score += 1 if correct else 0
                    entries.append((question["id"], chosen, 1 if correct else 0))

                attempt_id = db.create_attempt(quiz_id, student_id, score, len(questions))
                db.save_attempt_answers(attempt_id, entries)
                _set_attempt_date(attempt_id, now - timedelta(days=days_ago, hours=round_index))
                created += 1
    return created


def _wrong_option(question):
    correct = question["correct_index"]
    return (correct + 1) % 4


def _set_attempt_date(attempt_id, moment):
    connection = db.get_connection()
    connection.execute(
        "UPDATE attempts SET submitted_at = ? WHERE id = ?",
        (moment.strftime("%Y-%m-%d %H:%M:%S"), attempt_id),
    )
    connection.commit()
    connection.close()


def _seed_feedback(student_ids, subject_ids, topic_ids):
    """A realistic mix of green, yellow and red classroom feedback."""
    plans = [
        ("student1", "Mathematics", "Algebra", "Quadratic equations", db.RED),
        ("student1", "Python", "Loops", "for and while", db.GREEN),
        ("student2", "Python", "Loops", "Nested loops", db.RED),
        ("student2", "Python", "Functions", "Return values", db.YELLOW),
        ("student3", "Java", "Methods", "Method overloading", db.YELLOW),
        ("student3", "Python", "Variables", "Data types", db.GREEN),
        ("student4", "Computer Science", "Algorithms", "Binary search", db.GREEN),
        ("student4", "Mathematics", "Geometry", "Circle formulas", db.GREEN),
        ("student5", "Computer Science", "Data Structures", "Stacks and queues", db.RED),
        ("student5", "Computer Science", "Algorithms", "Sorting", db.YELLOW),
    ]
    for username, subject_name, topic_name, lesson, status in plans:
        student_id = student_ids.get(username)
        subject_id = subject_ids.get(subject_name)
        if not student_id or not subject_id:
            continue
        db.save_class_feedback(
            student_id,
            subject_id,
            topic_ids.get(topic_name),
            "DEMO lesson - %s" % lesson,
            status,
        )
    return len(plans)


def _seed_resources(subject_ids, topic_ids):
    resources = [
        ("Python", "Loops", "Python loops - official tutorial", "https://docs.python.org/3/tutorial/controlflow.html", "Learn for and while loops with examples.", "link"),
        ("Python", "Functions", "Defining functions in Python", "https://docs.python.org/3/tutorial/controlflow.html#defining-functions", "Parameters, return values and default arguments.", "link"),
        ("Python", "Variables", "Python variables and data types", "https://docs.python.org/3/tutorial/introduction.html", "Assigning values and the basic data types.", "link"),
        ("Mathematics", "Algebra", "Quadratic equations revision notes", "https://en.wikipedia.org/wiki/Quadratic_equation", "Solving and factorising quadratics.", "notes"),
        ("Mathematics", "Geometry", "Circle geometry formulas", "https://en.wikipedia.org/wiki/Circle", "Area, circumference and chord formulas.", "notes"),
        ("Java", "Data Types", "Java primitive data types", "https://docs.oracle.com/javase/tutorial/java/nutsandbolts/datatypes.html", "Sizes and ranges of the eight primitive types.", "link"),
        ("Java", "Methods", "Java methods", "https://docs.oracle.com/javase/tutorial/java/javaOO/methods.html", "Method signatures and overloading.", "link"),
        ("Computer Science", "Algorithms", "Binary search explained", "https://en.wikipedia.org/wiki/Binary_search_algorithm", "Step by step binary search with complexity.", "video"),
        ("Computer Science", "Data Structures", "Stack and queue basics", "https://en.wikipedia.org/wiki/Stack_(abstract_data_type)", "LIFO and FIFO behaviour.", "video"),
    ]
    for subject_name, topic_name, title, url, description, rtype in resources:
        db.add_resource(
            subject_ids.get(subject_name), topic_ids.get(topic_name), title, url, description, rtype
        )


def _seed_doubts(student_ids, subject_ids, topic_ids):
    doubts = [
        ("student2", "Python", "Loops", "Why does my while loop never stop?", None, "open"),
        ("student5", "Computer Science", "Algorithms", "How do I decide between O(n) and O(log n)?", None, "open"),
        ("student1", "Mathematics", "Algebra", "How do I factorise x^2 - 9?",
         "Use the difference of two squares: x^2 - 9 = (x - 3)(x + 3).", "answered"),
    ]
    for username, subject_name, topic_name, question, answer, status in doubts:
        student_id = student_ids.get(username)
        if not student_id:
            continue
        db.create_doubt(
            student_id,
            subject_ids.get(subject_name),
            topic_ids.get(topic_name),
            question,
            answer,
            status,
        )


def _seed_notifications(student_ids, teacher_id):
    for username, student_id in student_ids.items():
        db.add_notification(
            student_id,
            "Welcome to the DEMO class",
            "Your account is demonstration data. Take a quiz to see your learning gaps.",
        )
    db.add_notification(
        teacher_id,
        "Weekly gap report is ready",
        "Open Teacher Portal > Reports to review the class-wide topic gaps.",
    )
