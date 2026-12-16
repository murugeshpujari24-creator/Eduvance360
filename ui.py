"""Presentation helpers: navy/white theme, reusable cards and Plotly charts.

Plotly is used through ``plotly.graph_objects`` with plain Python lists, so the
module never depends on pandas (which is unavailable on this machine because a
Windows Application Control policy blocks its native library).
"""

import streamlit as st
import plotly.graph_objects as go

from i18n import t

NAVY = "#0B2447"
NAVY_2 = "#19376D"
BLUE = "#3E7CB1"
LIGHT_BLUE = "#A5D7E8"
WHITE = "#FFFFFF"
GREEN = "#2E9E5B"
YELLOW = "#E0A800"
RED = "#D64545"
GREY = "#64748B"

FEEDBACK_COLORS = {"green": GREEN, "yellow": YELLOW, "red": RED}
LEVEL_COLORS = {"Strong": GREEN, "Developing": YELLOW, "Weak": RED}

_CSS = """
<style>
    .stApp { background: #F5F7FB; }
    h1, h2, h3, h4 { color: %(navy)s; font-family: 'Segoe UI', sans-serif; }
    .stApp, .stApp p, .stApp label, .stApp span { font-family: 'Segoe UI', sans-serif; }

    [data-testid="stSidebar"] {
        background: %(navy)s;
    }
    [data-testid="stSidebar"] * { color: #E8EEF7 !important; }
    [data-testid="stSidebar"] .stRadio label, [data-testid="stSidebar"] label {
        color: #E8EEF7 !important;
    }

    .sgf-header {
        background: linear-gradient(120deg, %(navy)s 0%%, %(navy2)s 55%%, %(blue)s 100%%);
        border-radius: 14px;
        padding: 22px 26px;
        color: #FFFFFF;
        margin-bottom: 18px;
    }
    .sgf-header h1 { color: #FFFFFF; margin: 0; font-size: 26px; }
    .sgf-header p { color: %(lightblue)s; margin: 6px 0 0 0; font-size: 14px; }

    .sgf-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid %(blue)s;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 1px 3px rgba(11, 36, 71, 0.08);
        height: 100%%;
    }
    .sgf-card-label { color: %(grey)s; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
    .sgf-card-value { color: %(navy)s; font-size: 26px; font-weight: 700; line-height: 1.25; }
    .sgf-card-note { color: %(grey)s; font-size: 12px; }

    .sgf-panel {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
        padding: 16px 18px; box-shadow: 0 1px 3px rgba(11, 36, 71, 0.06);
    }

    .sgf-badge {
        display: inline-block; padding: 2px 10px; border-radius: 999px;
        font-size: 12px; font-weight: 600; color: #FFFFFF;
    }
    .sgf-note {
        background: #FFF7E6; border: 1px solid #F1D08A; border-radius: 10px;
        padding: 10px 14px; color: #6B4E00; font-size: 13px;
    }
    .sgf-iot {
        background: #EEF4FB; border: 1px dashed %(blue)s; border-radius: 10px;
        padding: 10px 14px; color: %(navy2)s; font-size: 13px;
    }
</style>
""" % {
    "navy": NAVY,
    "navy2": NAVY_2,
    "blue": BLUE,
    "lightblue": LIGHT_BLUE,
    "grey": GREY,
}


def inject_theme():
    """Apply the custom CSS once per rerun."""
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title, subtitle=None):
    subtitle_html = "<p>%s</p>" % subtitle if subtitle else ""
    st.markdown(
        '<div class="sgf-header"><h1>%s</h1>%s</div>' % (title, subtitle_html),
        unsafe_allow_html=True,
    )


def metric_card(label, value, note=None):
    note_html = '<div class="sgf-card-note">%s</div>' % note if note else ""
    st.markdown(
        '<div class="sgf-card"><div class="sgf-card-label">%s</div>'
        '<div class="sgf-card-value">%s</div>%s</div>' % (label, value, note_html),
        unsafe_allow_html=True,
    )


def metric_row(items, per_row=4):
    """items: list of dicts with keys label, value, note (note optional)."""
    if not items:
        return
    for start in range(0, len(items), per_row):
        chunk = items[start:start + per_row]
        columns = st.columns(len(chunk))
        for column, item in zip(columns, chunk):
            with column:
                metric_card(item.get("label", ""), item.get("value", ""), item.get("note"))


def badge(text, colour):
    return '<span class="sgf-badge" style="background:%s">%s</span>' % (colour, text)


def level_badge(level):
    return badge(level, LEVEL_COLORS.get(level, GREY))


def feedback_badge(status):
    return badge(t(status), FEEDBACK_COLORS.get(status, GREY))


def demo_notice():
    st.markdown('<div class="sgf-note">%s</div>' % t("demo_notice"), unsafe_allow_html=True)


def iot_notice():
    st.markdown('<div class="sgf-iot">%s</div>' % t("iot_note"), unsafe_allow_html=True)


def empty_state(message=None):
    st.info(message or t("no_data"))


def table(headers, rows, empty_message=None):
    """Render a simple markdown table. ``rows`` is a list of lists."""
    if not rows:
        empty_state(empty_message)
        return
    header_line = "| " + " | ".join(str(h) for h in headers) + " |"
    divider = "| " + " | ".join("---" for _ in headers) + " |"
    body = [
        "| " + " | ".join("" if cell is None else str(cell) for cell in row) + " |"
        for row in rows
    ]
    st.markdown("\n".join([header_line, divider, *body]))


# ------------------------------------------------------------------------ charts

def _base_layout(title=None, height=320):
    return dict(
        title=dict(text=title, font=dict(size=15, color=NAVY)) if title else None,
        height=height,
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        font=dict(family="Segoe UI", color=NAVY, size=12),
        showlegend=False,
    )


def bar_chart(labels, values, title=None, colours=None, percent=False, height=320):
    figure = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=colours or BLUE,
            text=[("%d%%" % round(v * 100) if percent else v) for v in values],
            textposition="outside",
            cliponaxis=False,
        )
    )
    layout = _base_layout(title, height)
    layout["yaxis"] = dict(
        range=[0, 1] if percent else None,
        tickformat=".0%" if percent else None,
        gridcolor="#EDF1F7",
    )
    figure.update_layout(**layout)
    st.plotly_chart(figure, width="stretch")


def donut_chart(labels, values, colours=None, title=None, height=320):
    figure = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.55,
            marker=dict(colors=colours or [GREEN, YELLOW, RED]),
        )
    )
    layout = _base_layout(title, height)
    layout["showlegend"] = True
    layout["legend"] = dict(orientation="h", y=-0.1)
    figure.update_layout(**layout)
    st.plotly_chart(figure, width="stretch")


def line_chart(x, y, title=None, colour=BLUE, y_label=None, percent=False, height=320):
    figure = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            mode="lines+markers",
            line=dict(color=colour, width=3),
            marker=dict(size=8, color=colour),
        )
    )
    layout = _base_layout(title, height)
    layout["xaxis"] = dict(gridcolor="#EDF1F7")
    layout["yaxis"] = dict(
        gridcolor="#EDF1F7",
        range=[0, 1] if percent else None,
        tickformat=".0%" if percent else None,
        title=y_label,
    )
    figure.update_layout(**layout)
    st.plotly_chart(figure, width="stretch")


def horizontal_bar(labels, values, title=None, colours=None, percent=True, height=None):
    height = height or max(240, 34 * max(len(labels), 1) + 90)
    figure = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=colours or BLUE,
            text=[("%d%%" % round(v * 100) if percent else v) for v in values],
            textposition="outside",
            cliponaxis=False,
        )
    )
    layout = _base_layout(title, height)
    layout["xaxis"] = dict(
        range=[0, 1] if percent else None,
        tickformat=".0%" if percent else None,
        gridcolor="#EDF1F7",
    )
    layout["yaxis"] = dict(gridcolor="#EDF1F7", autorange="reversed")
    figure.update_layout(**layout)
    st.plotly_chart(figure, width="stretch")
