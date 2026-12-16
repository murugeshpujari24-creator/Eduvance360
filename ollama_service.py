"""Local Ollama LLM integration for AI Study Gap Finder.

Everything in this module talks to an Ollama server running on the same machine
(``http://localhost:11434``). Nothing here is required for the application to
work: every function pings the server first and, when Ollama is not running,
falls back to a fully offline generator built from the course material, so a
demonstration never breaks.

Public API
----------
``check_ollama_status()``       -> ``(is_online, available_models)``
``generate_ai_quiz(...)``       -> questions saved to SQLite and returned
``analyze_test_mistakes(...)``  -> 3-point root-cause diagnosis, saved to SQLite
``ask_ai_tutor(...)``           -> step-by-step explanation for one question

Model choice
------------
Small quantised models keep generation fast on a standard 8 GB RAM laptop.
Pull one with::

    ollama pull llama3.2:1b

``RECOMMENDED_MODELS`` lists the lightweight models this app was tuned for and
``recommend_model()`` picks the best one that is actually installed.

The HTTP calls use only the Python standard library, so this module adds no new
dependency to ``requirements.txt``.
"""

import json
import urllib.error
import urllib.request

import streamlit as st

import database as db
import quiz_bank

# ------------------------------------------------------------------ endpoints
OLLAMA_HOST = "http://localhost:11434"
TAGS_URL = OLLAMA_HOST + "/api/tags"
GENERATE_URL = OLLAMA_HOST + "/api/generate"

#: A 1-second ping is enough: the server is either on this machine or it is not.
STATUS_TIMEOUT = 1
#: Small models answer in seconds; the longer budget also covers a cold start.
GENERATE_TIMEOUT = 120

DEFAULT_MODEL = "llama3.2:1b"

#: Lightweight models that stay smooth on a standard 8 GB RAM laptop.
RECOMMENDED_MODELS = ("llama3.2:1b", "qwen2.5:1.5b", "gemma2:2b")

#: Value written to the ``source`` column for anything the LLM produced.
AI_SOURCE = "Ollama AI"
#: Value written to the ``source`` column for the offline fallback.
LOCAL_SOURCE = "Local Template"

_OPTION_KEYS = ("opt_a", "opt_b", "opt_c", "opt_d")
_LETTERS = {"a": 0, "b": 1, "c": 2, "d": 3}


# --------------------------------------------------------------- server status

def check_ollama_status():
    """Ping ``/api/tags`` and report whether the local Ollama server is up.

    Returns a ``(is_online, available_models)`` tuple. ``available_models`` is
    the list of model names the server can serve, and is empty when it is down.
    """
    try:
        with urllib.request.urlopen(TAGS_URL, timeout=STATUS_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return False, []

    models = []
    for entry in payload.get("models") or []:
        name = entry.get("name") or entry.get("model")
        if name:
            models.append(name)
    return True, models


def recommend_model(available_models=None):
    """Return the lightest recommended model that is actually installed.

    ``llama3.2:1b`` is preferred because it answers fast on 8 GB laptops;
    ``qwen2.5:1.5b`` and ``gemma2:2b`` are the next choices. When none of them
    is installed the first installed model is used, and when Ollama holds no
    model at all ``DEFAULT_MODEL`` is returned so the caller still has a name.
    """
    if available_models is None:
        _, available_models = check_ollama_status()

    for model in RECOMMENDED_MODELS:
        if model in available_models:
            return model
    # The registry may report the same model with a quantisation suffix, e.g.
    # "llama3.2:1b-instruct-q4_K_M".
    for model in RECOMMENDED_MODELS:
        family = model.split(":")[0]
        for installed in available_models:
            if installed.startswith(family):
                return installed
    if available_models:
        return available_models[0]
    return DEFAULT_MODEL


# ----------------------------------------------------------------- http helper

def _generate(prompt, model, timeout=GENERATE_TIMEOUT, json_mode=False):
    """Ask Ollama to complete ``prompt``.

    Returns the model's text, or ``None`` when the server cannot be reached, so
    the caller can silently switch to its offline fallback.
    """
    payload = {"model": model or DEFAULT_MODEL, "prompt": prompt, "stream": False}
    if json_mode:
        # Ollama then constrains the output to a valid JSON document.
        payload["format"] = "json"

    request = urllib.request.Request(
        GENERATE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return body.get("response") or ""


def _offline_notice(feature):
    """The status notice shown whenever the offline fallback takes over."""
    return (
        "Ollama is not running at %s, so %s used the built-in offline generator "
        "instead. Run `ollama serve` and `ollama pull %s` to switch on AI output."
        % (OLLAMA_HOST, feature, DEFAULT_MODEL)
    )


# ------------------------------------------------------------- JSON utilities

def _extract_json(text):
    """Pull the first JSON array or object out of a model answer."""
    if not text:
        return None

    cleaned = text.strip()
    if "```" in cleaned:
        # Drop a ```json ... ``` fence if the model added one.
        parts = cleaned.split("```")
        if len(parts) >= 3:
            cleaned = parts[1]
        if cleaned.lstrip().lower().startswith("json"):
            cleaned = cleaned.lstrip()[4:]

    for opener, closer in (("[", "]"), ("{", "}")):
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except ValueError:
                continue
    try:
        return json.loads(cleaned)
    except ValueError:
        return None


def _correct_index(value, options):
    """Read ``correct_opt`` in any form the model may send.

    Accepts ``"b"``, ``"B"``, ``"2"``, ``2``, ``"opt_b"``, ``"option b"`` or the
    full text of the correct option.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        if 0 <= value <= 3:
            return value
        if 1 <= value <= 4:
            return value - 1
        return None

    token = str(value).strip().lower()
    if token in _LETTERS:
        return _LETTERS[token]
    if len(token) == 1 and token in "1234":
        return int(token) - 1
    for prefix in ("opt_", "option_", "option ", "answer_"):
        if token.startswith(prefix):
            token = token[len(prefix):].strip()
            break
    token = token.strip(" .:)-")
    if token in _LETTERS:
        return _LETTERS[token]
    for index, option in enumerate(options):
        if option.strip().lower() == str(value).strip().lower():
            return index
    return None


def _normalise_question(raw):
    """Convert one parsed MCQ into the shape the ``questions`` table stores."""
    if not isinstance(raw, dict):
        return None

    text = str(raw.get("question") or raw.get("text") or "").strip()
    options = []
    if all(raw.get(key) is not None for key in _OPTION_KEYS):
        options = [str(raw[key]).strip() for key in _OPTION_KEYS]
    else:
        listed = raw.get("options")
        if isinstance(listed, list) and len(listed) >= 4:
            options = [str(item).strip() for item in listed[:4]]

    if not text or len(options) < 4 or not all(options):
        return None

    correct_index = _correct_index(raw.get("correct_opt"), options)
    if correct_index is None:
        return None

    return {
        "question": text,
        "opt_a": options[0],
        "opt_b": options[1],
        "opt_c": options[2],
        "opt_d": options[3],
        "correct_opt": "abcd"[correct_index],
        "correct_index": correct_index,
        "explanation": str(raw.get("explanation") or "").strip(),
    }


def _coerce_questions(payload, limit):
    """Normalise a bare list or a ``{"questions": [...]}`` document."""
    if isinstance(payload, dict):
        for key in ("questions", "mcqs", "items", "data"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            payload = [payload]
    if not isinstance(payload, list):
        return []

    questions = []
    for raw in payload:
        question = _normalise_question(raw)
        if question:
            questions.append(question)
        if len(questions) >= limit:
            break
    return questions


# ---------------------------------------------------------------- AI quiz maker

_QUIZ_PROMPT = """You are an exam setter for a college course.

Write exactly %(count)d multiple-choice questions.
Subject: %(subject)s
Topic: %(topic)s
Difficulty: %(difficulty)s

Return ONLY a JSON array of objects, with no text before or after it.
Every object must have exactly these keys:
  "question", "opt_a", "opt_b", "opt_c", "opt_d", "correct_opt", "explanation"

Rules:
- "correct_opt" must be one of "a", "b", "c", "d".
- "explanation" is one short sentence saying why the correct option is right.
- The four options must be distinct and plausible; never use "all of the above".
"""

#: Generic recall frames used only when the offline pool runs out of real
#: course questions. Each entry is (question, options, correct_index, explanation).
_TEMPLATE_QUESTIONS = (
    (
        "Which action best closes a learning gap in %(topic)s?",
        [
            "Reading the notes once more from start to finish",
            "Re-answering the missed questions, then explaining each answer aloud",
            "Moving straight on to a new topic",
            "Copying the answer key into the notebook",
        ],
        1,
        "Active recall plus self-explanation repairs a gap faster than passive revision.",
    ),
    (
        "Before answering a multiple-choice question on %(topic)s, what should be worked out first?",
        [
            "What exactly is given and what exactly is asked",
            "Which option is the longest",
            "Which option was correct last time",
            "Where the question appears in the textbook",
        ],
        0,
        "Separating the given data from the required result prevents most misread questions.",
    ),
    (
        "A mistake in %(topic)s keeps repeating. What is the most useful next step?",
        [
            "Practise the same idea on two fresh examples and check every step",
            "Highlight the whole chapter",
            "Skip the topic and hope it is not asked again",
            "Memorise the answer of the wrong attempt",
        ],
        0,
        "Applying an idea to new examples shows whether it is really understood.",
    ),
    (
        "Which revision pattern gives the strongest memory of %(topic)s?",
        [
            "One long session the night before the test",
            "Short spaced sessions across several days",
            "Reading the notes silently only",
            "Listening to the lecture once",
        ],
        1,
        "Spaced repetition across days beats a single cramming session.",
    ),
)


def _match_key(mapping, wanted):
    """Case-insensitive dictionary key lookup, e.g. 'python' -> 'Python'."""
    if not wanted:
        return None
    for key in mapping:
        if key.strip().lower() == wanted.strip().lower():
            return key
    return None


def _offline_questions(subject, topic, difficulty, num_questions):
    """Build the offline question pool without any model.

    The pool prefers questions that already exist in SQLite for this subject and
    topic, then the curated ``quiz_bank`` content, and finally a few generic
    recall frames, so the demonstration always has sensible questions to show.
    """
    pool = []
    seen = set()

    def add(text, options, correct_index, explanation):
        text = (text or "").strip()
        if not text or not options or len(options) < 4:
            return
        key = text.lower()
        if key in seen:
            return
        seen.add(key)
        pool.append(
            {
                "question": text,
                "opt_a": str(options[0]),
                "opt_b": str(options[1]),
                "opt_c": str(options[2]),
                "opt_d": str(options[3]),
                "correct_opt": "abcd"[correct_index],
                "correct_index": correct_index,
                "explanation": explanation or "",
            }
        )

    # 1. questions already stored for this subject / topic.
    for quiz in db.list_quizzes():
        if quiz["subject_name"].strip().lower() != subject.lower():
            continue
        if quiz["topic_name"].strip().lower() != topic.lower():
            continue
        for row in db.list_questions(quiz["id"]):
            add(row["text"], row["options"], row["correct_index"], row.get("explanation"))

    # 2. the curated question bank shipped with the project.
    bank_subject = _match_key(quiz_bank.QUESTION_BANK, subject)
    if bank_subject is None:
        # A stored subject such as "Python Programming" should still find the
        # "Python" content of the bank.
        for key in quiz_bank.QUESTION_BANK:
            if key.strip().lower() in subject.lower():
                bank_subject = key
                break
    if bank_subject:
        bank_topics = quiz_bank.QUESTION_BANK[bank_subject]
        bank_topic = _match_key(bank_topics, topic)
        names = [bank_topic] if bank_topic else list(bank_topics)
        for name in names:
            for item in bank_topics[name]:
                add(item["question"], item["options"], item["answer"], quiz_bank.get_tip(name))

    # 3. generic revision frames, always available.
    for frame, options, correct_index, explanation in _TEMPLATE_QUESTIONS:
        add(
            frame % {"topic": topic, "subject": subject, "difficulty": difficulty},
            options,
            correct_index,
            explanation,
        )

    return pool[:num_questions]


def _resolve_topic(subject_id, topic):
    """Return the id of ``topic`` under ``subject_id``, creating it if needed."""
    for existing in db.list_topics(subject_id):
        if existing["name"].strip().lower() == topic.strip().lower():
            return existing["id"]
    return db.create_topic(subject_id, topic)


def _store_quiz(subject, topic, difficulty, questions, source):
    """Write the quiz and its questions to SQLite, tagged with ``source``."""
    subject_id = db.create_subject(subject)
    topic_id = _resolve_topic(subject_id, topic)
    title = "%s quiz - %s / %s (%s)" % (source, subject, topic, difficulty)
    quiz_id = db.create_quiz(
        title, subject_id, topic_id, duration_min=10, source=source
    )
    for question in questions:
        db.add_question(
            quiz_id,
            question["question"],
            [question["opt_a"], question["opt_b"], question["opt_c"], question["opt_d"]],
            question["correct_index"],
            question["explanation"] or None,
            source=source,
        )
    return quiz_id


def generate_ai_quiz(subject, topic, difficulty, num_questions=5, model=DEFAULT_MODEL):
    """Generate unlimited practice MCQs for one subject and topic.

    Ollama is asked for a strictly JSON list of questions. The parsed questions
    are written straight into SQLite (the ``quizzes`` row and every ``questions``
    row carry ``source = 'Ollama AI'``) and returned to the caller.

    When Ollama is offline, times out, or answers with unreadable JSON, the
    built-in offline generator produces the questions instead, they are stored
    with ``source = 'Local Template'``, and a status notice explains why.

    Returns a dict::

        {"questions": [...], "quiz_id": int, "source": str,
         "online": bool, "model": str, "notice": str}
    """
    subject = (subject or "General").strip() or "General"
    topic = (topic or "General").strip() or "General"
    difficulty = (difficulty or "Medium").strip() or "Medium"
    num_questions = max(1, int(num_questions or 1))

    is_online, models = check_ollama_status()
    used_model = model
    questions = []
    notice = None

    if not is_online:
        notice = _offline_notice("quiz generation")
    else:
        used_model = model if model in models else recommend_model(models)
        answer = _generate(
            _QUIZ_PROMPT
            % {
                "count": num_questions,
                "subject": subject,
                "topic": topic,
                "difficulty": difficulty,
            },
            used_model,
            json_mode=True,
        )
        questions = _coerce_questions(_extract_json(answer), num_questions)
        if not questions:
            notice = (
                "Ollama answered but the response was not readable JSON, so the "
                "built-in offline generator was used instead."
            )

    source = AI_SOURCE if questions else LOCAL_SOURCE
    if not questions:
        questions = _offline_questions(subject, topic, difficulty, num_questions)

    if not questions:
        return {
            "questions": [],
            "quiz_id": None,
            "source": source,
            "online": is_online,
            "model": used_model,
            "notice": "No questions could be produced for this subject and topic.",
        }

    quiz_id = _store_quiz(subject, topic, difficulty, questions, source)

    if notice:
        st.warning("%s %d question(s) were prepared." % (notice, len(questions)))

    return {
        "questions": questions,
        "quiz_id": quiz_id,
        "source": source,
        "online": is_online,
        "model": used_model,
        "notice": notice or "",
    }


# ------------------------------------------------------- mistake root-cause AI

_DIAGNOSIS_PROMPT = """You are a supportive academic tutor analysing one test result.

Student: %(student)s
Topic: %(topic)s
Score achieved: %(score)s
Questions answered incorrectly:
%(wrong)s

Reply with exactly three numbered points and nothing else, at most 60 words:
1. The precise conceptual misconception behind these wrong answers.
2. The likely root cause of the mistake (a confused definition, a skipped step,
   a misread question, or a guessed answer).
3. A concrete 20-minute micro-revision drill the student can do right now.
Plain text only. Do not repeat the questions.
"""


def _offline_diagnosis(topic, score, wrong_questions):
    """Rule-based three-point diagnosis used when Ollama is not available."""
    missed = list(wrong_questions or [])
    count = len(missed)
    sample = missed[0] if missed else "the questions that were marked wrong"
    if len(sample) > 70:
        sample = sample[:67] + "..."

    return "\n".join(
        [
            "1. Misconception: the wrong answers on %s show one weak link - the rule "
            "itself was not applied to the exact case that was asked, rather than the "
            "topic being completely unknown." % topic,
            "2. Root cause: %d answer(s) went wrong, starting with \"%s\". Read the "
            "questions again and check whether a keyword was misread or a step was "
            "skipped under time pressure." % (count, sample),
            "3. 20-minute drill: 5 min re-read the %s notes, 10 min re-answer these "
            "%d question(s) from memory without looking at the answers, then 5 min "
            "explain each answer out loud in your own words." % (topic, count),
        ]
    )


def analyze_test_mistakes(student_name, topic, score, wrong_questions_list, model=DEFAULT_MODEL,
                          student_id=None, subject=None):
    """Explain why a student's wrong answers happened, in three points.

    The missed questions and the score are sent to Ollama, which returns a
    concise 3-point diagnosis (misconception, root cause, 20-minute drill).
    The diagnosis is stored in the ``mistake_analyses`` table so it can be shown
    again later - by the student straight after submission and by the teacher in
    Reports & Analytics, which is why ``student_id`` and ``subject`` may be
    passed in to link the row to the exact student. When Ollama is offline a
    rule-based diagnosis is written and saved instead, and a status notice
    explains the fallback.

    Returns a dict::

        {"diagnosis": str, "source": str, "online": bool, "model": str,
         "analysis_id": int, "notice": str}
    """
    student_name = (student_name or "Student").strip() or "Student"
    topic = (topic or "the topic").strip() or "the topic"
    wrong_questions = [
        str(item).strip() for item in (wrong_questions_list or []) if str(item).strip()
    ]

    is_online, models = check_ollama_status()
    used_model = model
    diagnosis = ""
    notice = None

    if not is_online:
        notice = _offline_notice("the mistake analysis")
    else:
        used_model = model if model in models else recommend_model(models)
        answer = _generate(
            _DIAGNOSIS_PROMPT
            % {
                "student": student_name,
                "topic": topic,
                "score": score,
                "wrong": "\n".join("- %s" % item for item in wrong_questions)
                or "- (none recorded)",
            },
            used_model,
        )
        diagnosis = (answer or "").strip()
        if not diagnosis:
            notice = (
                "Ollama answered but no diagnosis came back, so the built-in "
                "rule-based analysis was used instead."
            )

    source = AI_SOURCE if diagnosis else LOCAL_SOURCE
    if not diagnosis:
        diagnosis = _offline_diagnosis(topic, score, wrong_questions)

    analysis_id = db.save_mistake_analysis(
        student_name,
        subject,
        topic,
        score,
        wrong_questions,
        diagnosis,
        model=used_model if source == AI_SOURCE else None,
        source=source,
        student_id=student_id,
    )

    if notice:
        st.warning(notice)

    return {
        "diagnosis": diagnosis,
        "source": source,
        "online": is_online,
        "model": used_model,
        "analysis_id": analysis_id,
        "notice": notice or "",
    }


# ------------------------------------------------------------- AI doubt assistant

_TUTOR_PROMPT = """You are a patient subject tutor for a college student.

Subject and topic in focus: %(context)s

Student question: %(question)s

Answer in at most 150 words:
- Start with a one-line direct answer.
- Then explain the reasoning in numbered steps.
- Use one short concrete example if it helps.
- Stay strictly inside the given subject and topic; say so if the question is
  outside that scope.
"""

#: Words ignored while matching an offline question against stored material.
_STOPWORDS = frozenset(
    ("what", "which", "with", "that", "this", "then", "than", "does", "doing", "have",
     "from", "when", "where", "your", "yours", "them", "they", "there", "these",
     "those", "would", "could", "should", "about", "into", "more", "most", "some",
     "very", "just", "also", "because", "explain", "please", "help", "work", "works")
)


def _keywords(text):
    """Lower-case content words of a question, longest first."""
    words = set()
    for raw in (text or "").replace("?", " ").replace(",", " ").split():
        word = raw.strip(" .,:;!?()[]\"'").lower()
        if len(word) >= 4 and word not in _STOPWORDS:
            words.add(word)
    return sorted(words, key=len, reverse=True)


def _best_offline_match(keywords, subject_context):
    """Find the stored question that shares the most words with the doubt."""
    context = (subject_context or "").strip().lower()
    best = None
    best_score = 0

    for quiz in db.list_quizzes():
        if context and context not in quiz["subject_name"].lower() \
                and quiz["subject_name"].lower() not in context:
            continue
        for row in db.list_questions(quiz["id"]):
            haystack = " ".join(
                [row["text"], row.get("explanation") or "", " ".join(row["options"])]
            ).lower()
            score = sum(1 for word in keywords if word in haystack)
            if score > best_score:
                best_score = score
                best = {
                    "text": row["text"],
                    "options": row["options"],
                    "correct_index": row["correct_index"],
                    "explanation": row.get("explanation"),
                    "topic": quiz["topic_name"],
                }
    return best


def _offline_tutor_answer(question, subject_context):
    """Search the stored course material for an answer, used when Ollama is off."""
    keywords = _keywords(question)
    match = _best_offline_match(keywords, subject_context) if keywords else None

    parts = []
    if match:
        parts.append("Direct answer: %s" % (match["explanation"] or match["text"]))
        parts.append('Closest question in your course material: "%s"' % match["text"])
        parts.append("Correct option there: %s" % match["options"][match["correct_index"]])
    else:
        parts.append(
            "No stored question matched that wording, so work through it like this."
        )
        parts.append(
            "1. Write down what is given and what is asked. "
            "2. Name the rule that links the two. "
            "3. Apply the rule one step at a time and check each step."
        )
    parts.append("Study tip: %s" % quiz_bank.get_tip(match["topic"] if match else ""))
    return "\n\n".join(parts)


def ask_ai_tutor(question, subject_context, model=DEFAULT_MODEL):
    """Answer a student's doubt step by step, grounded in the chosen subject.

    Returns a dict::

        {"answer": str, "source": str, "online": bool, "model": str, "notice": str}
    """
    question = (question or "").strip()
    subject_context = (subject_context or "").strip()
    if not question:
        return {
            "answer": "Please type your question first.",
            "source": LOCAL_SOURCE,
            "online": False,
            "model": model,
            "notice": "",
        }

    is_online, models = check_ollama_status()
    used_model = model
    answer = ""
    notice = None

    if not is_online:
        notice = _offline_notice("the doubt assistant")
    else:
        used_model = model if model in models else recommend_model(models)
        answer = (
            _generate(
                _TUTOR_PROMPT
                % {"context": subject_context or "the general syllabus", "question": question},
                used_model,
            )
            or ""
        ).strip()
        if not answer:
            notice = (
                "Ollama answered but no explanation came back, so the built-in "
                "course-material search was used instead."
            )

    source = AI_SOURCE if answer else LOCAL_SOURCE
    if not answer:
        answer = _offline_tutor_answer(question, subject_context)

    if notice:
        st.warning(notice)

    return {
        "answer": answer,
        "source": source,
        "online": is_online,
        "model": used_model,
        "notice": notice or "",
    }
