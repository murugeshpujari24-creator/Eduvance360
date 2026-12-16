"""Production-grade EdTech SaaS theme for AI Study Gap Finder.

The theme is a single, self-contained stylesheet that is injected once per rerun
through :func:`apply_saas_theme`. The palette is deliberately restrained (soft
slate canvas, crisp white cards, one royal-blue accent) so the product reads as a
professional SaaS dashboard rather than a cartoonish demo.

Palette
-------
slate background ``#F4F6FA`` | card ``#FFFFFF`` | border ``#E2E8F0``
primary ``#2563EB``        | hero ``#EEF4FF`` | muted text ``#64748B``

The stylesheet also pins every label, paragraph and widget to a high-contrast
light palette, so the interface stays readable even when the operating system
is set to dark mode. ``.streamlit/config.toml`` forces the light base theme and
this file enforces the individual widget colours on top of it.
"""

import streamlit as st

# ------------------------------------------------------------------ palette
INK = "#0F172A"
SLATE_BG = "#F4F6FA"
CARD = "#FFFFFF"
BORDER = "#E2E8F0"
INPUT_BORDER = "#CBD5E1"
PRIMARY = "#2563EB"
PRIMARY_DARK = "#1D4ED8"
HERO = "#EEF4FF"
HERO_EDGE = "#DBEAFE"
MUTED = "#64748B"
GREEN = "#16A34A"
AMBER = "#D97706"
RED = "#DC2626"

_FONT = "'Segoe UI', 'Inter', system-ui, -apple-system, sans-serif"

_CSS = """
<style>
    /* ---------------------------------------------------------------- base */
    html, body, [class*="css"] { font-family: %(font)s; }
    .stApp { background: %(bg)s; }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { padding-top: 2.2rem; padding-bottom: 3rem; }
    h1, h2, h3, h4, h5, h6 { color: %(ink)s; font-family: %(font)s; letter-spacing: -0.01em; }
    a { color: %(primary)s; }

    /* ------------------------------------------- high-contrast light text */
    /* Deep navy-slate text on every light surface. Badges are excluded so
       their own white-on-colour label stays legible. */
    .stApp p, .stApp label, .stApp li, .stApp small,
    .stApp span:not([class*="badge"]) { color: %(ink)s; }
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label,
    [data-testid="stWidgetLabel"] span,
    [data-baseweb="radio"] label,
    [data-baseweb="radio"] span,
    [data-baseweb="radio"] div,
    [data-baseweb="checkbox"] label,
    [data-baseweb="checkbox"] span,
    [data-baseweb="select"] div,
    [data-baseweb="select"] span,
    [data-baseweb="menu"] li,
    [role="option"] {
        color: %(ink)s !important;
    }

    /* Badges keep their own colour even against the rules above. */
    .saas-badge.badge-high { color: #B91C1C !important; }
    .saas-badge.badge-med  { color: #B45309 !important; }
    .saas-badge.badge-low  { color: #15803D !important; }
    .saas-badge.badge-demo { color: #3730A3 !important; }

    /* ------------------------------------------------------------- sidebar */
    [data-testid="stSidebar"] {
        background: %(card)s;
        border-right: 1px solid %(border)s;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
    [data-testid="stSidebar"] label { color: %(ink)s; }
    [data-testid="stSidebar"] hr { border-color: %(border)s; }

    .saas-brand { display: flex; align-items: center; gap: 10px; padding: 2px 0 6px; }
    .saas-brand-mark {
        width: 34px; height: 34px; border-radius: 10px; background: %(primary)s;
        color: #FFFFFF; display: flex; align-items: center; justify-content: center;
        font-weight: 700; font-size: 15px; flex: 0 0 auto;
    }
    .saas-brand-name { font-weight: 700; color: %(ink)s; font-size: 15px; line-height: 1.15; }
    .saas-brand-tag { color: %(muted)s; font-size: 11px; }

    .saas-status-card {
        background: #F8FAFC; border: 1px solid %(border)s; border-radius: 12px;
        padding: 11px 13px;
    }
    .saas-status-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .saas-status-title {
        font-size: 11px; font-weight: 700; color: %(ink)s;
        text-transform: uppercase; letter-spacing: .05em;
    }
    .saas-status-text { font-size: 12px; color: %(muted)s; margin-top: 7px; line-height: 1.45; }
    .saas-dot {
        display: inline-block; width: 8px; height: 8px; border-radius: 50%%;
        background: %(amber)s; margin-right: 6px; vertical-align: middle;
    }

    /* ------------------------------------------------------------ hero band */
    .saas-hero {
        background: linear-gradient(135deg, %(hero)s 0%%, #E1ECFF 60%%, %(bg)s 100%%);
        border: 1px solid %(heroedge)s; border-radius: 14px;
        padding: 28px 32px; margin-bottom: 8px;
    }
    .saas-hero h1 { color: %(ink)s; font-size: 26px; margin: 0; font-weight: 700; }
    .saas-hero p { color: #475569; font-size: 14px; margin: 8px 0 0; max-width: 62ch; }

    /* ----------------------------------------------------------- card shell */
    .saas-card-marker { display: none; }
    div[data-testid="stVerticalBlockBorderWrapper"]:has(.saas-card-marker) {
        background: %(card)s;
        border: 1px solid %(border)s !important;
        border-radius: 14px !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        padding: 22px 24px 24px 24px;
    }
    .saas-card-title { color: %(ink)s; font-size: 19px; font-weight: 700; margin: 0; }
    .saas-card-sub { color: %(muted)s; font-size: 13px; margin: 5px 0 14px; }

    /* ------------------------------------------ centered authentication card */
    .saas-auth-head { text-align: center; padding: 4px 0 18px; }
    .saas-auth-mark {
        width: 54px; height: 54px; border-radius: 15px; background: %(primarydark)s;
        color: #FFFFFF; display: flex; align-items: center; justify-content: center;
        font-weight: 700; font-size: 20px; letter-spacing: .02em; margin: 0 auto 12px;
    }
    .saas-auth-name { color: %(ink)s; font-size: 23px; font-weight: 700; line-height: 1.2; }
    .saas-auth-sub { color: %(muted)s; font-size: 13.5px; margin: 7px auto 0; max-width: 40ch; }

    /* Segmented Sign In / Create Student Account tabs inside the card. */
    [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid %(border)s; }
    [data-baseweb="tab"] {
        color: %(muted)s !important; font-weight: 600; font-size: 14px; padding: 8px 10px;
    }
    [data-baseweb="tab"] span, [data-baseweb="tab"] p { color: inherit !important; }
    [data-baseweb="tab"]:hover { color: %(primarydark)s !important; }
    [data-baseweb="tab"][aria-selected="true"] { color: %(primarydark)s !important; }
    [data-baseweb="tab-highlight"] { background-color: %(primarydark)s !important; }
    [data-baseweb="tab-border"] { background-color: %(border)s !important; }

    /* Standalone HTML cards (hero aside, notices, status blocks). */
    .saas-card {
        background: %(card)s; border: 1px solid %(border)s; border-radius: 14px;
        padding: 16px 18px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }

    /* --------------------------------------------------------------- badges */
    .saas-badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 11.5px; font-weight: 600; letter-spacing: .03em;
        text-transform: uppercase; white-space: nowrap;
    }
    .badge-high { background: #FEE2E2; color: #B91C1C; border: 1px solid #FECACA; }
    .badge-med  { background: #FEF3C7; color: #B45309; border: 1px solid #FDE68A; }
    .badge-low  { background: #DCFCE7; color: #15803D; border: 1px solid #BBF7D0; }
    .badge-demo { background: #EEF2FF; color: #3730A3; border: 1px solid #C7D2FE; }

    /* ------------------------------------------------------- app header bar */
    /* The slim bar that sits above every signed-in portal page: portal name on
       the left, live Ollama status and the notifications bell on the right. */
    .saas-topbar-title { color: %(ink)s; font-size: 19px; font-weight: 700; margin: 0; }
    .saas-topbar-sub { color: %(muted)s; font-size: 12.5px; margin-top: 3px; }

    .saas-ai-pill {
        display: inline-block; padding: 7px 14px; border-radius: 999px;
        font-size: 12.5px; font-weight: 600; white-space: nowrap;
        border: 1px solid %(border)s; text-align: center;
    }
    .ai-online  { background: #ECFDF5; border-color: #A7F3D0; color: #065F46; }
    .ai-offline { background: #F1F5F9; border-color: %(border)s; color: #475569; }

    /* --------------------------------------------------- notifications bell */
    [data-testid="stPopover"] > button {
        border-radius: 10px; font-weight: 600; border: 1px solid %(border)s;
        background: %(card)s; color: %(ink)s;
    }
    [data-testid="stPopover"] > button:hover {
        border-color: %(primary)s; color: %(primary)s;
    }
    .saas-notif-title { color: %(ink)s; font-size: 13px; font-weight: 700; margin: 0; }
    .saas-notif-body { color: %(muted)s; font-size: 12px; margin: 2px 0 0; }
    .saas-notif-time { color: #94A3B8; font-size: 11px; margin: 2px 0 0; }

    /* --------------------------------------------------- AI surfaces / cards */
    /* Anything a local model produced is marked so it is never confused with
       rule-engine output or hand-entered data. */
    .saas-ai-block {
        background: #F8FAFC; border: 1px solid %(border)s; border-left: 4px solid %(primary)s;
        border-radius: 12px; padding: 13px 16px; color: %(ink)s; font-size: 13px;
        line-height: 1.6; white-space: pre-wrap;
    }
    .saas-ai-meta { color: %(muted)s; font-size: 12px; margin-top: 7px; }

    /* -------------------------------------------------------------- buttons */
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
        border-radius: 10px; font-weight: 600; border: 1px solid %(border)s;
    }
    .stButton > button[kind="secondary"]:hover,
    .stFormSubmitButton > button[kind="secondary"]:hover {
        border-color: %(primary)s; color: %(primary)s;
    }
    /* --------------------------------------------------------- primary CTA */
    [data-testid="stBaseButton-primary"],
    [data-testid="stBaseButton-primaryFormSubmit"] {
        background: %(primarydark)s !important;
        border: 1px solid %(primarydark)s !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
    }
    [data-testid="stBaseButton-primary"] p,
    [data-testid="stBaseButton-primaryFormSubmit"] p {
        color: #FFFFFF !important; font-weight: 700 !important;
    }
    [data-testid="stBaseButton-primary"]:hover,
    [data-testid="stBaseButton-primaryFormSubmit"]:hover {
        background: #1E40AF !important; border-color: #1E40AF !important;
    }

    /* -------------------------------------------------------------- inputs */
    /* A single crisp border lives on the visible BaseWeb wrapper; the native
       input is kept transparent and borderless so the field never shows a
       doubled edge. White surface + navy-slate text on every theme. */
    [data-baseweb="input"],
    [data-baseweb="textarea"],
    [data-baseweb="select"] > div {
        background: %(card)s !important;
        color: %(ink)s !important;
        border: 1px solid %(inputborder)s !important;
        border-radius: 8px !important;
    }
    .stApp input, .stApp textarea, .stApp select {
        background: transparent !important;
        color: %(ink)s !important;
        border: none !important;
        box-shadow: none !important;
        border-radius: 8px !important;
        caret-color: %(primary)s !important;
    }
    .stApp input::placeholder, .stApp textarea::placeholder { color: #94A3B8 !important; }
    [data-baseweb="input"]:focus-within,
    [data-baseweb="textarea"]:focus-within,
    [data-baseweb="select"] > div:focus-within {
        border-color: %(primary)s !important;
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.22) !important;
    }

    /* ------------------------------------------------- expanders and alerts */
    [data-testid="stExpander"] {
        border: 1px solid %(border)s !important; border-radius: 14px !important;
        background: %(card)s;
    }
    [data-testid="stAlert"] { border-radius: 12px; }

    /* --------------------------------------------------------------- tables */
    [data-testid="stMarkdownContainer"] table {
        border-collapse: collapse; width: 100%%; font-size: 13px;
        border: 1px solid %(border)s; border-radius: 12px; overflow: hidden;
    }
    [data-testid="stMarkdownContainer"] th {
        background: #F8FAFC; color: #334155; text-align: left;
        padding: 9px 12px; border-bottom: 1px solid %(border)s; font-weight: 600;
    }
    [data-testid="stMarkdownContainer"] td {
        padding: 9px 12px; border-bottom: 1px solid #EEF2F7; color: %(ink)s;
    }

    /* ------------------------------------------- legacy view module classes */
    .sgf-header {
        background: linear-gradient(135deg, %(hero)s 0%%, #E1ECFF 100%%);
        border: 1px solid %(heroedge)s; border-radius: 14px;
        padding: 18px 22px; margin-bottom: 16px;
    }
    .sgf-header h1 { color: %(ink)s; margin: 0; font-size: 22px; }
    .sgf-header p { color: #475569; margin: 6px 0 0; font-size: 13px; }
    .sgf-card {
        background: %(card)s; border: 1px solid %(border)s; border-left: 4px solid %(primary)s;
        border-radius: 14px; padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); height: 100%%;
    }
    .sgf-card-label { color: %(muted)s; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
    .sgf-card-value { color: %(ink)s; font-size: 26px; font-weight: 700; line-height: 1.25; }
    .sgf-card-note { color: %(muted)s; font-size: 12px; }
    .sgf-panel {
        background: %(card)s; border: 1px solid %(border)s; border-radius: 14px;
        padding: 16px 18px;
    }
    .sgf-badge {
        display: inline-block; padding: 2px 10px; border-radius: 999px;
        font-size: 12px; font-weight: 600; color: #FFFFFF;
    }
    .sgf-note {
        background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 12px;
        padding: 10px 14px; color: #92400E; font-size: 13px;
    }
    .sgf-iot {
        background: %(hero)s; border: 1px dashed #93B4F7; border-radius: 12px;
        padding: 10px 14px; color: #1E3A8A; font-size: 13px;
    }

    /* --------------------------------------------------- mobile / Expo Go */
    /* Inside the Expo Go WebView on a phone every multi-column row collapses
       to a single full-width column, so cards, KPI metrics, quiz answer choices
       and the three-colour feedback buttons stack cleanly with no horizontal
       scrolling. Laptop widths (above 768px) keep the normal bento grid. */
    @media (max-width: 768px) {
        .stApp { overflow-x: hidden; }
        .block-container { padding: 1rem 0.8rem 2rem !important; }

        /* Stack every horizontal column block to full width. */
        [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important; gap: 0.65rem !important;
        }
        [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            width: 100%% !important;
            flex: 1 1 100%% !important;
            min-width: 100%% !important;
        }

        /* Tighter hero and card padding on a narrow screen. */
        .saas-hero { padding: 18px 18px; }
        .saas-hero h1 { font-size: 20px; }
        .saas-hero p { font-size: 13px; }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.saas-card-marker) {
            padding: 16px 14px 18px 14px;
        }
        .saas-card-title { font-size: 17px; }
        .saas-auth-name { font-size: 20px; }

        /* Comfortable, full-width tap targets for feedback / answer buttons. */
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
            width: 100%%; min-height: 44px;
        }

        /* Wide data tables scroll inside their own box, never the whole page. */
        [data-testid="stMarkdownContainer"] table {
            display: block; overflow-x: auto; white-space: nowrap;
        }
    }
</style>
""" % {
    "font": _FONT,
    "bg": SLATE_BG,
    "card": CARD,
    "border": BORDER,
    "inputborder": INPUT_BORDER,
    "primary": PRIMARY,
    "primarydark": PRIMARY_DARK,
    "hero": HERO,
    "heroedge": HERO_EDGE,
    "ink": INK,
    "muted": MUTED,
    "amber": AMBER,
}


def apply_saas_theme():
    """Inject the SaaS stylesheet. Call once at the top of every rerun."""
    st.markdown(_CSS, unsafe_allow_html=True)


# ------------------------------------------------------------- helper pieces

def card_marker():
    """Invisible marker that turns a bordered container into a white card.

    Place it as the first element inside ``st.container(border=True)`` and the
    stylesheet will paint that container as a crisp white SaaS card.
    """
    st.markdown('<span class="saas-card-marker"></span>', unsafe_allow_html=True)


def hero_banner(title, subtitle=None):
    """Soft blue gradient hero / greeting banner."""
    subtitle_html = "<p>%s</p>" % subtitle if subtitle else ""
    st.markdown(
        '<div class="saas-hero"><h1>%s</h1>%s</div>' % (title, subtitle_html),
        unsafe_allow_html=True,
    )


def card_title(title, subtitle=None):
    """Heading used at the top of a card container."""
    subtitle_html = '<div class="saas-card-sub">%s</div>' % subtitle if subtitle else ""
    st.markdown(
        '<div class="saas-card-title">%s</div>%s' % (title, subtitle_html),
        unsafe_allow_html=True,
    )


def auth_header(name, subtitle):
    """Centered logo badge, product name and subtitle for the auth card."""
    st.markdown(
        '<div class="saas-auth-head">'
        '<div class="saas-auth-mark">AI</div>'
        '<div class="saas-auth-name">%s</div>'
        '<div class="saas-auth-sub">%s</div>'
        '</div>' % (name, subtitle),
        unsafe_allow_html=True,
    )


def status_pill(text, kind="low"):
    """Return a colour-coded pill. ``kind`` is high, med, low or demo."""
    return '<span class="saas-badge badge-%s">%s</span>' % (kind, text)


def top_bar(title, subtitle=None):
    """Left half of the slim header bar shown on every signed-in page."""
    subtitle_html = '<div class="saas-topbar-sub">%s</div>' % subtitle if subtitle else ""
    st.markdown(
        '<div class="saas-topbar-title">%s</div>%s' % (title, subtitle_html),
        unsafe_allow_html=True,
    )


def ai_status_pill(online, model=None):
    """Live Ollama status pill for the header bar.

    Green with the model name while the local server answers, a neutral grey
    when it does not - in which case every AI feature is still usable because it
    falls back to the rule engine and the offline generator.
    """
    if online:
        return '<span class="saas-ai-pill ai-online">🟢 Ollama Connected: %s</span>' % (
            model or "ready",
        )
    return '<span class="saas-ai-pill ai-offline">⚪ Ollama Offline — Rule Engine Active</span>'


def ai_block(text, meta=None):
    """Marked panel for anything an AI model produced."""
    meta_html = '<div class="saas-ai-meta">%s</div>' % meta if meta else ""
    st.markdown(
        '<div class="saas-ai-block">%s%s</div>' % (text or "", meta_html),
        unsafe_allow_html=True,
    )


def demo_badge(text="DEMO DATA"):
    """The clearly labelled DEMO DATA pill."""
    return status_pill(text, "demo")


def sidebar_brand(name, tagline):
    """Product brand block shown at the top of the sidebar."""
    st.markdown(
        '<div class="saas-brand">'
        '<div class="saas-brand-mark">AI</div>'
        '<div><div class="saas-brand-name">%s</div>'
        '<div class="saas-brand-tag">%s</div></div></div>' % (name, tagline),
        unsafe_allow_html=True,
    )


def esp32_status_card(title, status_text, mode, note):
    """Sidebar card that shows the ESP32 hardware standby status honestly."""
    st.markdown(
        '<div class="saas-status-card">'
        '<div class="saas-status-row">'
        '<span class="saas-status-title">%s</span>%s'
        '</div>'
        '<div class="saas-status-text"><span class="saas-dot"></span>%s</div>'
        '<div class="saas-status-text">%s</div>'
        '</div>' % (title, status_pill(status_text, "med"), mode, note),
        unsafe_allow_html=True,
    )
