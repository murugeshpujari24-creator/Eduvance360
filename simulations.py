"""Interactive Concept Lab - parameter-driven concept simulations.

Four simulations live here, one per subject area, and each one is driven only by
the widgets on screen (no data is invented and nothing is written to SQLite):

    Physics            Projectile motion from an initial velocity, a launch angle
                       and gravity - real trajectory, maximum height and range.
    Data Structures    Bubble Sort against Binary Search on the same array, with
                       a step slider and a live comparison count.
    Mathematics        A curve f(x) with its live tangent line and the slope
                       f'(x) evaluated at the chosen x.
    Database Systems   A Venn diagram plus a real SQL join (INNER / LEFT / RIGHT)
                       executed against sample student and course tables.

Every chart is built with ``plotly.graph_objects`` from plain Python lists, so
the module never depends on pandas.
"""

import math
import random
import sqlite3

import plotly.graph_objects as go
import streamlit as st

import styles
import ui

#: Lab titles, in the order they are offered inside the student portal.
LABS = (
    "Physics: Projectile Motion",
    "Data Structures: Sorting & Search",
    "Mathematics: Derivative Explorer",
    "Database Systems: SQL Joins",
)

# --------------------------------------------------------------- shared pieces

CURVE = "#2563EB"
CURVE_2 = "#1D4ED8"
ACCENT = "#D97706"
MUTED_BAR = "#94A3B8"
BG = "#FFFFFF"
INK = "#0F172A"
GRID = "#EDF1F7"


def _layout(title=None, height=340, legend=False):
    """One shared Plotly layout so every lab looks like the rest of the app."""
    return dict(
        title=dict(text=title, font=dict(size=15, color=INK)) if title else None,
        height=height,
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(family="Segoe UI", color=INK, size=12),
        showlegend=legend,
        legend=dict(orientation="h", y=-0.18) if legend else None,
    )


def _show(figure):
    st.plotly_chart(figure, width="stretch")


# ---------------------------------------------------------------------- physics

def kinematics_lab():
    """Projectile motion: sliders for velocity, angle and gravity."""
    st.markdown("#### Projectile Motion (Kinematics)")
    st.caption(
        "Move the sliders and watch the real trajectory, the maximum height and the "
        "horizontal range change immediately."
    )

    velocity_col, angle_col, gravity_col = st.columns(3)
    with velocity_col:
        velocity = st.slider(
            "Initial velocity v₀ (m/s)", 5.0, 60.0, 25.0, 0.5, key="sim_kin_velocity"
        )
    with angle_col:
        angle = st.slider("Launch angle θ (°)", 5, 85, 45, 1, key="sim_kin_angle")
    with gravity_col:
        gravity = st.slider(
            "Gravity g (m/s²)", 1.0, 25.0, 9.81, 0.01, key="sim_kin_gravity"
        )

    theta = math.radians(angle)
    vx = velocity * math.cos(theta)
    vy = velocity * math.sin(theta)

    flight_time = (2 * vy) / gravity
    apex_time = vy / gravity
    max_height = (vy ** 2) / (2 * gravity)
    total_range = vx * flight_time

    samples = 60
    times = [flight_time * index / samples for index in range(samples + 1)]
    xs = [vx * moment for moment in times]
    ys = [vy * moment - 0.5 * gravity * moment ** 2 for moment in times]

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines",
            name="Trajectory",
            line=dict(color=CURVE, width=3),
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.10)",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[vx * apex_time],
            y=[max_height],
            mode="markers+text",
            name="Highest point",
            marker=dict(color=ACCENT, size=12, symbol="diamond"),
            text=["apex"],
            textposition="top center",
        )
    )
    layout = _layout("Trajectory of the projectile", height=380, legend=True)
    layout["xaxis"] = dict(title="Horizontal distance (m)", gridcolor=GRID)
    layout["yaxis"] = dict(title="Height (m)", gridcolor=GRID)
    figure.update_layout(**layout)
    _show(figure)

    ui.metric_row(
        [
            {"label": "Range", "value": "%.1f m" % total_range, "note": "horizontal distance"},
            {"label": "Maximum height", "value": "%.1f m" % max_height, "note": "at the apex"},
            {"label": "Flight time", "value": "%.2f s" % flight_time, "note": "up and back down"},
            {"label": "Horizontal speed", "value": "%.1f m/s" % vx, "note": "stays constant"},
        ]
    )

    st.caption(
        "Formulas used: range = v₀²·sin(2θ)/g, maximum height = (v₀·sinθ)²/(2g), "
        "flight time = 2·v₀·sinθ/g. Horizontal speed never changes because gravity "
        "only pulls the projectile downwards."
    )


# -------------------------------------------------------------- data structures

def _sample_array(size):
    """A stable pseudo-random array so the picture does not jump between reruns."""
    generator = random.Random(size * 7 + 3)
    return [generator.randint(5, 99) for _ in range(size)]


def _bubble_steps(values):
    """Every comparison of a bubble sort, recorded as a snapshot for the slider."""
    array = list(values)
    steps = [
        {
            "array": list(array),
            "compare": None,
            "swap": False,
            "comparisons": 0,
            "swaps": 0,
            "note": "Start: nothing has been compared yet.",
        }
    ]
    comparisons = 0
    swaps = 0
    size = len(array)
    for pass_index in range(size - 1):
        swapped = False
        for position in range(size - 1 - pass_index):
            comparisons += 1
            will_swap = array[position] > array[position + 1]
            steps.append(
                {
                    "array": list(array),
                    "compare": (position, position + 1),
                    "swap": will_swap,
                    "comparisons": comparisons,
                    "swaps": swaps,
                    "note": "Compare %d and %d: %s."
                    % (
                        array[position],
                        array[position + 1],
                        "swap them" if will_swap else "already in order",
                    ),
                }
            )
            if will_swap:
                array[position], array[position + 1] = array[position + 1], array[position]
                swaps += 1
                swapped = True
        if not swapped:
            break

    steps.append(
        {
            "array": list(array),
            "compare": None,
            "swap": False,
            "comparisons": comparisons,
            "swaps": swaps,
            "note": "Done: the array is fully sorted.",
        }
    )
    return steps


def _binary_steps(values, target):
    """Every probe of a binary search on the sorted array."""
    array = sorted(values)
    low, high = 0, len(array) - 1
    comparisons = 0
    steps = []
    while low <= high:
        middle = (low + high) // 2
        comparisons += 1
        found = array[middle] == target
        steps.append(
            {
                "array": array,
                "low": low,
                "high": high,
                "middle": middle,
                "comparisons": comparisons,
                "found": found,
                "note": "Probe %d: check the middle value %d."
                % (comparisons, array[middle]),
            }
        )
        if found:
            break
        if array[middle] < target:
            low = middle + 1
        else:
            high = middle - 1

    if steps and not steps[-1]["found"]:
        steps[-1]["note"] += " The value is not in the array - the search stops."
    return steps


def _array_bar_chart(values, colours, title):
    figure = go.Figure(
        go.Bar(
            x=list(range(1, len(values) + 1)),
            y=values,
            marker_color=colours,
            text=values,
            textposition="outside",
            cliponaxis=False,
        )
    )
    layout = _layout(title, height=320)
    layout["xaxis"] = dict(title="Array position", gridcolor=GRID)
    layout["yaxis"] = dict(title="Value", gridcolor=GRID)
    figure.update_layout(**layout)
    return figure


def sorting_lab():
    """Bubble sort and binary search side by side, one step at a time."""
    st.markdown("#### Sorting & Search Visualizer")
    st.caption(
        "Bubble Sort repeatedly compares neighbours; Binary Search halves a sorted "
        "array on every probe. Step through both and compare the effort."
    )

    controls = st.columns(3)
    with controls[0]:
        size = st.slider("Array size", 5, 12, 8, key="sim_sort_size")
    with controls[1]:
        target = st.slider("Value to find", 5, 99, 42, key="sim_sort_target")
    with controls[2]:
        st.caption("Array is rebuilt to a fixed pattern for the chosen size, so the picture is repeatable.")

    values = _sample_array(size)
    bubble = _bubble_steps(values)
    binary = _binary_steps(values, target)

    step_count = max(len(bubble), len(binary))
    step = st.slider(
        "Step", 0, step_count - 1, 0, key="sim_sort_step",
        help="Both panels advance together; whichever finishes first stays on its last step.",
    )

    bubble_step = bubble[min(step, len(bubble) - 1)]
    binary_step = binary[min(step, len(binary) - 1)]

    bubble_colours = []
    for position in range(len(bubble_step["array"])):
        if bubble_step["compare"] and position in bubble_step["compare"]:
            bubble_colours.append(ACCENT if bubble_step["swap"] else CURVE)
        else:
            bubble_colours.append(MUTED_BAR)

    binary_colours = []
    for position in range(len(binary_step["array"])):
        if position == binary_step["middle"]:
            binary_colours.append(ACCENT)
        elif binary_step["low"] <= position <= binary_step["high"]:
            binary_colours.append(CURVE)
        else:
            binary_colours.append(MUTED_BAR)

    left, right = st.columns(2)
    with left:
        _show(_array_bar_chart(bubble_step["array"], bubble_colours, "Bubble Sort"))
        st.caption(bubble_step["note"])
        st.metric("Comparisons so far", bubble_step["comparisons"])
        st.metric("Swaps so far", bubble_step["swaps"])
    with right:
        _show(_array_bar_chart(binary_step["array"], binary_colours, "Binary Search (sorted copy)"))
        st.caption(binary_step["note"])
        st.metric("Comparisons so far", binary_step["comparisons"])

    bubble_total = bubble[-1]["comparisons"]
    binary_total = binary[-1]["comparisons"]
    speed_up = (bubble_total / binary_total) if binary_total else 0.0
    ui.metric_row(
        [
            {"label": "Bubble Sort comparisons", "value": bubble_total, "note": "worst case O(n²)"},
            {"label": "Binary Search comparisons", "value": binary_total, "note": "O(log n) on a sorted array"},
            {
                "label": "Difference",
                "value": "%.1f×" % speed_up,
                "note": "how many times fewer probes",
            },
            {
                "label": "Search result",
                "value": "Found" if binary and binary[-1]["found"] else "Not present",
                "note": "value %d" % target,
            },
        ]
    )
    st.caption(
        "Bubble Sort has to touch neighbours over and over (O(n²)), while Binary "
        "Search throws away half of a sorted array on every probe (O(log n))."
    )


# ------------------------------------------------------------------ mathematics

def _derivative(function, x):
    """Central-difference derivative, used when no analytic form is given."""
    step = 1e-5
    return (function(x + step) - function(x - step)) / (2 * step)


def _function(first, derivative_first=None):
    """Return ``(f, f')`` where f' falls back to a numerical derivative."""
    if derivative_first is not None:
        return first, derivative_first
    return first, lambda x: _derivative(first, x)


FUNCTIONS = {
    "f(x) = x²": _function(lambda x: x ** 2, lambda x: 2 * x),
    "f(x) = x³ - 3x": _function(lambda x: x ** 3 - 3 * x, lambda x: 3 * x ** 2 - 3),
    "f(x) = sin x": _function(math.sin, math.cos),
    "f(x) = cos x": _function(math.cos, lambda x: -math.sin(x)),
    "f(x) = eˣ": _function(math.exp, math.exp),
    "f(x) = ln(1 + x²)": _function(lambda x: math.log(1 + x ** 2), lambda x: (2 * x) / (1 + x ** 2)),
}

#: The window every function is drawn in. Kept wide enough to see the shape and
#: narrow enough that eˣ does not run off the top of the chart.
DOMAIN = (-3.0, 3.0)


def _tangent_text(slope, x0, y0):
    """A tidy y = mx + c for the tangent line, with the sign handled."""
    intercept = y0 - slope * x0
    if abs(intercept) < 1e-9:
        return "y = %.3f·x" % slope
    return "y = %.3f·x %s %.3f" % (slope, "+" if intercept >= 0 else "-", abs(intercept))


def calculus_lab():
    """A curve, its live tangent line and the slope f'(x) at the chosen x."""
    st.markdown("#### Calculus Derivative Explorer")
    st.caption(
        "Pick a function, then slide x: the tangent line touches the curve at that "
        "point and its gradient is exactly f'(x)."
    )

    pick_col, x_col = st.columns([1, 2])
    with pick_col:
        name = st.selectbox("Function", list(FUNCTIONS), key="sim_calc_function")
    with x_col:
        x0 = st.slider("Point x₀", DOMAIN[0] + 0.1, DOMAIN[1] - 0.1, 0.0, 0.1, key="sim_calc_x")

    function, derivative = FUNCTIONS[name]
    y0 = function(x0)
    slope = derivative(x0)

    samples = 160
    xs = [DOMAIN[0] + (DOMAIN[1] - DOMAIN[0]) * index / samples for index in range(samples + 1)]
    ys = [function(value) for value in xs]

    tangent_xs = [DOMAIN[0], DOMAIN[1]]
    tangent_ys = [y0 + slope * (value - x0) for value in tangent_xs]

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(x=xs, y=ys, mode="lines", name="f(x)", line=dict(color=CURVE, width=3))
    )
    figure.add_trace(
        go.Scatter(
            x=tangent_xs,
            y=tangent_ys,
            mode="lines",
            name="Tangent at x₀",
            line=dict(color=ACCENT, width=2, dash="dash"),
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[x0],
            y=[y0],
            mode="markers",
            name="Point of tangency",
            marker=dict(color=CURVE_2, size=12),
        )
    )
    layout = _layout("Curve and tangent line", height=400, legend=True)
    layout["xaxis"] = dict(title="x", gridcolor=GRID, zeroline=True, zerolinecolor="#CBD5E1")
    layout["yaxis"] = dict(title="y", gridcolor=GRID, zeroline=True, zerolinecolor="#CBD5E1")
    figure.update_layout(**layout)
    _show(figure)

    ui.metric_row(
        [
            {"label": "f(x₀)", "value": "%.3f" % y0, "note": "height of the curve"},
            {"label": "f′(x₀)", "value": "%.3f" % slope, "note": "gradient at that point"},
            {"label": "Tangent line", "value": _tangent_text(slope, x0, y0), "note": "touches at x₀"},
            {
                "label": "Interpretation",
                "value": "Increasing" if slope > 0.001 else ("Decreasing" if slope < -0.001 else "Flat"),
                "note": "sign of the derivative",
            },
        ]
    )
    st.caption(
        "The derivative is the gradient of the tangent line: f'(x₀) = "
        "lim(h→0) [f(x₀+h) − f(x₀)] / h. Where f'(x) is zero the curve is flat - "
        "that is where a maximum or a minimum sits."
    )


# -------------------------------------------------- database systems: SQL joins

STUDENT_ROWS = (
    # student_id, student_name, course_id (NULL = not enrolled on anything)
    (1, "Rohan", 101),
    (2, "Aisha", 102),
    (3, "Karan", 103),
    (4, "Meera", None),
)

COURSE_ROWS = (
    # course_id, course_name
    (101, "Python Programming"),
    (102, "Database Systems"),
    (103, "Data Structures"),
    (104, "English"),
)

#: The three join types offered, with the SQL that is actually executed. A RIGHT
#: JOIN is written as the equivalent LEFT JOIN so the demo also runs on SQLite
#: builds that predate RIGHT JOIN support - the result is identical.
JOINS = ("INNER", "LEFT", "RIGHT")


def _join_sql(join_type):
    if join_type == "INNER":
        return (
            "SELECT s.student_id, s.student_name, c.course_id, c.course_name\n"
            "FROM students s\n"
            "INNER JOIN courses c ON s.course_id = c.course_id;"
        )
    if join_type == "LEFT":
        return (
            "SELECT s.student_id, s.student_name, c.course_id, c.course_name\n"
            "FROM students s\n"
            "LEFT JOIN courses c ON s.course_id = c.course_id;"
        )
    return (
        "-- RIGHT JOIN, written as the equivalent LEFT JOIN so it runs on every\n"
        "-- SQLite build; the rows returned are exactly those of a RIGHT JOIN.\n"
        "SELECT s.student_id, s.student_name, c.course_id, c.course_name\n"
        "FROM courses c\n"
        "LEFT JOIN students s ON s.course_id = c.course_id;"
    )


def _run_join(join_type):
    """Execute the join for real against an in-memory SQLite database."""
    if join_type == "INNER":
        query = (
            "SELECT s.student_id, s.student_name, c.course_id, c.course_name "
            "FROM students s INNER JOIN courses c ON s.course_id = c.course_id "
            "ORDER BY s.student_id"
        )
    elif join_type == "LEFT":
        query = (
            "SELECT s.student_id, s.student_name, c.course_id, c.course_name "
            "FROM students s LEFT JOIN courses c ON s.course_id = c.course_id "
            "ORDER BY s.student_id"
        )
    else:
        query = (
            "SELECT s.student_id, s.student_name, c.course_id, c.course_name "
            "FROM courses c LEFT JOIN students s ON s.course_id = c.course_id "
            "ORDER BY c.course_id"
        )

    connection = sqlite3.connect(":memory:")
    try:
        connection.execute(
            "CREATE TABLE students (student_id INTEGER, student_name TEXT, course_id INTEGER)"
        )
        connection.execute(
            "CREATE TABLE courses (course_id INTEGER, course_name TEXT)"
        )
        connection.executemany("INSERT INTO students VALUES (?, ?, ?)", STUDENT_ROWS)
        connection.executemany("INSERT INTO courses VALUES (?, ?)", COURSE_ROWS)
        rows = connection.execute(query).fetchall()
    finally:
        connection.close()
    return rows


def _circle(cx, cy, radius, samples=120):
    xs = [cx + radius * math.cos(2 * math.pi * index / samples) for index in range(samples + 1)]
    ys = [cy + radius * math.sin(2 * math.pi * index / samples) for index in range(samples + 1)]
    return xs, ys


def _ellipse(cx, cy, semi_x, semi_y, samples=120):
    xs = [cx + semi_x * math.cos(2 * math.pi * index / samples) for index in range(samples + 1)]
    ys = [cy + semi_y * math.sin(2 * math.pi * index / samples) for index in range(samples + 1)]
    return xs, ys


def _venn(join_type, matched):
    """Two overlapping circles with the rows the chosen join keeps highlighted."""
    figure = go.Figure()
    radius = 1.0
    offset = 0.6

    left_x, left_y = _circle(-offset, 0, radius)
    right_x, right_y = _circle(offset, 0, radius)
    figure.add_trace(
        go.Scatter(
            x=left_x, y=left_y, mode="lines", name="students",
            line=dict(color=CURVE, width=2), fill="toself",
            fillcolor="rgba(37, 99, 235, 0.16)",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=right_x, y=right_y, mode="lines", name="courses",
            line=dict(color="#16A34A", width=2), fill="toself",
            fillcolor="rgba(22, 163, 74, 0.16)",
        )
    )

    # The lens where the two circles overlap: width 2·(r − d), height 2·√(r² − d²).
    if join_type == "INNER":
        highlight_x, highlight_y = _ellipse(0, 0, radius - offset, math.sqrt(radius ** 2 - offset ** 2))
    elif join_type == "LEFT":
        highlight_x, highlight_y = _circle(-offset, 0, radius * 0.94)
    else:
        highlight_x, highlight_y = _circle(offset, 0, radius * 0.94)

    figure.add_trace(
        go.Scatter(
            x=highlight_x, y=highlight_y, mode="lines", name="rows kept",
            line=dict(color=ACCENT, width=3), fill="toself",
            fillcolor="rgba(217, 119, 6, 0.28)",
        )
    )

    layout = _layout("Which rows survive the join", height=360, legend=True)
    layout["xaxis"] = dict(visible=False, range=[-2.1, 2.1], scaleanchor="y")
    layout["yaxis"] = dict(visible=False, range=[-1.5, 1.5])
    figure.update_layout(**layout)
    _show(figure)
    st.caption(
        "students (%d rows) · courses (%d rows) · highlighted area = the %d row(s) the %s JOIN returns."
        % (len(STUDENT_ROWS), len(COURSE_ROWS), matched, join_type)
    )


def sql_join_lab():
    """Venn diagram plus a live INNER / LEFT / RIGHT join on sample tables."""
    st.markdown("#### Interactive SQL Join Visualizer")
    st.caption(
        "Two sample tables are created in memory and joined for real, so the table "
        "below is the actual query result - not a drawing of one."
    )

    join_col, info_col = st.columns([1, 2])
    with join_col:
        join_type = st.radio("Join type", JOINS, key="sim_sql_join", horizontal=False)
    with info_col:
        explanation = {
            "INNER": "INNER JOIN keeps only the rows that match in BOTH tables, so students without a course disappear.",
            "LEFT": "LEFT JOIN keeps EVERY student, filling the course columns with NULL for anyone not enrolled.",
            "RIGHT": "RIGHT JOIN keeps EVERY course, so a course with no enrolled student still appears (with NULL student).",
        }[join_type]
        st.markdown(styles.status_pill("%s JOIN" % join_type, "demo"), unsafe_allow_html=True)
        st.caption(explanation)

    rows = _run_join(join_type)
    _venn(join_type, len(rows))

    left_col, right_col = st.columns(2)
    with left_col:
        st.markdown("**students**")
        ui.table(
            ["student_id", "student_name", "course_id"],
            [[row[0], row[1], row[2] if row[2] is not None else "NULL"] for row in STUDENT_ROWS],
        )
    with right_col:
        st.markdown("**courses**")
        ui.table(
            ["course_id", "course_name"],
            [[row[0], row[1]] for row in COURSE_ROWS],
        )

    st.markdown("**SQL executed**")
    st.code(_join_sql(join_type), language="sql")

    ui.metric_row(
        [
            {"label": "Rows returned", "value": len(rows), "note": "%s JOIN" % join_type},
            {"label": "students", "value": len(STUDENT_ROWS), "note": "left table"},
            {"label": "courses", "value": len(COURSE_ROWS), "note": "right table"},
        ]
    )

    st.markdown("**Live result of the join**")
    ui.table(
        ["student_id", "student_name", "course_id", "course_name"],
        [
            [row[0], row[1], row[2] if row[2] is not None else "NULL", row[3] if row[3] is not None else "NULL"]
            for row in rows
        ],
        empty_message="This join returned no rows.",
    )


# -------------------------------------------------------------------- dispatch

_LAB_RENDERERS = {
    LABS[0]: kinematics_lab,
    LABS[1]: sorting_lab,
    LABS[2]: calculus_lab,
    LABS[3]: sql_join_lab,
}


def render():
    """The 'Interactive Concept Lab' page of the Student Portal."""
    st.markdown("### Interactive Concept Lab")
    st.caption(
        "Hands-on simulations for the concepts behind your quizzes. Every number on "
        "screen comes from the formulas you enter - nothing is hard-coded."
    )

    choice = st.selectbox("Choose a simulation", LABS, key="sim_lab_choice")
    st.markdown("---")
    _LAB_RENDERERS[choice]()
    st.caption(
        "These simulations are visual helpers only; they do not write to your "
        "records or affect your gap analysis."
    )
