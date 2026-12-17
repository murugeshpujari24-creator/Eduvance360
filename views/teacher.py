"""Teacher portal.

The portal has five pages, selected from the sidebar navigation:

    Dashboard            - bento layout: KPIs, feedback split, subject
                           performance, AI risk alerts, schedule and reminders
    AI Quiz Studio       - generate unlimited questions with the local Ollama
                           model, edit them, then publish to students
    Create Quiz          - build a quiz and add multiple-choice questions
    Classroom Feedback   - searchable table of every GREEN / YELLOW / RED entry
    Reports & Analytics  - student performance with CSV and PDF downloads, plus
                           the AI mistake diagnoses written for recorded errors

Data sources are exactly the ones the rest of the application already uses
(SQLite through :mod:`database` and the rule-based engine in :mod:`ai_engine`),
so nothing shown here is invented. Every record is tagged ``[DEMO]`` or
``[LIVE]`` so demonstration data can never be mistaken for real records.
"""

from datetime import datetime, timedelta

import streamlit as st

import ai_engine as ai
import database as db
import demo_data
import exports
import ollama_service
import styles
import ui
from i18n import t

NAV_ITEMS = (
    "Dashboard",
    "AI Quiz Studio (Ollama)",
    "Create Quiz",
    "Classroom Feedback",
    "Reports & Analytics",
)

#: Difficulty bands offered by the AI Quiz Studio.
DIFFICULTIES = ("Foundation", "Exam Standard", "Advanced")

RISK_KIND = {"High Risk": "high", "Medium Risk": "med", "Low Risk": "low", "Unassessed": "demo"}
SIGNAL_KIND = {"GREEN": "low", "YELLOW": "med", "RED": "high"}

_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
_SLOT_TIMES = ("09:00", "10:00", "11:00", "12:00", "14:00", "15:00")


# --------------------------------------------------------------------- helpers

def _percent(value):
    return "%d%%" % round(value * 100)


def _pct_or_dash(value):
    return "-" if value is None else "%d%%" % round(value * 100)


def _score_text(value):
    """Format a stored diagnosis score, tolerating legacy '71%' strings."""
    if value is None:
        return "0%"
    try:
        number = float(str(value).strip().rstrip("%"))
    except ValueError:
        return str(value)
    return "%g%%" % number


def _greeting():
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _subjects_for(user):
    """Subjects the signed-in teacher is allowed to work on.

    The administrator assigns these on the Teacher Management page. When no
    subject has been linked yet :func:`database.subjects_for_teacher` returns the
    whole catalogue so a fresh account is never blank.
    """
    return db.subjects_for_teacher(user["id"])


def _students_for(user):
    """Students in the classes the signed-in teacher is assigned to."""
    return db.students_for_teacher(user["id"])


def _scoped_student_ids(user):
    return {student["id"] for student in _students_for(user)}


def _scoped_subject_names(user):
    return {subject["name"] for subject in _subjects_for(user)}


def _demo_student_ids(user):
    """Map every in-scope student id to True when the account is demonstration data."""
    flags = {}
    for student in _students_for(user):
        flags[student["id"]] = bool(student.get("is_demo")) or student.get("class_name") == demo_data.DEMO_CLASS
    return flags


def _demo_tag(is_demo):
    return "[DEMO]" if is_demo else "[LIVE]"


def _risk_alerts(user):
    """Student risk list from ai_engine (attempts carry score + total, so the
    percentages are read at the right scale).

    ``build_risk_alerts`` hands back a pandas DataFrame when pandas is
    importable, so the value is normalised to a list of dictionaries whose keys
    are then read by name (``risk_level``, ``name``, ...).

    The Student Portal stores its own scores in ``quiz_results`` rather than
    ``attempts``. Those rows are fed in too, as an explicit ``percent``, so a
    student who scores below the pass line on a portal quiz is flagged here
    immediately even before any teacher-set quiz exists.

    Only the students in the classes assigned to this teacher are analysed.
    """
    students = _students_for(user)
    allowed = {student["id"] for student in students}

    results = [row for row in db.list_attempts() if row["student_id"] in allowed]
    for row in db.list_quiz_results():
        if row["student_id"] not in allowed:
            continue
        value = float(row["score"] or 0)
        percent = value / 5.0 * 100.0 if row.get("is_demo") else value
        results.append(
            {
                "student_id": row["student_id"],
                "subject_id": row["subject_id"],
                "subject": row["subject_name"],
                "percent": percent,
                "created_at": row["created_at"],
            }
        )
    feedback = [
        row for row in db.list_classroom_feedback() if row["student_id"] in allowed
    ]
    alerts = ai.build_risk_alerts(students, results, feedback)
    return list(ai.as_records(alerts))


def _schedule(user):
    """Weekly timetable built from the subjects assigned to this teacher. When a
    subject has no recorded schedule the time and room are deterministic
    placeholders and the entry is flagged so the interface can say so."""
    entries = []
    for index, subject in enumerate(_subjects_for(user)):
        raw = (subject.get("schedule_time") or "").strip()
        room = (subject.get("room") or "").strip()
        illustrative = False
        if raw:
            parts = raw.split()
            day = parts[0][:3]
            clock = parts[-1]
        else:
            day = _WEEKDAYS[index % len(_WEEKDAYS)]
            clock = _SLOT_TIMES[index % len(_SLOT_TIMES)]
            illustrative = True
        if not room:
            room = "Room %d" % (101 + index)
            illustrative = True
        entries.append({"subject": subject["name"], "day": day, "time": clock, "room": room, "illustrative": illustrative})
    return entries


def _todays_classes(entries):
    today = datetime.now().strftime("%a")
    return [entry for entry in entries if entry["day"] == today]


def _class_report(user):
    """Class-wide analysis restricted to the subjects this teacher teaches."""
    report = ai.analyse_class()
    names = _scoped_subject_names(user)
    topics = [item for item in report["topics"] if item["subject"] in names]
    total_attempts = sum(item["attempts"] for item in topics)
    total_correct = sum(item["correct"] for item in topics)
    return {
        "topics": topics,
        "weak_topics": [item for item in topics if item["level"] == "Weak"],
        "strong_topics": [item for item in topics if item["level"] == "Strong"],
        "class_average": round(total_correct / total_attempts, 3) if total_attempts else 0.0,
        "total_answers": total_attempts,
    }


def _scoped_feedback_counts(user):
    """GREEN / YELLOW / RED counts for the teacher's own students."""
    allowed = _scoped_student_ids(user)
    counts = {code: 0 for code in db.COLOR_CODES}
    for row in db.list_classroom_feedback():
        if row["student_id"] in allowed:
            counts[row["color_code"]] = counts.get(row["color_code"], 0) + 1
    return counts


def _smart_reminders(stats, report, alerts):
    """Short, actionable reminders derived from the recorded data."""
    reminders = []
    high = [alert for alert in alerts if alert["risk_level"] == "High Risk"]
    if high:
        reminders.append("%d student(s) are at High Risk and need a revision session." % len(high))
    weak = report["weak_topics"]
    if weak:
        reminders.append(
            "%d topic(s) sit below the 50%% pass line: %s."
            % (len(weak), ", ".join(item["topic"] for item in weak[:3]))
        )
    if report["class_average"] and report["class_average"] < 0.75:
        reminders.append("Class average is %s - below the 75%% target." % _percent(report["class_average"]))
    open_doubts = stats.get("open_doubts", 0)
    if open_doubts:
        reminders.append("%d student question(s) are waiting for an answer." % open_doubts)
    unpublished = [quiz for quiz in db.list_quizzes() if not quiz["is_published"]]
    if unpublished:
        reminders.append("%d quiz(zes) are still unpublished." % len(unpublished))
    return reminders


# ------------------------------------------------------------------------ render

def render_sidebar_nav():
    """Sidebar navigation for the Teacher Portal (called from the app sidebar)."""
    st.markdown("### Menu")
    st.radio("Navigation", NAV_ITEMS, key="teacher_nav", label_visibility="collapsed")


def render(user):
    """Draw the Teacher Portal for ``user``."""
    page = st.session_state.get("teacher_nav", NAV_ITEMS[0])
    if page == "AI Quiz Studio (Ollama)":
        _ai_quiz_studio(user)
    elif page == "Create Quiz":
        _create_quiz(user)
    elif page == "Classroom Feedback":
        _classroom_feedback(user)
    elif page == "Reports & Analytics":
        _reports(user)
    else:
        _dashboard(user)


# --------------------------------------------------------------------- dashboard

def _dashboard(user):
    stats = db.platform_stats()
    report = _class_report(user)
    colors = _scoped_feedback_counts(user)
    alerts = _risk_alerts(user)

    entries = _schedule(user)
    today_entries = _todays_classes(entries)

    styles.hero_banner(
        "%s, %s" % (_greeting(), user["full_name"]),
        "Here is your classroom overview for %s." % datetime.now().strftime("%A, %d %B %Y"),
    )
    if demo_data.demo_data_present():
        st.markdown(styles.demo_badge(), unsafe_allow_html=True)
        ui.demo_notice()

    ui.metric_row(
        [
            {"label": "Today's Classes", "value": len(today_entries), "note": "scheduled today"},
            {
                "label": "Student Count",
                "value": len(_students_for(user)),
                "note": "%d subjects assigned" % len(_subjects_for(user)),
            },
            {"label": "Class Average", "value": _percent(report["class_average"]), "note": "%d answers" % report["total_answers"]},
            {"label": "Critical RED Alerts", "value": colors.get(db.RED_CODE, 0), "note": "RED classroom signals"},
        ]
    )

    left, center, right = st.columns([1.5, 1.5, 1.0], gap="large")

    with left:
        _card_feedback_donut(colors)
        _card_risk_alerts(alerts, user)

    with center:
        _card_subject_performance(report)
        _card_recent_signals(user)

    with right:
        _card_schedule(entries, today_entries)
        _card_reminders(stats, report, alerts)


def _card_feedback_donut(colors):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Classroom Feedback", "GREEN / YELLOW / RED signals")
        ui.donut_chart(
            [t("green"), t("yellow"), t("red")],
            [colors.get(db.GREEN_CODE, 0), colors.get(db.YELLOW_CODE, 0), colors.get(db.RED_CODE, 0)],
            colours=[ui.GREEN, ui.YELLOW, ui.RED],
            height=300,
        )


def _card_subject_performance(report):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Subject Performance", "Average accuracy per subject")
        grouped = {}
        for item in report["topics"]:
            grouped.setdefault(item["subject"], []).append(item["accuracy"])
        if not grouped:
            ui.empty_state("No quiz attempts recorded yet.")
            return
        labels = sorted(grouped)
        values = [round(sum(grouped[name]) / len(grouped[name]), 3) for name in labels]
        ui.bar_chart(
            labels,
            values,
            colours=[ui.LEVEL_COLORS[ai.level_for(value)] for value in values],
            percent=True,
            height=300,
        )


def _remedial_subject(user, alert):
    """The subject a remedial task should be raised against.

    ``subjects_at_risk`` holds the subject names behind the RED / YELLOW
    signals; when a student has no signal yet the first subject this teacher
    teaches is used so the teacher can still act.
    """
    subjects = _subjects_for(user)
    by_name = {subject["name"]: subject for subject in subjects}
    for name in alert.get("subjects_at_risk") or []:
        if name in by_name:
            return by_name[name]
    return subjects[0] if subjects else None


def _assign_remedial(user, alert):
    """Teacher -> Student trigger: create a remedial task and notify the student."""
    subject = _remedial_subject(user, alert)
    if subject is None:
        st.warning("Add a subject before assigning remedial work.")
        return
    title = "Remedial quiz & 20-min drill: %s" % subject["name"]
    due_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    db.create_remedial_assignment(
        user["id"], alert["student_id"], subject["id"], title, due_date=due_date
    )
    db.add_notification(
        alert["student_id"],
        "New remedial task assigned",
        "%s set '%s' for you (due %s)." % (user["full_name"], title, due_date),
        link_tab="My Dashboard",
    )
    db.log_activity(
        user["id"], "remedial_assigned", "%s -> %s" % (alert["name"], subject["name"])
    )
    st.success("Remedial plan sent to %s." % alert["name"])
    st.rerun()


def _card_risk_alerts(alerts, user):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("AI Student Risk Alerts", "%d student(s) analysed by the rule engine" % len(alerts))
        if not alerts:
            ui.empty_state("No students to analyse yet.")
            return
        for alert in alerts[:6]:
            kind = RISK_KIND.get(alert["risk_level"], "demo")
            st.markdown(
                "**%s** &nbsp; %s"
                % (alert["name"], styles.status_pill(alert["risk_level"], kind)),
                unsafe_allow_html=True,
            )
            st.caption("%s | %s" % (alert.get("class_name") or "-", alert.get("reason") or "-"))
            if alert["risk_level"] in ("High Risk", "Medium Risk"):
                # One click turns the alert into actionable work for the student.
                if st.button(
                    "Assign Remedial Quiz & Plan",
                    key="assign_remedial_%s" % alert["student_id"],
                    type="primary",
                    width="stretch",
                ):
                    _assign_remedial(user, alert)


def _card_recent_signals(user):
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Recent Classroom Signals", "Latest three-colour responses")
        allowed = _scoped_student_ids(user)
        rows = [
            row
            for row in db.list_classroom_feedback()
            if row["student_id"] in allowed
        ][:6]
        if not rows:
            ui.empty_state("No classroom feedback recorded yet.")
            return
        for row in rows:
            kind = SIGNAL_KIND.get(row["color_code"], "demo")
            st.markdown(
                "**%s** &nbsp; %s &nbsp; <span style='color:#64748B'>%s</span>"
                % (row["student_name"], styles.status_pill(row["color_code"], kind), row["subject_name"]),
                unsafe_allow_html=True,
            )
            st.caption(row["created_at"][:16])


def _card_schedule(entries, today_entries):
    shown = today_entries or entries
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Today's Schedule", "%d class(es) today" % len(today_entries))
        if not shown:
            ui.empty_state("No classes have been scheduled yet.")
            return
        if not today_entries:
            st.caption("No class matches today's weekday - showing the weekly timetable.")
        for entry in shown[:6]:
            st.markdown("**%s** &nbsp; %s" % (entry["time"], entry["subject"]))
            st.caption("%s | %s" % (entry["day"], entry["room"]))
        if any(entry["illustrative"] for entry in shown):
            st.caption("Times and room numbers are illustrative placeholders - no timetable is configured for these subjects.")


def _card_reminders(stats, report, alerts):
    reminders = _smart_reminders(stats, report, alerts)
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Smart Reminders")
        if not reminders:
            ui.empty_state("Nothing needs your attention right now.")
            return
        for reminder in reminders:
            st.markdown("- %s" % reminder)


# ----------------------------------------------------------- AI quiz studio

def _notify_students_of_quiz(quiz):
    """Push a freshly published quiz to every student's notifications bell."""
    for student in db.list_users("student"):
        db.add_notification(
            student["id"],
            "New AI quiz published",
            "%s (%s / %s) is ready in Take Quiz."
            % (quiz["title"], quiz["subject_name"], quiz["topic_name"]),
            link_tab="Take Quiz",
        )


def _ai_quiz_studio(user):
    """Generate questions with Ollama, edit them, publish in one click.

    The teacher picks a subject, topic, difficulty and question count; the
    questions are produced through :mod:`ollama_service` (which falls back to
    the offline generator when the server is down), previewed and edited in
    place, and then published.
    """
    st.markdown("### AI Quiz Studio (Ollama)")
    st.caption(
        "Generate unlimited questions with the local Ollama model, correct anything "
        "the model gets wrong, then publish the quiz to your students in one click. "
        "When Ollama is not running the offline generator takes over automatically."
    )

    subjects = db.list_subjects()
    if not subjects:
        ui.empty_state("Add a subject before generating a quiz.")
        return

    subject_by_id = {subject["id"]: subject for subject in subjects}

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Generate questions", "Subject, topic, difficulty and how many questions.")
        with st.form("ai_quiz_generate"):
            subject_id = st.selectbox(
                t("select_subject"),
                list(subject_by_id),
                format_func=lambda key: subject_by_id[key]["name"],
                key="aiq_subject",
            )
            topic_by_id = {topic["id"]: topic["name"] for topic in db.list_topics(subject_id)}
            if topic_by_id:
                topic_id = st.selectbox(
                    t("select_topic"),
                    list(topic_by_id),
                    format_func=lambda key: topic_by_id[key],
                    key="aiq_topic",
                )
            else:
                topic_id = None
                st.info("This subject has no topics yet. Add one on the Admin dashboard first.")
            difficulty = st.selectbox("Difficulty", DIFFICULTIES, key="aiq_difficulty")
            count = st.slider("Question count", 3, 15, 5, key="aiq_count")
            generate = st.form_submit_button("Generate with Ollama", type="primary", width="stretch")

        if generate and topic_id is None:
            st.warning("A quiz needs a topic. Add a topic to this subject first.")

    if generate and topic_id is not None:
        result = ollama_service.generate_ai_quiz(
            subject_by_id[subject_id]["name"],
            topic_by_id[topic_id],
            difficulty,
            num_questions=count,
            model=st.session_state.get("ollama_model", ollama_service.DEFAULT_MODEL),
        )
        if not result["questions"]:
            st.error(result["notice"] or "No questions could be generated for this topic.")
        else:
            # Hold the fresh quiz as a draft until the teacher publishes it.
            db.set_quiz_published(result["quiz_id"], 0)
            db.log_activity(
                user["id"],
                "ai_quiz_generated",
                "%s / %s (%s) - %d question(s) via %s"
                % (
                    subject_by_id[subject_id]["name"],
                    topic_by_id[topic_id],
                    difficulty,
                    len(result["questions"]),
                    result["source"],
                ),
            )
            st.session_state["ai_quiz_draft"] = {
                "quiz_id": result["quiz_id"],
                "subject": subject_by_id[subject_id]["name"],
                "topic": topic_by_id[topic_id],
                "source": result["source"],
                "model": result["model"],
            }
            st.success(
                "%d question(s) generated with %s and saved as a draft."
                % (len(result["questions"]), result["source"])
            )

    draft = st.session_state.get("ai_quiz_draft")
    if draft:
        _ai_quiz_preview(user, draft)


def _ai_quiz_preview(user, draft):
    """Preview, edit and publish the draft the studio generated."""
    quiz_id = draft["quiz_id"]
    questions = db.list_questions(quiz_id)
    quiz = db.get_quiz(quiz_id)
    if not questions or quiz is None:
        st.session_state.pop("ai_quiz_draft", None)
        ui.empty_state("This draft no longer has any questions.")
        return

    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Preview & edit",
            "%d question(s) - %s / %s, generated with %s."
            % (len(questions), draft["subject"], draft["topic"], draft["source"]),
        )
        st.caption("Everything below is editable. Fix the wording, the options or the correct answer before publishing.")

        with st.form("ai_quiz_edit_%d" % quiz_id):
            edited = []
            for index, question in enumerate(questions, start=1):
                st.markdown("**Q%d**" % index)
                text = st.text_area("Question", question["text"], key="aiq_edit_text_%d" % question["id"])
                col_a, col_b = st.columns(2)
                with col_a:
                    option_a = st.text_input("Option A", question["options"][0], key="aiq_edit_a_%d" % question["id"])
                    option_c = st.text_input("Option C", question["options"][2], key="aiq_edit_c_%d" % question["id"])
                with col_b:
                    option_b = st.text_input("Option B", question["options"][1], key="aiq_edit_b_%d" % question["id"])
                    option_d = st.text_input("Option D", question["options"][3], key="aiq_edit_d_%d" % question["id"])
                correct = st.selectbox(
                    t("correct_answer"),
                    [0, 1, 2, 3],
                    index=question["correct_index"],
                    format_func=lambda value: ["A", "B", "C", "D"][value],
                    key="aiq_edit_correct_%d" % question["id"],
                )
                explanation = st.text_area(
                    "Concept explanation",
                    question.get("explanation") or "",
                    key="aiq_edit_exp_%d" % question["id"],
                )
                edited.append((question["id"], text, [option_a, option_b, option_c, option_d], correct, explanation))
                st.markdown("---")
            saved = st.form_submit_button("Save all edits", type="primary", width="stretch")

        if saved:
            changed = 0
            for question_id, text, options, correct, explanation in edited:
                if not text.strip() or not all(option.strip() for option in options):
                    continue
                db.update_question(
                    question_id,
                    text.strip(),
                    [option.strip() for option in options],
                    correct,
                    explanation.strip() or None,
                )
                changed += 1
            db.log_activity(user["id"], "ai_quiz_edited", "%d question(s) updated" % changed)
            st.success("%d question(s) saved." % changed)
            st.rerun()

    st.markdown("#### Publish")
    student_count = len(db.list_users("student"))
    publish_col, discard_col = st.columns(2)
    with publish_col:
        if st.button("Publish to students", type="primary", key="aiq_publish", width="stretch"):
            db.set_quiz_published(quiz_id, 1)
            _notify_students_of_quiz(quiz)
            db.log_activity(user["id"], "ai_quiz_published", quiz["title"])
            st.session_state.pop("ai_quiz_draft", None)
            st.success("'%s' is now published to %d student(s)." % (quiz["title"], student_count))
            st.rerun()
    with discard_col:
        if st.button("Discard draft", key="aiq_discard", width="stretch"):
            db.delete_quiz(quiz_id)
            st.session_state.pop("ai_quiz_draft", None)
            st.warning("Draft discarded.")
            st.rerun()


# ------------------------------------------------------------------- create quiz

def _create_quiz(user):
    st.markdown("### Create Quiz")
    subjects = db.list_subjects()
    if not subjects:
        ui.empty_state("Add a subject before building a quiz.")
        return

    _create_quiz_card(user, subjects)

    quizzes = db.list_quizzes()
    quiz_by_id = {quiz["id"]: quiz for quiz in quizzes}

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Add a question", "Multiple-choice question with one correct answer and a concept explanation.")
        if not quizzes:
            ui.empty_state("Create a quiz above, then add questions to it.")
            return
        quiz_id = st.selectbox(
            "Quiz",
            list(quiz_by_id),
            format_func=lambda key: "%s (%s - %s)" % (
                quiz_by_id[key]["title"],
                quiz_by_id[key]["subject_name"],
                quiz_by_id[key]["topic_name"],
            ),
            key="teacher_quiz_pick",
        )
        with st.form("teacher_add_question"):
            text = st.text_area("Question")
            col_a, col_b = st.columns(2)
            with col_a:
                option_a = st.text_input("Option A")
                option_c = st.text_input("Option C")
            with col_b:
                option_b = st.text_input("Option B")
                option_d = st.text_input("Option D")
            correct = st.selectbox(
                t("correct_answer"), [0, 1, 2, 3], format_func=lambda index: ["A", "B", "C", "D"][index]
            )
            explanation = st.text_area("Concept explanation", "Explain why the correct answer is right - students see this after the quiz.")
            submitted = st.form_submit_button(t("add_question"), type="primary", width="stretch")
        if submitted:
            options = [option_a, option_b, option_c, option_d]
            if text.strip() and all(option.strip() for option in options):
                db.add_question(quiz_id, text.strip(), [option.strip() for option in options], correct, explanation.strip() or None)
                db.log_activity(user["id"], "question_added", text.strip()[:60])
                st.success("Question added to '%s'." % quiz_by_id[quiz_id]["title"])
            else:
                st.warning("Please fill the question text and all four options.")

        questions = db.list_questions(quiz_id)
        ui.table(
            ["#", t("question"), t("correct_answer"), "Concept explanation"],
            [
                [index, question["text"], question["options"][question["correct_index"]], question.get("explanation") or "-"]
                for index, question in enumerate(questions, start=1)
            ],
        )


def _create_quiz_card(user, subjects):
    subject_by_id = {subject["id"]: subject["name"] for subject in subjects}
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("New quiz", "A quiz belongs to one subject and one topic.")
        with st.form("teacher_create_quiz"):
            title = st.text_input(t("title"))
            subject_id = st.selectbox(t("select_subject"), list(subject_by_id), format_func=lambda key: subject_by_id[key])
            topic_list = db.list_topics(subject_id)
            topic_by_id = {topic["id"]: topic["name"] for topic in topic_list}
            if topic_by_id:
                topic_id = st.selectbox(t("select_topic"), list(topic_by_id), format_func=lambda key: topic_by_id[key])
            else:
                topic_id = None
                st.info("This subject has no topics yet.")
            duration = st.number_input(t("duration_min"), min_value=1, max_value=120, value=10)
            submitted = st.form_submit_button(t("create_quiz"), type="primary", width="stretch")
        if submitted:
            if not title.strip():
                st.warning("Please enter a quiz title.")
            elif not topic_id:
                st.warning("A quiz needs a topic.")
            else:
                quiz_id = db.create_quiz(title.strip(), subject_id, topic_id, user["id"], int(duration), 1)
                db.log_activity(user["id"], "quiz_created", title.strip())
                st.success("Quiz '%s' created (id %d). Add questions below." % (title.strip(), quiz_id))


# -------------------------------------------------------------- classroom feedback

def _all_feedback(user):
    """Every three-colour entry from both feedback tables, newest first."""
    demo_ids = _demo_student_ids(user)
    rows = []
    for row in db.list_classroom_feedback():
        rows.append(
            {
                "student": row["student_name"],
                "subject": row["subject_name"],
                "topic": None,
                "note": row["note"],
                "color": row["color_code"],
                "date": row["created_at"],
                "is_demo": bool(row["is_demo"]) or demo_ids.get(row["student_id"], False),
            }
        )
    for row in db.list_class_feedback():
        rows.append(
            {
                "student": row["student_name"],
                "subject": row["subject_name"],
                "topic": row["topic_name"],
                "note": row["lesson"],
                "color": (row["status"] or "").upper(),
                "date": row["created_at"],
                "is_demo": demo_ids.get(row["student_id"], False),
            }
        )
    rows.sort(key=lambda item: item["date"], reverse=True)
    return rows


def _classroom_feedback(user):
    st.markdown("### Classroom Feedback")
    rows = _all_feedback(user)
    if not rows:
        ui.empty_state("No classroom feedback has been recorded yet.")
        return

    search_col, subject_col, signal_col = st.columns([2, 1, 1])
    with search_col:
        search = st.text_input(t("search"), placeholder="Student, subject, topic or note")
    with subject_col:
        subjects = sorted({row["subject"] for row in rows})
        subject_filter = st.selectbox(t("select_subject"), [t("all")] + subjects, key="fb_subject_filter")
    with signal_col:
        signal_filter = st.selectbox(t("filter"), [t("all"), "GREEN", "YELLOW", "RED"], key="fb_signal_filter")

    filtered = rows
    if search:
        needle = search.lower()
        filtered = [
            row
            for row in filtered
            if needle in row["student"].lower()
            or needle in row["subject"].lower()
            or needle in (row["topic"] or "").lower()
            or needle in (row["note"] or "").lower()
        ]
    if subject_filter != t("all"):
        filtered = [row for row in filtered if row["subject"] == subject_filter]
    if signal_filter != t("all"):
        filtered = [row for row in filtered if row["color"] == signal_filter]

    counts = {"GREEN": 0, "YELLOW": 0, "RED": 0}
    for row in filtered:
        counts[row["color"]] = counts.get(row["color"], 0) + 1

    ui.metric_row(
        [
            {"label": "GREEN", "value": counts["GREEN"], "note": t("green")},
            {"label": "YELLOW", "value": counts["YELLOW"], "note": t("yellow")},
            {"label": "RED", "value": counts["RED"], "note": t("red")},
            {"label": t("total"), "value": len(filtered), "note": "matching"},
        ]
    )

    ui.table(
        [t("students"), t("subject"), "Topic / Lesson", t("feedback"), "Note", "Date", "Data"],
        [
            [
                row["student"],
                row["subject"],
                row["topic"] or "-",
                row["color"],
                (row["note"] or "-")[:48],
                row["date"][:16],
                _demo_tag(row["is_demo"]),
            ]
            for row in filtered
        ],
    )


# ------------------------------------------------------------ reports & analytics

def _student_performance(user):
    """Per-student performance, newest data first, with a DEMO / LIVE tag."""
    stats = {}
    for row in db.list_attempts():
        entry = stats.setdefault(row["student_id"], {"attempts": 0, "correct": 0, "total": 0})
        entry["attempts"] += 1
        entry["correct"] += row["score"]
        entry["total"] += row["total"]

    alerts = {alert["student_id"]: alert for alert in _risk_alerts(user)}

    rows = []
    for student in db.list_users("student"):
        entry = stats.get(student["id"], {"attempts": 0, "correct": 0, "total": 0})
        average = round(entry["correct"] / entry["total"], 3) if entry["total"] else None
        alert = alerts.get(student["id"], {})
        rows.append(
            {
                "name": student["full_name"],
                "class": student["class_name"] or "-",
                "attempts": entry["attempts"],
                "average": average,
                "risk": alert.get("risk_level", "Unassessed"),
                "reason": alert.get("reason") or "-",
                "is_demo": bool(student.get("is_demo")) or student.get("class_name") == demo_data.DEMO_CLASS,
            }
        )
    rows.sort(key=lambda item: item["average"] if item["average"] is not None else 2)
    return rows


def _card_mistake_diagnoses():
    """AI mistake diagnoses shown next to the scores they explain.

    Every row here was written when a student submitted a quiz with wrong
    answers (see :func:`ollama_service.analyze_test_mistakes`), so the teacher
    reads the model's root-cause analysis right beside the performance table.
    """
    analyses = db.list_mistake_analyses(limit=15)
    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "AI Mistake Diagnoses",
            "%d diagnosis(es) written for recorded quiz mistakes" % len(analyses),
        )
        if not analyses:
            ui.empty_state(
                "No diagnoses yet. One is written whenever a student submits a quiz "
                "with wrong answers or finishes an AI practice test."
            )
            return
        for row in analyses:
            st.markdown(
                "**%s** &nbsp; %s &nbsp; <span style='color:#64748B'>%s / %s</span>"
                % (
                    row["student_name"],
                    styles.status_pill(_score_text(row["score"]), "med"),
                    row["subject"] or "-",
                    row["topic"] or "-",
                ),
                unsafe_allow_html=True,
            )
            styles.ai_block(
                row["diagnosis"],
                "%s | %s | %s"
                % (row["source"], row["model"] or "offline rule engine", row["created_at"][:16]),
            )
            st.markdown("---")


def _reports(user):
    st.markdown("### Reports & Analytics")
    rows = _student_performance(user)
    if not rows:
        ui.empty_state("No performance data recorded yet.")
        return

    headers = ["Student", "Class", "Attempts", "Average %", "Risk", "Reason", "Data"]
    table_rows = [
        [
            row["name"],
            row["class"],
            row["attempts"],
            _pct_or_dash(row["average"]),
            row["risk"],
            row["reason"],
            _demo_tag(row["is_demo"]),
        ]
        for row in rows
    ]

    labels = [row["name"] for row in rows]
    values = [row["average"] or 0 for row in rows]
    colours = [ui.LEVEL_COLORS[ai.level_for(value)] if value else ui.GREY for value in values]
    ui.horizontal_bar(labels, values, colours=colours, percent=True, title="Student performance")

    ui.metric_row(
        [
            {"label": t("students"), "value": len(rows), "note": "%d %s" % (sum(1 for r in rows if r["is_demo"]), "demo records")},
            {"label": "Demo records", "value": sum(1 for r in rows if r["is_demo"]), "note": "[DEMO]"},
            {"label": "Live records", "value": sum(1 for r in rows if not r["is_demo"]), "note": "[LIVE]"},
            {
                "label": "High Risk",
                "value": sum(1 for r in rows if r["risk"] == "High Risk"),
                "note": "students",
            },
        ]
    )

    colors = db.count_classroom_feedback_by_color()
    csv_col, pdf_col = st.columns(2)
    with csv_col:
        st.download_button(
            t("export_csv"),
            data=exports.csv_text(headers, table_rows),
            file_name="student_performance.csv",
            mime="text/csv",
            key="teacher_report_csv",
            type="primary",
            width="stretch",
        )
    with pdf_col:
        sections = [
            {
                "heading": "Student performance",
                "lines": ["One row per student, generated from recorded quiz attempts (rule-based analysis)."],
                "headers": headers,
                "rows": table_rows,
            },
            {
                "heading": "Classroom feedback summary",
                "headers": ["Signal", "Count"],
                "rows": [
                    ["GREEN", colors.get(db.GREEN_CODE, 0)],
                    ["YELLOW", colors.get(db.YELLOW_CODE, 0)],
                    ["RED", colors.get(db.RED_CODE, 0)],
                ],
            },
        ]
        st.download_button(
            t("export_pdf"),
            data=exports.pdf_bytes(
                "AI Study Gap Finder - Teacher Report",
                sections,
                subtitle="Records tagged [DEMO] were generated for demonstration; [LIVE] records were entered by real users.",
            ),
            file_name="teacher_report.pdf",
            mime="application/pdf",
            key="teacher_report_pdf",
            width="stretch",
        )

    ui.table(headers, table_rows)
    st.caption(ai.explain_risk_rules())

    # Every diagnosis the model wrote for these students sits right below the table.
    _card_mistake_diagnoses()
