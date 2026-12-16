"""Static content for AI Study Gap Finder: quiz questions and study guidance.

QUESTION_BANK maps subject -> topic -> list of questions.
Each question has a text, a list of options, and the index of the correct option.

STUDY_TIPS maps a topic to a short recommendation shown when a student is
weak in that topic.
"""

QUESTION_BANK = {
    "Python": {
        "Variables": [
            {
                "question": "Which symbol assigns a value to a variable in Python?",
                "options": ["=", "==", "=>", ":="],
                "answer": 0,
            },
            {
                "question": "What is the result type of 5 / 2 in Python 3?",
                "options": ["int (2)", "float (2.5)", "string", "error"],
                "answer": 1,
            },
        ],
        "Loops": [
            {
                "question": "Which loop repeats while a condition stays true?",
                "options": ["for", "while", "repeat", "loop"],
                "answer": 1,
            },
            {
                "question": "How many times does range(3) iterate?",
                "options": ["2", "3", "4", "0"],
                "answer": 1,
            },
        ],
        "Functions": [
            {
                "question": "Which keyword defines a function in Python?",
                "options": ["func", "def", "function", "define"],
                "answer": 1,
            },
            {
                "question": "What does a function return if it has no return statement?",
                "options": ["0", "None", "empty string", "error"],
                "answer": 1,
            },
        ],
    },
    "Mathematics": {
        "Algebra": [
            {
                "question": "Solve for x: 2x + 3 = 11",
                "options": ["4", "5", "6", "7"],
                "answer": 0,
            },
            {
                "question": "Expand (x + 2)(x + 3)",
                "options": ["x^2 + 5x + 6", "x^2 + 6x + 5", "x^2 + 5x + 5", "x^2 + 6x + 6"],
                "answer": 0,
            },
        ],
        "Geometry": [
            {
                "question": "What is the sum of angles in a triangle?",
                "options": ["90 degrees", "180 degrees", "270 degrees", "360 degrees"],
                "answer": 1,
            },
            {
                "question": "The area of a circle is:",
                "options": ["2 * pi * r", "pi * r^2", "pi * d", "r^2"],
                "answer": 1,
            },
        ],
    },
    "Java": {
        "Data Types": [
            {
                "question": "Which Java type stores a whole number?",
                "options": ["int", "String", "boolean", "char"],
                "answer": 0,
            },
            {
                "question": "How many bytes does a Java int use?",
                "options": ["1", "2", "4", "8"],
                "answer": 2,
            },
        ],
        "Methods": [
            {
                "question": "Which keyword sends a value back from a method?",
                "options": ["break", "return", "exit", "throw"],
                "answer": 1,
            },
            {
                "question": "Which is the correct Java entry point signature?",
                "options": [
                    "public void main()",
                    "public static void main(String[] args)",
                    "static main(String args)",
                    "void main(String[] args)",
                ],
                "answer": 1,
            },
        ],
    },
    "Computer Science": {
        "Algorithms": [
            {
                "question": "Which search works only on a sorted list?",
                "options": ["Linear search", "Binary search", "Depth-first search", "Random search"],
                "answer": 1,
            },
            {
                "question": "What is the time complexity of binary search?",
                "options": ["O(n)", "O(log n)", "O(n^2)", "O(1)"],
                "answer": 1,
            },
        ],
        "Data Structures": [
            {
                "question": "Which structure is Last In First Out (LIFO)?",
                "options": ["Queue", "Stack", "Array", "Tree"],
                "answer": 1,
            },
            {
                "question": "Which structure is First In First Out (FIFO)?",
                "options": ["Stack", "Queue", "Heap", "Graph"],
                "answer": 1,
            },
        ],
    },
}

STUDY_TIPS = {
    "Variables": "Revisit variable assignment and data types. Write 5 short programs that store and print different values.",
    "Loops": "Practise for and while loops. Trace how many times a loop body runs for small ranges.",
    "Functions": "Review defining functions, parameters, and return values. Refactor one long script into small functions.",
    "Algebra": "Revise solving linear equations and expanding brackets. Work through 10 step-by-step practice sums.",
    "Geometry": "Review angle rules and circle formulas. Draw each shape and label the formula you apply.",
    "Data Types": "Revise primitive types and their sizes. Write code that declares one value of each type.",
    "Methods": "Review method signatures, parameters, and return values. Rewrite two methods with correct types.",
    "Algorithms": "Study search and sort algorithms and their complexity. Implement binary search step by step.",
    "Data Structures": "Revise stacks and queues. Simulate push/pop and enqueue/dequeue on paper.",
}

DEFAULT_TIP = "Revisit the topic fundamentals, review your mistakes, and complete extra practice exercises."


def get_subjects():
    """Return the subjects that have quiz questions."""
    return list(QUESTION_BANK.keys())


def get_topics(subject):
    """Return the topics available for a subject."""
    if subject not in QUESTION_BANK:
        return []
    return list(QUESTION_BANK[subject].keys())


def get_tip(topic):
    """Return a study tip for a topic, falling back to a generic tip."""
    return STUDY_TIPS.get(topic, DEFAULT_TIP)
