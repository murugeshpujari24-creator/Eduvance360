"""Student portal.

Seven pages, selected from the sidebar navigation:

    My Dashboard             - KPIs, colour-coded mastery chart, the personalised
                               gap analysis from :mod:`ai_engine` and the remedial
                               tasks a teacher assigned
    Take Quiz                - answer MCQs from SQLite and store the attempt
    Practice Infinite AI Quiz - generate unlimited practice tests on this
                               student's weak topics and get an Ollama diagnosis
                               of the mistakes straight after submitting
    3-Color Lesson Feedback  - GREEN / YELLOW / RED feedback for a lesson
    AI Study Planner         - prioritised revision schedule plus study links
    Doubt Assistant          - keyword search across questions, explanations and
                               resources, with a one-click "flag as RED"
    Interactive Concept Lab  - parameter-driven simulations from :mod:`simulations`,
                               opened on the lab matching a High Risk / RED concept

Quiz attempts are written to the ``quiz_results`` table and lesson feedback to
``classroom_feedback``, the two tables the analysis engine reads. Every page
works from that same data, so nothing shown here is invented.

Cross-role interlinking
-----------------------
A RED signal or a quiz score below :data:`database.LOW_SCORE_PERCENT` is not only
saved, it also pushes a live notification to the teacher who owns the subject
(see :func:`_raise_teacher_alert`). The teacher then sees the student in the AI
Risk Alerts panel and can send remedial work back, which appears on this
dashboard as a task card.
"""

from datetime import datetime

import streamlit as st

import ai_engine as ai
import database as db
import demo_data
import ollama_service
import simulations
import styles
import ui
from i18n import t

NAV_ITEMS = (
    "My Dashboard",
    "Take Quiz",
    "Practice Infinite AI Quiz",
    "3-Color Lesson Feedback",
    "AI Study Planner",
    "Doubt Assistant",
    "Interactive Concept Lab",
)

#: Difficulty bands offered by the AI practice generator.
DIFFICULTIES = ("Foundation", "Exam Standard", "Advanced")

RISK_KIND = {"High Risk": "high", "Medium Risk": "med", "Low Risk": "low", "Unassessed": "demo"}
RISK_COLOUR = {"High Risk": ui.RED, "Medium Risk": ui.YELLOW, "Low Risk": ui.GREEN, "Unassessed": ui.GREY}

FEEDBACK_CHOICES = (
    (db.GREEN_CODE, "GREEN: Fully Understood"),
    (db.YELLOW_CODE, "YELLOW: Partially Understood"),
    (db.RED_CODE, "RED: Not Understood"),
)


# --------------------------------------------------------------------- helpers

def _pct_or_dash(percent):
    return "-" if percent is None else "%d%%" % round(percent)


def _as_rows(value):
    """Accept either a pandas DataFrame or a plain list of rows."""
    if value is None:
        return []
    if hasattr(value, "to_dict") and hasattr(value, "columns"):
        return [dict(row) for row in value.to_dict("records")]
    return list(value)


def _greeting():
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _student_results(student_id):
    """This student's quiz results as percentage records for the gap engine.

    Rows seeded for the demonstration store bare marks (for example 4 out of 5),
    while attempts saved by this portal store the percentage directly. The
    ``is_demo`` flag tells the two apart, so the engine always receives a
    correctly scaled ``percent`` value.
    """
    records = []
    for row in db.list_quiz_results(student_id=student_id):
        value = float(row["score"] or 0)
        percent = value / 5.0 * 100.0 if row.get("is_demo") else value
        records.append(
            {
                "student_id": row["student_id"],
                "subject_id": row["subject_id"],
                "subject_name": row["subject_name"],
                "subject": row["subject_name"],
                "percent": percent,
                "created_at": row["created_at"],
            }
        )
    return records


def _gaps(user):
    """Personalised gap analysis for this student (from ai_engine)."""
    results = _student_results(user["id"])
    feedback = db.list_classroom_feedback(student_id=user["id"])
    return _as_rows(ai.detect_student_gaps(results, feedback))


def _subject_lookup():
    return {subject["name"]: subject for subject in db.list_subjects()}


def _raise_teacher_alert(user, subject_id, message):
    """Student -> Teacher trigger.

    Writes one notification for every teacher linked to ``subject_id`` pointing
    them at their AI Risk Alerts card. The student's own record (feedback signal
    or quiz score) has already been saved by the caller, so the risk engine picks
    it up as well - this call is what makes the teacher see it immediately.
    """
    db.notify_subject_teachers(
        subject_id=subject_id,
        title="Student needs support: %s" % user["full_name"],
        body=message,
        link_tab="Dashboard",
        exclude_user_id=user["id"],
    )


def _card_remedial_tasks(user):
    """Teacher -> Student result: the remedial tasks waiting on this dashboard."""
    assignments = db.list_remedial_assignments(student_id=user["id"])
    pending = [row for row in assignments if row["status"] == db.PENDING]

    with st.container(border=True):
        styles.card_marker()
        styles.card_title(
            "Remedial Tasks from your Teacher",
            "%d pending, %d completed" % (len(pending), len(assignments) - len(pending)),
        )
        if not assignments:
            ui.empty_state("No remedial tasks have been assigned to you yet.")
            return
        for row in assignments:
            kind = "high" if row["status"] == db.PENDING else "low"
            st.markdown(
                "**%s** &nbsp; %s" % (row["task_title"], styles.status_pill(row["status"], kind)),
                unsafe_allow_html=True,
            )
            st.caption(
                "%s | Due %s | Set by %s"
                % (row["subject_name"] or "-", (row["due_date"] or "-")[:10], row["teacher_name"] or "-")
            )
            if row["status"] == db.PENDING and st.button(
                "Mark as completed", key="remedial_done_%d" % row["id"], width="stretch"
            ):
                db.set_remedial_status(row["id"], db.COMPLETED)
                db.log_activity(user["id"], "remedial_completed", row["task_title"])
                st.rerun()


# ------------------------------------------------------------------------ render

def render_sidebar_nav():
    """Sidebar navigation for the Student Portal (called from the app sidebar)."""
    st.markdown("### Menu")
    st.radio("Navigation", NAV_ITEMS, key="student_nav", label_visibility="collapsed")


def render(user):
    """Draw the Student Portal for ``user``."""
    page = st.session_state.get("student_nav", NAV_ITEMS[0])
    if page == "Take Quiz":
        _take_quiz(user)
    elif page == "Practice Infinite AI Quiz":
        _infinite_practice(user)
    elif page == "3-Color Lesson Feedback":
        _lesson_feedback(user)
    elif page == "AI Study Planner":
        _planner(user)
    elif page == "Doubt Assistant":
        _doubt_assistant(user)
    elif page == "Interactive Concept Lab":
        _concept_lab(user)
    else:
        _dashboard(user)


# --------------------------------------------------------------------- dashboard

def _dashboard(user):
    gaps = _gaps(user)
    results = _student_results(user["id"])

    styles.hero_banner(
        "%s, %s" % (_greeting(), user["full_name"]),
        "Your learning snapshot for %s." % datetime.now().strftime("%A, %d %B %Y"),
    )
    if demo_data.demo_data_present():
        ui.demo_notice()

    # Teacher -> Student hand-off: whatever a teacher assigned shows up here first.
    _card_remedial_tasks(user)

    if not gaps:
        ui.empty_state("You have no quiz results yet. Open 'Take Quiz' to get started.")
        return

    average = sum(row["percent"] for row in results) / len(results) if results else None
    critical = sum(1 for row in gaps if row["risk_level"] == "High Risk")

    ui.metric_row(
        [
            {"label": "My Quiz Average", "value": _pct_or_dash(average), "note": "%d attempt(s)" % len(results)},
            {"label": "Critical Learning Gaps", "value": critical, "note": "High Risk subjects"},
            {"label": "Quizzes Attempted", "value": len(results), "note": "saved to quiz_results"},
        ]
    )

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Mastery by Subject", "Colour-coded by risk level")
        labels = [row["subject"] for row in gaps]
        values = [round((row["average_score"] or 0) / 100.0, 3) for row in gaps]
        colours = [RISK_COLOUR.get(row["risk_level"], ui.GREY) for row in gaps]
        ui.bar_chart(labels, values, colours=colours, percent=True, height=320)

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Gap Analysis", "Personalised analysis from ai_engine")
        ui.table(
            [t("subject"), "Average", "Latest signal", "Gap type", "Reason", t("recommendations")],
            [
                [
                    row["subject"],
                    _pct_or_dash(row["average_score"]),
                    row["latest_feedback"] or "-",
                    row["gap_type"],
                    row["reason"],
                    row["ai_recommendation"],
                ]
                for row in gaps
            ],
        )
        st.caption(ai.explain_risk_rules())


# --------------------------------------------------------------------- take quiz

def _take_quiz(user):
    st.markdown("### Take Quiz")
    subjects = [
        subject
        for subject in db.list_subjects()
        if db.list_quizzes(subject_id=subject["id"], published_only=True)
    ]
    if not subjects:
        ui.empty_state("No published quizzes yet. Please check back later.")
        return

    subject_by_id = {subject["id"]: subject["name"] for subject in subjects}
    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Answer a quiz", "Pick a subject, answer the questions and submit for your score.")
        subject_id = st.selectbox(
            t("select_subject"), list(subject_by_id), format_func=lambda key: subject_by_id[key], key="stu_quiz_subject"
        )
        quizzes = [quiz for quiz in db.list_quizzes(subject_id=subject_id, published_only=True) if quiz["question_count"]]
        if not quizzes:
            ui.empty_state("This subject has no published questions yet.")
            return
        quiz_by_id = {quiz["id"]: quiz for quiz in quizzes}
        quiz_id = st.selectbox(
            t("select_quiz"),
            list(quiz_by_id),
            format_func=lambda key: "%s (%s)" % (quiz_by_id[key]["title"], quiz_by_id[key]["topic_name"]),
            key="stu_quiz_quiz",
        )
        quiz = quiz_by_id[quiz_id]
        questions = db.list_questions(quiz_id)
        st.caption("%s: %s | %s: %s %s" % (t("subject"), quiz["subject_name"], t("duration_min"), quiz["duration_min"], "min"))

        with st.form("student_quiz_form_%d" % quiz_id):
            answers = {}
            for index, question in enumerate(questions, start=1):
                st.markdown("**%d. %s**" % (index, question["text"]))
                answers[question["id"]] = st.radio(
                    "%s %d" % (t("question"), index),
                    question["options"],
                    key="stu_q_%d_%d" % (quiz_id, question["id"]),
                    label_visibility="collapsed",
                )
            submitted = st.form_submit_button(t("submit_quiz"), type="primary", width="stretch")

        if submitted:
            correct = 0
            wrong = []
            for question in questions:
                chosen_index = question["options"].index(answers[question["id"]])
                if chosen_index == question["correct_index"]:
                    correct += 1
                else:
                    wrong.append(
                        {
                            "text": question["text"],
                            "options": question["options"],
                            "correct_index": question["correct_index"],
                            "chosen": answers[question["id"]],
                            "explanation": question.get("explanation"),
                        }
                    )
            total = len(questions)
            percent = round(correct / total * 100, 1)
            db.save_quiz_result(
                user["id"], subject_id, percent, missed_topics=quiz["topic_name"] if wrong else None, is_demo=0
            )
            db.log_activity(user["id"], "quiz_submitted", "%s -> %d/%d" % (quiz["title"], correct, total))
            db.add_notification(user["id"], "Quiz result saved", "%s: %d/%d" % (quiz["title"], correct, total))
            if percent < db.LOW_SCORE_PERCENT:
                # Student -> Teacher: a critical score is pushed straight to the
                # subject's teacher instead of waiting to be noticed.
                _raise_teacher_alert(
                    user,
                    subject_id,
                    "%s scored %s on '%s' (%s) - below the %d%% pass line."
                    % (
                        user["full_name"],
                        _pct_or_dash(percent),
                        quiz["title"],
                        quiz["subject_name"],
                        db.LOW_SCORE_PERCENT,
                    ),
                )
                db.log_activity(user["id"], "low_score_alert", "%s -> %s" % (quiz["title"], _pct_or_dash(percent)))
            st.session_state["student_last_quiz"] = {
                "title": quiz["title"],
                "correct": correct,
                "total": total,
                "percent": percent,
                "wrong": wrong,
            }

    last = st.session_state.get("student_last_quiz")
    if last:
        st.success(
            "%s - %s: %d / %d (%s)"
            % (last["title"], t("score"), last["correct"], last["total"], _pct_or_dash(last["percent"]))
        )
        if last["wrong"]:
            with st.expander("Review your mistakes and explanations", expanded=True):
                for index, item in enumerate(last["wrong"], start=1):
                    st.markdown("**%d. %s**" % (index, item["text"]))
                    st.markdown("- Your answer: %s" % item["chosen"])
                    st.markdown("- %s: %s" % (t("correct_answer"), item["options"][item["correct_index"]]))
                    st.caption("Concept: %s" % (item["explanation"] or "No explanation was recorded for this question."))
        else:
            st.info("Perfect score - every answer was correct.")


# ------------------------------------------------ practice infinite AI quiz

def _subject_id(name):
    """Id of a subject given its name, or ``None`` when it is unknown."""
    for subject in db.list_subjects():
        if subject["name"] == name:
            return subject["id"]
    return None


def _practice_focus(user):
    """The ``(subject, topic)`` pairs this student should practise, weakest first.

    Built from the topics the student actually missed on past quizzes and the
    subjects the gap engine flagged High / Medium Risk. When the student has no
    history yet, the first topic of every subject is offered instead, so a
    practice test can always be generated.
    """
    subject_lookup = {subject["name"]: subject for subject in db.list_subjects()}
    pairs = []
    seen = set()

    def add(subject_name, topic_name):
        subject_name = (subject_name or "").strip()
        topic_name = (topic_name or "").strip()
        key = (subject_name.lower(), topic_name.lower())
        if not subject_name or key in seen:
            return
        seen.add(key)
        pairs.append((subject_name, topic_name))

    # 1. topics this student actually got wrong.
    for row in db.list_quiz_results(student_id=user["id"]):
        missed = (row.get("missed_topics") or "").strip()
        if missed:
            add(row["subject_name"], missed)

    # 2. subjects the gap engine flagged High / Medium Risk (most urgent first).
    order = {"High Risk": 0, "Medium Risk": 1}
    for gap in sorted(_gaps(user), key=lambda item: order.get(item["risk_level"], 5)):
        if gap["risk_level"] not in order:
            continue
        subject = subject_lookup.get(gap["subject"])
        topics = db.list_topics(subject["id"]) if subject else []
        add(gap["subject"], topics[0]["name"] if topics else "")

    # 3. no history yet - offer the first topic of every subject.
    if not pairs:
        for name, subject in subject_lookup.items():
            topics = db.list_topics(subject["id"])
            add(name, topics[0]["name"] if topics else "")

    return pairs


def _infinite_practice(user):
    """Practice Infinite AI Quiz - unlimited tests on this student's weak topics."""
    st.markdown("### Practice Infinite AI Quiz")
    st.caption(
        "Generate a fresh practice test on your weakest topics whenever you like. "
        "After you submit, the local Ollama model explains why the wrong answers "
        "happened and gives you a 20-minute drill."
    )

    focus = _practice_focus(user)
    if not focus:
        ui.empty_state("No subjects are available yet. Ask your teacher or admin to add one.")
        return

    labels = ["%s / %s" % (subject, topic or "General") for subject, topic in focus]

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Choose your focus", "Your weakest topics are listed first.")
        focus_label = st.selectbox("Focus topic", labels, key="practice_focus")
        difficulty = st.selectbox("Difficulty", DIFFICULTIES, key="practice_difficulty")
        count = st.slider("Questions", 3, 15, 5, key="practice_count")
        generate = st.button(
            "Generate practice test", type="primary", key="practice_generate", width="stretch"
        )

    if generate:
        subject_name, topic_name = focus[labels.index(focus_label)]
        result = ollama_service.generate_ai_quiz(
            subject_name,
            topic_name or "General",
            difficulty,
            num_questions=count,
            model=st.session_state.get("ollama_model", ollama_service.DEFAULT_MODEL),
        )
        if not result["questions"]:
            st.error(result["notice"] or "No questions could be generated. Try another topic.")
        else:
            st.session_state["practice_quiz"] = {
                "quiz_id": result["quiz_id"],
                "subject": subject_name,
                "topic": topic_name or "General",
                "questions": result["questions"],
                "source": result["source"],
            }
            st.session_state.pop("practice_result", None)
            st.rerun()

    practice = st.session_state.get("practice_quiz")
    if practice:
        _render_practice_quiz(user, practice)


def _render_practice_quiz(user, practice):
    """Render the generated practice test and diagnose the mistakes on submit."""
    questions = practice["questions"]
    st.markdown("#### %s / %s" % (practice["subject"], practice["topic"]))
    st.caption(
        "%d question(s) prepared with %s. Answer them and submit for an immediate "
        "AI diagnosis of anything you get wrong." % (len(questions), practice["source"])
    )

    with st.form("student_practice_form_%d" % practice["quiz_id"]):
        answers = {}
        for index, question in enumerate(questions, start=1):
            st.markdown("**%d. %s**" % (index, question["question"]))
            options = [
                "%s. %s" % (letter, question[key])
                for letter, key in zip("ABCD", ("opt_a", "opt_b", "opt_c", "opt_d"))
            ]
            answers[index - 1] = st.radio(
                "%s %d" % (t("question"), index),
                options,
                key="practice_q_%d_%d" % (practice["quiz_id"], index),
                label_visibility="collapsed",
            )
        submitted = st.form_submit_button(t("submit_quiz"), type="primary", width="stretch")

    if not submitted:
        # Keep showing the previous diagnosis until a new test is submitted.
        previous = st.session_state.get("practice_result")
        if previous:
            _show_practice_result(previous)
        return

    correct = 0
    wrong_texts = []
    for index, question in enumerate(questions):
        if "ABCD".index(answers[index][0]) == question["correct_index"]:
            correct += 1
        else:
            wrong_texts.append(question["question"])

    total = len(questions)
    percent = round(correct / total * 100, 1)
    subject_id = _subject_id(practice["subject"])
    if subject_id:
        db.save_quiz_result(
            user["id"],
            subject_id,
            percent,
            missed_topics=practice["topic"] if wrong_texts else None,
            is_demo=0,
        )
    db.log_activity(
        user["id"],
        "practice_submitted",
        "%s / %s -> %d/%d" % (practice["subject"], practice["topic"], correct, total),
    )

    # The diagnosis is written for this exact student so the teacher's Analytics
    # view can show the same explanation beside the score.
    diagnosis = ollama_service.analyze_test_mistakes(
        user["full_name"],
        practice["topic"],
        _pct_or_dash(percent),
        wrong_texts,
        model=st.session_state.get("ollama_model", ollama_service.DEFAULT_MODEL),
        student_id=user["id"],
        subject=practice["subject"],
    )

    if subject_id and percent < db.LOW_SCORE_PERCENT:
        _raise_teacher_alert(
            user,
            subject_id,
            "%s scored %s on an AI practice quiz (%s / %s) - below the %d%% pass line."
            % (
                user["full_name"],
                _pct_or_dash(percent),
                practice["subject"],
                practice["topic"],
                db.LOW_SCORE_PERCENT,
            ),
        )
        db.log_activity(
            user["id"], "low_score_alert", "%s practice -> %s" % (practice["subject"], _pct_or_dash(percent))
        )

    result = {
        "correct": correct,
        "total": total,
        "percent": percent,
        "wrong": wrong_texts,
        "diagnosis": diagnosis,
    }
    st.session_state["practice_result"] = result
    _show_practice_result(result)


def _show_practice_result(result):
    """Score, a list of the wrong answers and the Ollama diagnosis."""
    st.success(
        "%s: %d / %d (%s)"
        % (t("score"), result["correct"], result["total"], _pct_or_dash(result["percent"]))
    )
    if result["wrong"]:
        with st.expander("Review the questions you missed", expanded=True):
            for index, text in enumerate(result["wrong"], start=1):
                st.markdown("%d. %s" % (index, text))
    else:
        st.info("Perfect score - every answer was correct.")

    diagnosis = result["diagnosis"]
    st.markdown("#### Ollama AI Mistake Diagnosis")
    styles.ai_block(
        diagnosis["diagnosis"],
        "Source: %s | Model: %s"
        % (diagnosis["source"], diagnosis["model"] or "offline rule engine"),
    )


# ---------------------------------------------------------- 3-colour feedback

def _lesson_feedback(user):
    st.markdown("### 3-Color Lesson Feedback")
    subjects = db.list_subjects()
    if not subjects:
        ui.empty_state("No subjects available yet.")
        return

    subject_by_id = {subject["id"]: subject["name"] for subject in subjects}
    choice_labels = dict(FEEDBACK_CHOICES)

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("How well did you understand the lesson?", "Your signal goes straight to the teacher's dashboard.")
        with st.form("student_color_feedback"):
            subject_id = st.selectbox(
                t("select_subject"), list(subject_by_id), format_func=lambda key: subject_by_id[key], key="stu_fb_subject"
            )
            topic_options = {0: "Whole subject"}
            topic_options.update({topic["id"]: topic["name"] for topic in db.list_topics(subject_id)})
            topic_id = st.selectbox(
                "Lesson", list(topic_options), format_func=lambda key: topic_options[key], key="stu_fb_topic"
            )
            color = st.radio(
                "Your understanding",
                [code for code, _ in FEEDBACK_CHOICES],
                format_func=lambda code: choice_labels[code],
                horizontal=True,
                key="stu_fb_color",
            )
            comment = st.text_area("Comment (optional)", "Anything you want your teacher to know.")
            submitted = st.form_submit_button(t("submit_feedback"), type="primary", width="stretch")

        if submitted:
            note = comment.strip()
            if topic_id:
                note = "[%s] %s" % (topic_options[topic_id], note)
            db.save_classroom_feedback(
                user["id"], subject_id, color, note=note or None, source="web", is_demo=0
            )
            db.log_activity(user["id"], "feedback_submitted", "%s -> %s" % (subject_by_id[subject_id], color))
            if color == db.RED_CODE:
                # Student -> Teacher: a RED signal raises an immediate alert.
                _raise_teacher_alert(
                    user,
                    subject_id,
                    "%s flagged '%s' as RED (Not Understood)."
                    % (user["full_name"], topic_options.get(topic_id) or subject_by_id[subject_id]),
                )
            st.success("Thank you. Your '%s' feedback was saved." % choice_labels[color])

    rows = db.list_classroom_feedback(student_id=user["id"])
    counts = {code: 0 for code, _ in FEEDBACK_CHOICES}
    for row in rows:
        counts[row["color_code"]] = counts.get(row["color_code"], 0) + 1
    ui.metric_row(
        [
            {"label": "GREEN", "value": counts[db.GREEN_CODE], "note": "Fully Understood"},
            {"label": "YELLOW", "value": counts[db.YELLOW_CODE], "note": "Partially Understood"},
            {"label": "RED", "value": counts[db.RED_CODE], "note": "Not Understood"},
        ]
    )

    st.markdown("#### Your previous feedback")
    ui.table(
        [t("subject"), "Signal", "Note", "Date"],
        [
            [row["subject_name"], row["color_code"], row["note"] or "-", row["created_at"][:16]]
            for row in rows
        ],
    )


# --------------------------------------------------------------------- planner

def _planner(user):
    st.markdown("### AI Study Planner")
    gaps = _gaps(user)
    if not gaps:
        ui.empty_state("Take a quiz first so the planner has data to build a schedule.")
        return

    plan = _as_rows(ai.generate_study_plan(gaps, days=5))
    if not plan:
        st.success("No revision steps needed right now.")
        return

    ui.metric_row(
        [
            {"label": "Revision steps", "value": len(plan), "note": "across 5 days"},
            {"label": "Total time", "value": "%d min" % sum(row["minutes"] for row in plan), "note": "suggested"},
            {"label": "High Risk", "value": sum(1 for row in plan if row["risk_level"] == "High Risk"), "note": "start here"},
        ]
    )

    with st.container(border=True):
        styles.card_marker()
        styles.card_title("Prioritised Revision Schedule", "Most urgent topics are on Day 1")
        for day in ["Day %d" % number for number in range(1, 6)]:
            steps = [row for row in plan if row["day"] == day]
            if not steps:
                continue
            st.markdown("##### %s" % day)
            for step in steps:
                st.markdown(
                    "**%s** &nbsp; %s &nbsp; %d min"
                    % (step["focus"], styles.status_pill(step["risk_level"], RISK_KIND.get(step["risk_level"], "demo")), step["minutes"]),
                    unsafe_allow_html=True,
                )
                st.caption(step["action"])

    st.markdown("#### Study resources")
    subject_lookup = _subject_lookup()
    plan_subjects = sorted({row["subject"] for row in plan if row["subject"]})
    shown = False
    for name in plan_subjects:
        subject = subject_lookup.get(name)
        resources = db.list_resources(subject_id=subject["id"]) if subject else []
        if not resources:
            continue
        shown = True
        st.markdown("**%s**" % name)
        for resource in resources:
            st.markdown("- [%s](%s) &nbsp; %s" % (resource["title"], resource["url"], resource["topic_name"] or ""))
    if not shown:
        st.caption("No study resources have been added for these subjects yet.")

    st.info("The schedule is produced by the transparent rules engine. No machine-learning model is used yet.")


# -------------------------------------------------------------- doubt assistant

def _search_library(keyword):
    """Search quiz questions, concept explanations and topic resources."""
    needle = keyword.lower()
    matches = []
    for quiz in db.list_quizzes(published_only=True):
        for question in db.list_questions(quiz["id"]):
            haystack = " ".join(
                [question["text"], question.get("explanation") or ""]
                + [option for option in question["options"]]
            ).lower()
            if needle in haystack:
                matches.append(
                    {
                        "kind": "Quiz question",
                        "title": question["text"],
                        "detail": question.get("explanation"),
                        "answer": question["options"][question["correct_index"]],
                        "subject_id": quiz["subject_id"],
                        "subject": quiz["subject_name"],
                        "topic_id": quiz["topic_id"],
                        "topic": quiz["topic_name"],
                    }
                )
    for resource in db.list_resources():
        haystack = " ".join(
            [resource["title"] or "", resource["description"] or "", resource["topic_name"] or "", resource["subject_name"] or ""]
        ).lower()
        if needle in haystack:
            matches.append(
                {
                    "kind": "Resource",
                    "title": resource["title"],
                    "detail": resource["description"],
                    "url": resource["url"],
                    "subject_id": resource["subject_id"],
                    "subject": resource["subject_name"],
                    "topic_id": resource["topic_id"],
                    "topic": resource["topic_name"],
                }
            )
    return matches


def _doubt_assistant(user):
    st.markdown("### Doubt Assistant")
    keyword = st.text_input(
        "Search", placeholder="e.g. loops, binary search, methods, algebra", key="stu_doubt_search"
    )
    if not keyword.strip():
        st.caption("Type a keyword to search quiz questions, concept explanations and topic resources.")
        return

    matches = _search_library(keyword.strip())
    if not matches:
        ui.empty_state("No matches for '%s'. Try another keyword." % keyword.strip())
        return

    st.caption("%d result(s) for '%s'." % (len(matches), keyword.strip()))
    flag_targets = {}
    for match in matches:
        with st.container(border=True):
            st.markdown("**%s** &nbsp; %s" % (match["title"], ui.badge(match["kind"], ui.BLUE)), unsafe_allow_html=True)
            st.caption("%s / %s" % (match["subject"] or "-", match["topic"] or "-"))
            if match.get("answer"):
                st.markdown("%s: %s" % (t("correct_answer"), match["answer"]))
            if match.get("detail"):
                st.markdown("Concept: %s" % match["detail"])
            if match.get("url"):
                st.markdown("[Open resource](%s)" % match["url"])
        if match["subject_id"]:
            flag_targets[(match["subject_id"], match["topic_id"])] = (match["subject"], match["topic"])

    st.markdown("#### Still need teacher help?")
    st.caption("Flag a topic RED to tell your teacher you have not understood it.")
    for (subject_id, topic_id), (subject, topic) in flag_targets.items():
        label = "%s / %s" % (subject, topic or "Whole subject")
        if st.button("Flag '%s' as RED: Not Understood" % label, key="flag_%s_%s" % (subject_id, topic_id)):
            note = "Flagged as Not Understood from a Doubt Assistant search for '%s'." % keyword.strip()
            db.save_classroom_feedback(user["id"], subject_id, db.RED_CODE, note=note, source="web", is_demo=0)
            db.log_activity(user["id"], "feedback_submitted", "%s -> RED (doubt assistant)" % subject)
            _raise_teacher_alert(
                user, subject_id, "%s flagged '%s' as RED from the Doubt Assistant." % (user["full_name"], label)
            )
            st.success("'%s' was flagged RED. Your teacher will see it on their dashboard." % label)


# -------------------------------------------------------------- concept lab

#: Which simulation suits which subject wording, used to open the lab that
#: matches a concept the student is struggling with.
_LAB_HINTS = (
    (simulations.LABS[0], ("physics", "kinematic", "projectile", "motion", "velocity")),
    (simulations.LABS[1], ("data structure", "sort", "search", "algorithm", "array", "programming")),
    (simulations.LABS[2], ("math", "calculus", "derivative", "algebra", "limit", "statistic")),
    (simulations.LABS[3], ("database", "sql", "join", "dbms", "query")),
)


def _recommended_lab(subject):
    """The simulation that matches ``subject``, or ``None`` when none does."""
    name = (subject or "").lower()
    for lab, hints in _LAB_HINTS:
        if any(hint in name for hint in hints):
            return lab
    return None


def _flagged_concepts(user):
    """Concepts flagged High / Medium Risk, plus this student's RED signals.

    These are exactly the subjects the Interactive Concept Lab should open on,
    so the student can visualise the very topic showing up as a gap.
    """
    order = {"High Risk": 0, "Medium Risk": 1}
    flagged = {}
    gaps = sorted(_gaps(user), key=lambda item: order.get(item["risk_level"], 5))
    for gap in gaps:
        if gap["risk_level"] in order:
            flagged.setdefault(gap["subject"], gap["reason"])
    for row in db.list_classroom_feedback(student_id=user["id"], color_code=db.RED_CODE):
        flagged.setdefault(row["subject_name"], "You flagged this lesson RED (not understood).")
    return [{"subject": name, "reason": reason} for name, reason in flagged.items()]


def _concept_lab(user):
    """Interactive Concept Lab - simulations, opened on this student's risk areas."""
    st.markdown("### Interactive Concept Lab")
    st.caption(
        "Pick a lab, move the sliders and watch the concept respond in real time. "
        "These simulations are a sandbox for practice - nothing here is written to your record."
    )

    flagged = _flagged_concepts(user)
    if flagged:
        st.markdown(
            styles.status_pill("High Risk / RED concepts", "high"), unsafe_allow_html=True
        )
        for item in flagged[:5]:
            st.markdown("- **%s** - %s" % (item["subject"], item["reason"]))
        recommended = _recommended_lab(flagged[0]["subject"])
        # Seed the lab picker once so the matching simulation opens first; the
        # student stays free to switch afterwards.
        if recommended and "sim_lab_choice" not in st.session_state:
            st.session_state["sim_lab_choice"] = recommended
            st.info("Opening **%s**, the lab that matches your risk area." % recommended)

    simulations.render()
