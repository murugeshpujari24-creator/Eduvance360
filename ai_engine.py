"""Rule-based study-gap analysis.

The engine is deliberately transparent: every conclusion comes from a simple,
explainable rule that a teacher can verify by hand. No machine-learning model is
used yet. The functions here are the single place where the "AI" logic lives, so a
future model (for example a scikit-learn classifier) can be dropped in without
touching the user interface.

Two layers live in this module
------------------------------
1. **Portal layer** - :func:`analyse_student`, :func:`analyse_class`,
   :func:`students_needing_support`, :func:`student_summary`. These read straight
   from SQLite and feed the student / teacher / admin screens.
2. **Data layer** - :func:`detect_student_gaps`, :func:`generate_study_plan` and
   :func:`build_risk_alerts`. These take a *record set* (a pandas ``DataFrame`` or
   a plain list of dictionaries) so the same rules can be reused from a notebook,
   a CSV import or a future ML pipeline.

Input flexibility (important)
-----------------------------
A "record set" is anything that can be read row by row: a pandas ``DataFrame``, a
list of dictionaries, a list of ``sqlite3.Row`` objects, or ``None``. The helpers
below normalise any of these into a list of dictionaries, so the functions accept
a ``results_df`` exactly as requested while still working in this project, where
pandas cannot be imported (a Windows Application Control policy blocks its native
library). When pandas *is* available the results are returned as a real
``DataFrame``; otherwise they are returned as a list of dictionaries. Either way
the value is accepted back by :func:`generate_study_plan` and the other helpers.

Rules used - portal layer
-------------------------
Mastery level per topic
    accuracy >= 0.75            -> Strong
    0.50 <= accuracy < 0.75     -> Developing
    accuracy < 0.50             -> Weak

Repeated difficulty
    a topic where the student answered incorrectly 2 or more times.

Improvement trend
    compare the average accuracy of the first half of the attempts with the
    second half. A change of +0.10 or more is "Improving", -0.10 or worse is
    "Needs attention", anything in between is "Stable".

Rules used - data layer (risk taxonomy)
---------------------------------------
High Risk   (Critical Gap)   average score < 55%  OR the latest class signal is RED
Medium Risk (Moderate Gap)   average score 55%-74% OR the latest class signal is YELLOW
Low Risk    (Strong Mastery) average score >= 75%  OR a GREEN signal with no low score
Unassessed                   no quiz score and no class signal for that topic

The same three thresholds are shared with the ML placeholder below, so replacing
:func:`_classify_risk` with a trained model later changes no other code.

Scores: a value in 0..1 is read as a fraction (42 -> 42%), a value above 1 is read
as a percentage. If a row carries ``percent`` / ``accuracy`` or a ``max_score``
column those are used first, and a ``max_score`` argument can be passed in to
interpret bare marks like ``4 out of 5``.
"""

import database as db
from i18n import t

# --------------------------------------------------------------- portal layer
STRONG_THRESHOLD = 0.75
DEVELOPING_THRESHOLD = 0.50
REPEAT_MISTAKE_LIMIT = 2
TREND_DELTA = 0.10

# Minutes of revision suggested per weak topic, by level.
PLAN_MINUTES = {"Weak": 60, "Developing": 30, "Strong": 15}

# Optional extra guidance when a topic name matches a well-known subject topic.
TOPIC_HINTS = {
    "variables": "Revisit how values are stored and which data type each value uses.",
    "loops": "Trace how many times a loop body runs for small ranges before coding.",
    "functions": "Practise parameters and return values by splitting a long script into small functions.",
    "algebra": "Revise solving linear equations and expanding brackets step by step.",
    "geometry": "Draw the shape, label the formula, then substitute the values.",
    "data types": "Write one declaration for every primitive type and print it.",
    "methods": "Check the method signature: parameter types and the return type.",
    "algorithms": "Compare search and sort algorithms and their time complexity on paper.",
    "data structures": "Simulate push/pop and enqueue/dequeue by hand before coding.",
}

# ------------------------------------------------------------- data layer rules
HIGH_RISK_MAX = 0.55        # below this fraction -> High Risk (Critical Gap)
MEDIUM_RISK_MAX = 0.75      # below this fraction -> Medium Risk (Moderate Gap)

RISK_LEVELS = ("High Risk", "Medium Risk", "Low Risk", "Unassessed")
RISK_RANK = {level: index for index, level in enumerate(RISK_LEVELS)}

GAP_TYPES = {
    "High Risk": "Critical Gap",
    "Medium Risk": "Moderate Gap",
    "Low Risk": "Strong Mastery",
    "Unassessed": "Unassessed",
}

RISK_PLAN_MINUTES = {"High Risk": 60, "Medium Risk": 45, "Low Risk": 30, "Unassessed": 15}

FEEDBACK_SIGNALS = ("GREEN", "YELLOW", "RED")

# ----------------------------------------------------------- record-set helpers

_PANDAS = "unset"


def _pandas():
    """Return the pandas module if it can be imported, otherwise ``None``.

    pandas is optional on purpose: the whole application must keep working on
    machines where it cannot be imported.
    """
    global _PANDAS
    if _PANDAS == "unset":
        try:
            import pandas  # noqa: F401  (imported lazily, never at module load)
            _PANDAS = pandas
        except Exception:  # ImportError, or the Windows DLL policy block
            _PANDAS = None
    return _PANDAS


def _records(source):
    """Normalise any row container into a list of dictionaries.

    Accepts a pandas ``DataFrame``, a list of dictionaries, a list of
    ``sqlite3.Row`` objects, a single dictionary or ``None``.
    """
    if source is None:
        return []
    if hasattr(source, "to_dict") and hasattr(source, "columns"):
        # pandas DataFrame -> list of dicts
        return [dict(row) for row in source.to_dict("records")]
    if isinstance(source, dict):
        return [dict(source)]
    rows = []
    for row in source:
        rows.append(dict(row) if not isinstance(row, dict) else row)
    return rows


def as_records(source):
    """Public form of :func:`_records` for the portal layer.

    The engine returns a pandas ``DataFrame`` when pandas is importable, so the
    views must normalise that value back into a list of dictionaries before
    reading columns such as ``risk_level``.
    """
    return _records(source)


def _to_frame(rows):
    """Return ``rows`` as a pandas DataFrame when possible, else as a list."""
    pandas = _pandas()
    if pandas is not None:
        return pandas.DataFrame(rows)
    return rows


def _pick(row, *names, **kwargs):
    """Return the first non-empty value found under any of ``names``."""
    default = kwargs.get("default")
    for name in names:
        if name in row:
            value = row[name]
            if value is not None and value != "":
                return value
    return default


def _text(row, *names):
    value = _pick(row, *names)
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _clamp_percent(value):
    """Read a number as a percentage: 0..1 is a fraction, above 1 is a percent."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if 0 <= number <= 1:
        number *= 100.0
    return max(0.0, min(100.0, number))


def _score_percent(row, max_score=None):
    """Convert one quiz-result row into a percentage, or ``None`` if unusable."""
    explicit = _pick(row, "percent", "percentage", "accuracy")
    if explicit is not None:
        return _clamp_percent(explicit)

    raw = _pick(row, "score", "marks", "result")
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None

    scale = _pick(row, "max_score", "total", "out_of") or max_score
    if scale:
        try:
            return max(0.0, min(100.0, value / float(scale) * 100.0))
        except (TypeError, ValueError, ZeroDivisionError):
            return None
    return _clamp_percent(value)


def _signal(row):
    """Read the three-colour classroom signal of one feedback row."""
    value = _pick(row, "color_code", "colour_code", "color", "colour", "signal", "feedback")
    if value is None:
        return None
    letter = str(value).strip().upper()[:1]
    return {"G": "GREEN", "Y": "YELLOW", "R": "RED"}.get(letter)


def _student_key(row):
    return _pick(row, "student_id", "user_id", "student", "id")


def _subject_of(row):
    return _text(row, "subject_name", "subject", "subject_title", "course", "subject_id")


def _topic_of(row):
    return _text(row, "topic_name", "topic", "lesson", "chapter")


def _student_name(row):
    return _text(row, "student_name", "full_name", "name", "username")


def _class_of(row):
    return _text(row, "class_name", "section", "class")


def _latest_map(rows, key_func, value_func):
    """Keep the most recent value per key (``created_at`` wins, then first seen)."""
    best = {}
    for index, row in enumerate(rows):
        key = key_func(row)
        if key is None:
            continue
        stamp = str(_pick(row, "created_at", "created", "timestamp", "recorded_at", default="") or "")
        rank = (stamp, -index)
        if key not in best or rank > best[key][0]:
            best[key] = (rank, value_func(row))
    return {key: value[1] for key, value in best.items()}


def _classify_risk(percent, signal):
    """Apply the transparent risk rules. Replace this function to plug in an ML model."""
    fraction = None if percent is None else percent / 100.0
    if (fraction is not None and fraction < HIGH_RISK_MAX) or signal == "RED":
        return "High Risk"
    if (fraction is not None and fraction < MEDIUM_RISK_MAX) or signal == "YELLOW":
        return "Medium Risk"
    if (fraction is not None and fraction >= MEDIUM_RISK_MAX) or signal == "GREEN":
        return "Low Risk"
    return "Unassessed"


def _gap_recommendation(subject, topic, percent, signal, risk_level):
    """A specific, human-readable recommendation for one gap."""
    label = topic or subject or "this topic"
    scope = "'%s' (%s)" % (label, subject) if subject and topic else "'%s'" % label
    hint = TOPIC_HINTS.get((topic or "").strip().lower())
    score_text = "%d%%" % round(percent) if percent is not None else "no score yet"

    if risk_level == "High Risk":
        if signal == "RED":
            reason = "average %s and a RED classroom signal" % score_text
        else:
            reason = "average %s, below the 55%% pass line" % score_text
        base = (
            "Critical gap in %s: %s. Rebuild the basics with worked examples, then "
            "solve 10 guided practice questions before the next class." % (scope, reason)
        )
    elif risk_level == "Medium Risk":
        if signal == "YELLOW":
            reason = "average %s and a YELLOW signal (partly understood)" % score_text
        else:
            reason = "average %s, in the 55%%-74%% band" % score_text
        base = (
            "Moderate gap in %s: %s. Practise 10-15 mixed questions to push the score "
            "above 75%%." % (scope, reason)
        )
    elif risk_level == "Low Risk":
        base = (
            "Strong mastery in %s: average %s. Keep it fresh with a short revision "
            "every few weeks." % (scope, score_text)
        )
    else:
        base = (
            "No quiz score or classroom signal recorded for %s yet. Attempt a short "
            "quiz to assess this topic." % scope
        )
    return "%s %s" % (base, hint) if hint else base


def _risk_reason(percent, signal, extra=None):
    """Short reason string such as 'Avg 42% & RED classroom signal'."""
    parts = []
    if percent is not None:
        parts.append("Avg %d%%" % round(percent))
    if signal:
        parts.append("%s classroom signal" % signal)
    if extra and not parts:
        parts.append(extra)
    return " & ".join(parts) if parts else (extra or "No data")


# -------------------------------------------------------------- portal layer API

def level_for(accuracy):
    """Map an accuracy value (0..1) to a mastery level."""
    if accuracy >= STRONG_THRESHOLD:
        return "Strong"
    if accuracy >= DEVELOPING_THRESHOLD:
        return "Developing"
    return "Weak"


def recommendation_for(topic_name, level):
    """A short, human-readable revision suggestion."""
    hint = TOPIC_HINTS.get((topic_name or "").strip().lower())
    base = {
        "Weak": "Start from the basics of '%s' and redo the guided examples." % topic_name,
        "Developing": "Practise more questions on '%s' to push the score above 75%%." % topic_name,
        "Strong": "'%s' is solid - keep it fresh with a short revision now and then." % topic_name,
    }.get(level, "Revise '%s'." % topic_name)
    return "%s %s" % (base, hint) if hint else base


def analyse_student(student_id):
    """Full gap report for one student.

    Returns a dictionary with the topic breakdown, the weak/strong lists, the
    repeated difficulties, the recommendations, the study plan, and the trend.
    """
    stats = db.get_student_topic_stats(student_id)
    topics = []
    for row in stats:
        level = level_for(row["accuracy"])
        topics.append(
            {
                "subject_id": row["subject_id"],
                "subject": row["subject"],
                "topic_id": row["topic_id"],
                "topic": row["topic"],
                "attempts": row["attempts"],
                "correct": row["correct"],
                "accuracy": row["accuracy"],
                "level": level,
                "recommendation": recommendation_for(row["topic"], level),
            }
        )

    strong = [item for item in topics if item["level"] == "Strong"]
    developing = [item for item in topics if item["level"] == "Developing"]
    weak = [item for item in topics if item["level"] == "Weak"]

    # A topic is a repeated difficulty when the student got it wrong twice or more.
    repeated = []
    for item in topics:
        history = db.get_student_topic_history(student_id, item["topic_id"])
        wrong = sum(1 for entry in history if not entry["is_correct"])
        if wrong >= REPEAT_MISTAKE_LIMIT:
            repeated.append(
                {
                    "subject": item["subject"],
                    "topic": item["topic"],
                    "wrong_answers": wrong,
                    "attempts": item["attempts"],
                    "accuracy": item["accuracy"],
                }
            )

    # Recommended revision topics: weakest first.
    revision = sorted(weak + developing, key=lambda item: item["accuracy"])

    study_plan = []
    for index, item in enumerate(revision, start=1):
        study_plan.append(
            {
                "step": index,
                "subject": item["subject"],
                "topic": item["topic"],
                "level": item["level"],
                "minutes": PLAN_MINUTES.get(item["level"], 30),
                "reason": "Accuracy is %d%% (%s)."
                % (round(item["accuracy"] * 100), item["level"]),
                "action": item["recommendation"],
            }
        )

    total_attempts = sum(item["attempts"] for item in topics)
    total_correct = sum(item["correct"] for item in topics)
    overall = round(total_correct / total_attempts, 3) if total_attempts else 0.0

    return {
        "topics": topics,
        "strong": strong,
        "developing": developing,
        "weak": weak,
        "repeated_difficulty": repeated,
        "recommended_revision": revision,
        "study_plan": study_plan,
        "overall_accuracy": overall,
        "total_answers": total_attempts,
        "total_correct": total_correct,
        "trend": analyse_trend(student_id),
    }


def analyse_trend(student_id):
    """Compare the first half of the attempts with the second half."""
    timeline = db.get_student_attempt_timeline(student_id)
    if len(timeline) < 2:
        return {
            "status": "Stable",
            "first": timeline[0]["accuracy"] if timeline else 0.0,
            "last": timeline[-1]["accuracy"] if timeline else 0.0,
            "delta": 0.0,
            "points": len(timeline),
        }

    half = len(timeline) // 2
    first_half = timeline[:half] or timeline[:1]
    second_half = timeline[half:]
    first_avg = sum(item["accuracy"] for item in first_half) / len(first_half)
    second_avg = sum(item["accuracy"] for item in second_half) / len(second_half)
    delta = round(second_avg - first_avg, 3)

    if delta >= TREND_DELTA:
        status = "Improving"
    elif delta <= -TREND_DELTA:
        status = "Needs attention"
    else:
        status = "Stable"

    return {
        "status": status,
        "first": round(first_avg, 3),
        "last": round(second_avg, 3),
        "delta": delta,
        "points": len(timeline),
    }


def analyse_class(subject_id=None):
    """Class-wide view used by the teacher and administrator dashboards."""
    topic_stats = db.get_class_topic_stats(subject_id)
    topics = []
    for row in topic_stats:
        topics.append(
            {
                "subject_id": row["subject_id"],
                "subject": row["subject"],
                "topic_id": row["topic_id"],
                "topic": row["topic"],
                "attempts": row["attempts"],
                "correct": row["correct"],
                "accuracy": row["accuracy"],
                "level": level_for(row["accuracy"]),
            }
        )

    total_attempts = sum(item["attempts"] for item in topics)
    total_correct = sum(item["correct"] for item in topics)
    overall = round(total_correct / total_attempts, 3) if total_attempts else 0.0

    return {
        "topics": sorted(topics, key=lambda item: item["accuracy"]),
        "weak_topics": [item for item in topics if item["level"] == "Weak"],
        "strong_topics": [item for item in topics if item["level"] == "Strong"],
        "class_average": overall,
        "total_answers": total_attempts,
    }


def student_summary(student_id):
    """Small summary used inside teacher tables."""
    report = analyse_student(student_id)
    return {
        "accuracy": report["overall_accuracy"],
        "weak_count": len(report["weak"]),
        "developing_count": len(report["developing"]),
        "strong_count": len(report["strong"]),
        "weak_topics": [item["topic"] for item in report["weak"]],
        "trend": report["trend"]["status"],
    }


def students_needing_support(subject_id=None):
    """Students flagged either by RED classroom feedback or by weak quiz topics.

    Returns a list of dictionaries with one row per student and the reasons why the
    student was flagged.
    """
    rows = {}

    for student in db.list_users("student"):
        summary = student_summary(student["id"])
        if summary["weak_count"]:
            rows[student["id"]] = {
                "student_id": student["id"],
                "name": student["full_name"],
                "class_name": student["class_name"],
                "accuracy": summary["accuracy"],
                "weak_topics": summary["weak_topics"],
                "red_feedback": [],
                "reasons": ["%d weak topic(s): %s" % (summary["weak_count"], ", ".join(summary["weak_topics"]))],
            }

    feedback = db.list_class_feedback(subject_id=subject_id, status=db.RED)
    for item in feedback:
        entry = rows.setdefault(
            item["student_id"],
            {
                "student_id": item["student_id"],
                "name": item["student_name"],
                "class_name": None,
                "accuracy": 0.0,
                "weak_topics": [],
                "red_feedback": [],
                "reasons": [],
            },
        )
        label = item["topic_name"] or item["lesson"] or item["subject_name"]
        entry["red_feedback"].append("%s (%s)" % (item["subject_name"], label))
        entry["reasons"].append("Flagged '%s' as Not Understood" % item["subject_name"])

    return sorted(rows.values(), key=lambda item: item["accuracy"])


def explain_rules():
    """Text used in the interface so the analysis stays transparent."""
    return (
        "Levels: accuracy >= %d%% is Strong, %d%%-%d%% is Developing, below %d%% is Weak. "
        "A topic is a repeated difficulty after %d wrong answers. "
        "The trend compares the first half of the attempts with the second half "
        "(change of %d%% or more counts)."
        % (
            STRONG_THRESHOLD * 100,
            DEVELOPING_THRESHOLD * 100,
            STRONG_THRESHOLD * 100,
            DEVELOPING_THRESHOLD * 100,
            REPEAT_MISTAKE_LIMIT,
            TREND_DELTA * 100,
        )
    )


def explain_risk_rules():
    """Plain-language description of the risk taxonomy, for the dashboards."""
    return (
        "Risk rules: High Risk (Critical Gap) when the average score is below %d%% OR the latest "
        "classroom signal is RED; Medium Risk (Moderate Gap) when the average score is %d%%-%d%% OR "
        "the latest signal is YELLOW; Low Risk (Strong Mastery) when the average score is %d%% or "
        "higher, or the latest signal is GREEN with no low score; otherwise Unassessed."
        % (
            HIGH_RISK_MAX * 100,
            HIGH_RISK_MAX * 100,
            MEDIUM_RISK_MAX * 100,
            MEDIUM_RISK_MAX * 100,
        )
    )


def level_label(level):
    """Translate a level name for display."""
    key = {"Strong": "strong", "Weak": "weak", "Developing": "developing"}.get(level)
    return t(key) if key else level


# ---------------------------------------------------------------- data layer API

def detect_student_gaps(results_df, feedback_df, subjects_df=None, max_score=None):
    """Per subject/topic gap report for every student found in the data.

    ``results_df``  quiz results - needs a student id, a subject, an optional
                    topic and a score (``score`` + optional ``max_score``, or a
                    ``percent`` / ``accuracy`` column).
    ``feedback_df`` classroom feedback - needs a student id, a subject, an optional
                    topic and a three-colour signal (``color_code``).
    ``subjects_df`` optional curriculum list (``subject`` + optional ``topic``) used
                    to report topics that have no data yet as ``Unassessed``.
    ``max_score``   optional denominator for bare marks, e.g. 5 for "4 out of 5".

    Returns a record set with one row per (student, subject, topic) and the columns
    ``student_id``, ``student_name``, ``class_name``, ``subject``, ``topic``,
    ``average_score``, ``attempts``, ``latest_feedback``, ``risk_level``,
    ``gap_type``, ``reason`` and ``ai_recommendation``; sorted by risk.
    """
    results = _records(results_df)
    feedback = _records(feedback_df)
    subjects = _records(subjects_df)

    # Latest classroom signal per (student, subject, topic) and per (student, subject).
    signal_by_key = _latest_map(
        feedback,
        lambda row: (_student_key(row), _subject_of(row), _topic_of(row)),
        _signal,
    )
    signal_by_subject = _latest_map(
        feedback,
        lambda row: (_student_key(row), _subject_of(row)),
        _signal,
    )

    # Identity columns seen per student, so a student without scores still shows up.
    identities = {}
    for row in results + feedback:
        key = _student_key(row)
        if key is None:
            continue
        identities.setdefault(key, {"student_name": _student_name(row), "class_name": _class_of(row)})

    # Every (student, subject, topic) we must report on.
    keys = set()
    for row in results + feedback:
        keys.add((_student_key(row), _subject_of(row), _topic_of(row)))

    curriculum = set()
    for row in subjects:
        curriculum.add((_subject_of(row), _topic_of(row)))

    for student_id in identities:
        for subject, topic in curriculum:
            if subject is not None:
                keys.add((student_id, subject, topic))

    rows = []
    for student_id, subject, topic in keys:
        if subject is None:
            continue

        matching = [
            row
            for row in results
            if _student_key(row) == student_id and _subject_of(row) == subject
            and (topic is None or _topic_of(row) in (topic, None))
        ]
        percents = [value for value in (_score_percent(row, max_score) for row in matching) if value is not None]
        percent = round(sum(percents) / len(percents), 1) if percents else None

        signal = signal_by_key.get((student_id, subject, topic)) or signal_by_subject.get(
            (student_id, subject)
        )

        risk_level = _classify_risk(percent, signal)
        identity = identities.get(student_id, {})

        rows.append(
            {
                "student_id": student_id,
                "student_name": identity.get("student_name"),
                "class_name": identity.get("class_name"),
                "subject": subject,
                "topic": topic,
                "average_score": percent,
                "attempts": len(matching),
                "latest_feedback": signal,
                "risk_level": risk_level,
                "gap_type": GAP_TYPES[risk_level],
                "reason": _risk_reason(percent, signal),
                "ai_recommendation": _gap_recommendation(subject, topic, percent, signal, risk_level),
            }
        )

    rows.sort(
        key=lambda row: (
            RISK_RANK.get(row["risk_level"], len(RISK_LEVELS)),
            row["average_score"] if row["average_score"] is not None else 999,
            str(row["subject"]),
        )
    )
    return _to_frame(rows)


def generate_study_plan(gap_df, days=5):
    """Turn a gap report into a prioritised ``days``-day revision schedule.

    Gaps are ordered High Risk first (then Medium, then Low) and spread across the
    days so the most urgent topics land on Day 1. Each row carries the day, the
    subject/topic, the risk level, suggested minutes and the concrete action.
    """
    rows = _records(gap_df)
    actionable = [
        row
        for row in rows
        if row.get("risk_level") in ("High Risk", "Medium Risk", "Low Risk")
    ]
    actionable.sort(
        key=lambda row: (
            RISK_RANK.get(row.get("risk_level"), len(RISK_LEVELS)),
            row.get("average_score") if row.get("average_score") is not None else 999,
        )
    )

    assignments = []
    for index, gap in enumerate(actionable):
        day_index = (index % max(1, days)) + 1
        risk_level = gap.get("risk_level")
        assignments.append(
            {
                "day": "Day %d" % day_index,
                "day_index": day_index,
                "order": index + 1,
                "subject": gap.get("subject"),
                "topic": gap.get("topic"),
                "risk_level": risk_level,
                "gap_type": gap.get("gap_type") or GAP_TYPES.get(risk_level),
                "minutes": RISK_PLAN_MINUTES.get(risk_level, 30),
                "average_score": gap.get("average_score"),
                "focus": "%s%s"
                % (
                    gap.get("subject") or "",
                    " / %s" % gap["topic"] if gap.get("topic") else "",
                ),
                "action": gap.get("ai_recommendation")
                or _gap_recommendation(
                    gap.get("subject"), gap.get("topic"), gap.get("average_score"), None, risk_level
                ),
            }
        )

    assignments.sort(key=lambda row: (row["day_index"], row["order"]))
    return _to_frame(assignments)


def build_risk_alerts(users_df, results_df, feedback_df, max_score=None):
    """Risk list for every student, for the Teacher Dashboard.

    Combines each student's average quiz score with their latest three-colour
    classroom signal across all subjects and classes, and returns one row per
    student sorted by risk (``High Risk`` first, then ``Medium Risk``, then
    ``Low Risk``) with a plain-language reason such as
    ``"Avg 42% & RED classroom signal"``.

    Columns: ``student_id``, ``name``, ``class_name``, ``average_score``,
    ``latest_feedback``, ``risk_level``, ``gap_type``, ``reason`` and
    ``subjects_at_risk``.
    """
    users = _records(users_df)
    results = _records(results_df)
    feedback = _records(feedback_df)

    # Build the roster from the user list, then add anyone seen only in the data.
    roster = {}
    for row in users:
        role = _pick(row, "role", "user_role")
        if role is not None and str(role).strip().lower() not in ("", "student"):
            continue
        key = _student_key(row)
        if key is None:
            continue
        roster[key] = {
            "name": _student_name(row),
            "class_name": _class_of(row),
        }

    for row in results + feedback:
        key = _student_key(row)
        if key is None:
            continue
        roster.setdefault(key, {"name": _student_name(row), "class_name": _class_of(row)})
        if not roster[key].get("name"):
            roster[key]["name"] = _student_name(row)
        if not roster[key].get("class_name"):
            roster[key]["class_name"] = _class_of(row)

    alerts = []
    for student_id, info in roster.items():
        own_results = [row for row in results if _student_key(row) == student_id]
        own_feedback = [row for row in feedback if _student_key(row) == student_id]

        percents = [
            value for value in (_score_percent(row, max_score) for row in own_results) if value is not None
        ]
        average = round(sum(percents) / len(percents), 1) if percents else None

        latest = _latest_map(
            own_feedback, lambda row: "student", _signal
        ).get("student")

        at_risk = sorted(
            {
                _subject_of(row)
                for row in own_feedback
                if _signal(row) in ("RED", "YELLOW") and _subject_of(row)
            }
        )

        risk_level = _classify_risk(average, latest)
        alerts.append(
            {
                "student_id": student_id,
                "name": info.get("name") or "Student %s" % student_id,
                "class_name": info.get("class_name"),
                "average_score": average,
                "latest_feedback": latest,
                "risk_level": risk_level,
                "gap_type": GAP_TYPES[risk_level],
                "reason": _risk_reason(average, latest, extra="No quiz or feedback data"),
                "subjects_at_risk": at_risk,
            }
        )

    alerts.sort(
        key=lambda row: (
            RISK_RANK.get(row["risk_level"], len(RISK_LEVELS)),
            row["average_score"] if row["average_score"] is not None else 999,
            str(row["name"]),
        )
    )
    return _to_frame(alerts)
