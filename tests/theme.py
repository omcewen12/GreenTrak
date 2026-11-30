"""GreenTrak by OSH Ventures: visual identity for the Streamlit app.

The look follows the OSH Ventures platform: warm ivory ground, espresso text, soft
cards with generous radius, Plus Jakarta Sans for text and JetBrains Mono for small
labels. GreenTrak takes a warm moss green as its own accent, so it reads as part of
the OSH family while keeping an identity of its own. The OSH Ventures logo is shown
when the file is present in the greentrak folder, and the app falls back to plain text
when it is not.

Anything that comes from outside, such as company and person names from the
register, is HTML escaped before it is placed in markup.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

# OSH Ventures palette, taken from the OSH Ventures platform stylesheet
ESPRESSO = "#68382D"
TERRACOTTA = "#B96545"
TERRACOTTA_DEEP = "#A5502F"   # terracotta darkened so small text passes contrast on ivory
CLAY = "#DCA77F"
IVORY = "#F3E8DA"
CARD = "#FBF6EF"
SAGE = "#849078"

# GreenTrak accent: a warm moss green
GREEN = "#4F7A3A"
GREEN_DEEP = "#3F6030"

CAUTION = "#8F5A2A"           # readable clay for small text on ivory

# Rating colours, tuned to stay readable on ivory. Shape is used as well as colour.
RAG_COLOURS = {"RED": "#B4392D", "AMBER": "#9A6200", "GREEN": GREEN, "NA": "#7A6B5D"}
RAG_SYMBOLS = {"RED": "▲", "AMBER": "◆", "GREEN": "●", "NA": "○"}

SEVERITY_COLOURS = {
    "HIGH": RAG_COLOURS["RED"],
    "MEDIUM": CAUTION,
    "LOW": GREEN_DEEP,
    "INFO": RAG_COLOURS["NA"],
}

# Where the logo lives: next to this file, inside the greentrak package (a transparent PNG or an SVG works best).
ASSETS_DIR = Path(__file__).resolve().parent
LOGO_NAMES = (
    "osh-ventures-logo.svg", "osh-ventures-logo.png", "osh-ventures-logo.webp", "osh-ventures-logo.jpg",
)
_MIME = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg"}


@lru_cache(maxsize=1)
def logo_data_uri(directory: str | None = None) -> str:
    """The OSH Ventures logo as a data URI, or an empty string when no file is present."""
    base = Path(directory) if directory else ASSETS_DIR
    for name in LOGO_NAMES:
        path = base / name
        if path.is_file():
            try:
                data = path.read_bytes()
            except OSError:
                continue
            mime = _MIME.get(path.suffix.lower(), "application/octet-stream")
            return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    return ""


def _logo_img(css_class: str) -> str:
    uri = logo_data_uri()
    if not uri:
        return ""
    return f'<img class="{css_class}" src="{uri}" alt="OSH Ventures">'


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');

:root {
  --ot-bg: #F3E8DA;
  --ot-card: #FBF6EF;
  --ot-ink: #68382D;
  --ot-ink-soft: rgba(104, 56, 45, 0.76);
  --ot-ink-faint: rgba(104, 56, 45, 0.66);
  --ot-line: rgba(104, 56, 45, 0.14);
  --ot-tint: rgba(104, 56, 45, 0.05);
  --ot-green: #4F7A3A;
  --ot-green-deep: #3F6030;
  --ot-green-soft: rgba(79, 122, 58, 0.12);
  --ot-terra: #B96545;
  --ot-terra-deep: #A5502F;
  --ot-clay: #DCA77F;
  --ot-sage: #849078;
  --ot-shadow: 0 1px 2px rgba(104, 56, 45, 0.06), 0 14px 34px -18px rgba(104, 56, 45, 0.22);
}

.stApp {
  color: var(--ot-ink);
  background:
    radial-gradient(760px 520px at 100% 0%, rgba(132, 144, 120, 0.22), transparent 65%),
    radial-gradient(640px 480px at 0% 100%, rgba(220, 167, 127, 0.20), transparent 65%),
    var(--ot-bg);
  background-attachment: fixed;
}

.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp button, .stApp input, .stApp textarea {
  font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif;
}
.stApp h1, .stApp h2, .stApp h3 { color: var(--ot-ink); font-weight: 600; letter-spacing: -0.025em; }

[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; max-width: 1180px; }

/* Sidebar */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #EFE3D2 0%, #E8D9C5 100%);
  border-right: 1px solid var(--ot-line);
}

/* Brand: GreenTrak wordmark in the OSH typeface, green. The OSH Ventures logo sits beside it. */
.ot-wordmark, .ot-wordmark-sm {
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
  color: var(--ot-green-deep);
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.035em;
}
.ot-wordmark { font-size: clamp(2.7rem, 8vw, 4.2rem); }
.ot-wordmark-sm { font-size: 1.7rem; }

.ot-byline, .ot-byline-sm {
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
  font-weight: 600;
  color: var(--ot-terra-deep);
  letter-spacing: 0.02em;
}
.ot-byline { font-size: 1.05rem; margin-top: 0.5rem; }
.ot-byline-sm { font-size: 0.78rem; margin-top: 0.3rem; display: block; }
.ot-side-brand { padding: 0.2rem 0 1.1rem 0; border-bottom: 1px solid var(--ot-line); margin-bottom: 1rem; }

.ot-logo { display: block; width: 300px; max-width: 70%; height: auto; margin: 0 0 1.3rem -0.2rem; }
.ot-logo-sm { display: block; width: 210px; max-width: 100%; height: auto; margin: 0 0 1rem -0.15rem; }

.ot-eyebrow {
  font-family: 'JetBrains Mono', ui-monospace, monospace;
  font-size: 0.7rem; letter-spacing: 0.14em; text-transform: uppercase; font-weight: 500;
  color: var(--ot-terra-deep); margin-bottom: 0.9rem;
}

/* Hero */
.ot-hero {
  position: relative; overflow: hidden;
  background: var(--ot-card); border: 1px solid var(--ot-line); border-radius: 28px;
  padding: 2.2rem 2.4rem; margin-bottom: 1.4rem; box-shadow: var(--ot-shadow);
}
.ot-hero::before {
  content: ""; position: absolute; top: -50%; right: -10%; width: 60%; height: 160%;
  background: radial-gradient(closest-side, rgba(132, 144, 120, 0.42), rgba(79, 122, 58, 0.14) 58%, transparent 80%);
  filter: blur(20px); pointer-events: none;
}
.ot-hero::after {
  content: ""; position: absolute; bottom: -70%; left: -8%; width: 45%; height: 130%;
  background: radial-gradient(closest-side, rgba(220, 167, 127, 0.30), transparent 75%);
  filter: blur(24px); pointer-events: none;
}
.ot-hero > * { position: relative; z-index: 1; }
.ot-tagline { max-width: 36rem; margin: 1.1rem 0 1.2rem 0; color: var(--ot-ink-soft); font-size: 1.02rem; line-height: 1.6; }
.ot-pills { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.ot-pill, .ot-chip {
  display: inline-block; padding: 0.32rem 0.8rem; border-radius: 999px; font-size: 0.78rem; font-weight: 500;
  background: var(--ot-tint); border: 1px solid var(--ot-line); color: var(--ot-ink);
}
.ot-pill { background: var(--ot-green-soft); border-color: rgba(79, 122, 58, 0.30); color: var(--ot-green-deep); }

/* Company header */
.ot-company { background: var(--ot-card); border: 1px solid var(--ot-line); border-radius: 22px; padding: 1.3rem 1.5rem;
  margin: 0.4rem 0 1rem 0; box-shadow: var(--ot-shadow); }
.ot-company-name { font-size: 1.55rem; font-weight: 600; letter-spacing: -0.02em; color: var(--ot-ink); margin-bottom: 0.7rem; }
.ot-chips { display: flex; flex-wrap: wrap; gap: 0.45rem; }
.ot-chip-ok { border-color: rgba(79, 122, 58, 0.4); color: var(--ot-green-deep); }
.ot-chip-bad { border-color: rgba(180, 57, 45, 0.45); color: #B4392D; }

/* Stat cards */
.ot-stat { background: var(--ot-card); border: 1px solid var(--ot-line); border-radius: 20px; padding: 1rem 1.2rem; box-shadow: var(--ot-shadow); }
.ot-stat-label { font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.66rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--ot-ink-faint); }
.ot-stat-value { font-size: 2.1rem; font-weight: 700; letter-spacing: -0.03em; line-height: 1.15; margin-top: 0.3rem; }

/* RAG cards */
.ot-rag { background: var(--ot-card); border: 1px solid var(--ot-line); border-top: 4px solid var(--accent, var(--ot-clay)); border-radius: 20px;
  padding: 1rem 1.1rem; min-height: 8.2rem; box-shadow: var(--ot-shadow); }
.ot-rag-overall { background: linear-gradient(160deg, #FFFFFF, var(--ot-card)); box-shadow: 0 0 0 1px var(--accent), var(--ot-shadow); }
.ot-rag-label { font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.64rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--ot-ink-faint); }
.ot-rag-pill { display: inline-block; margin-top: 0.45rem; padding: 0.18rem 0.7rem; border-radius: 999px; font-weight: 700; font-size: 0.82rem;
  color: var(--accent); border: 1px solid var(--accent); background: var(--ot-tint); letter-spacing: 0.04em; }
.ot-rag-big { font-size: 2.2rem; font-weight: 700; letter-spacing: -0.03em; color: var(--accent); line-height: 1.1; margin-top: 0.3rem; }
.ot-rag-reason { color: var(--ot-ink-soft); font-size: 0.86rem; line-height: 1.45; margin-top: 0.55rem; }

/* Flag cards */
.ot-flag { display: flex; gap: 0.9rem; align-items: flex-start; background: var(--ot-card); border: 1px solid var(--ot-line);
  border-left: 4px solid var(--accent, var(--ot-clay)); border-radius: 16px; padding: 0.9rem 1.1rem; margin-bottom: 0.7rem; box-shadow: var(--ot-shadow); }
.ot-sev { flex: 0 0 auto; font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.64rem; letter-spacing: 0.1em; font-weight: 500;
  padding: 0.25rem 0.6rem; border-radius: 999px; color: var(--accent); border: 1px solid var(--accent); margin-top: 0.1rem; }
.ot-flag-title { font-weight: 600; color: var(--ot-ink); }
.ot-flag-detail { color: var(--ot-ink-soft); font-size: 0.92rem; line-height: 1.5; margin-top: 0.2rem; }

/* Widgets */
.stTabs [data-baseweb="tab-list"] { gap: 0.3rem; background: var(--ot-tint); border: 1px solid var(--ot-line); border-radius: 999px; padding: 0.3rem; }
.stTabs [data-baseweb="tab"] { border-radius: 999px; padding: 0.4rem 1.05rem; color: var(--ot-ink-soft); height: auto; }
.stTabs [aria-selected="true"] { background: var(--ot-green); color: #FBF6EF; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

.stButton > button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--ot-green); color: #FBF6EF; border: none; border-radius: 999px; font-weight: 600;
  padding: 0.55rem 1.4rem; box-shadow: 0 10px 24px -12px rgba(63, 96, 48, 0.65);
}
.stButton > button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { background: var(--ot-green-deep); color: #FBF6EF; }
[data-testid="stDownloadButton"] button, [data-testid="stBaseButton-secondary"] {
  background: var(--ot-card); border: 1px solid var(--ot-line); color: var(--ot-ink); border-radius: 999px;
}
[data-testid="stExpander"] { background: var(--ot-card); border: 1px solid var(--ot-line); border-radius: 16px; }
[data-testid="stFileUploaderDropzone"] { border-radius: 16px; border: 1px dashed rgba(104, 56, 45, 0.30); }

/* Share bars */
.ot-bar-row { margin-bottom: 0.9rem; }
.ot-bar-head { display: flex; justify-content: space-between; font-size: 0.88rem; color: var(--ot-ink); margin-bottom: 0.3rem; }
.ot-bar-pct { font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.8rem; color: var(--ot-terra-deep); }
.ot-bar-track { height: 10px; border-radius: 999px; background: var(--ot-tint); border: 1px solid var(--ot-line); overflow: hidden; }
.ot-bar-fill { height: 100%; border-radius: 999px; }
.ot-bar-note { display: block; font-size: 0.76rem; color: var(--ot-ink-faint); margin-top: 0.25rem; }
.ot-step { background: var(--ot-card); border: 1px solid var(--ot-line); border-radius: 20px; padding: 1.1rem 1.3rem; height: 100%; box-shadow: var(--ot-shadow); }
.ot-step-n { font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.7rem; letter-spacing: 0.14em; color: var(--ot-terra-deep); }
.ot-step-title { font-weight: 600; font-size: 1.05rem; margin: 0.3rem 0 0.4rem 0; color: var(--ot-ink); }
.ot-step-text { color: var(--ot-ink-soft); font-size: 0.9rem; line-height: 1.5; }

@media (max-width: 640px) {
  .ot-hero { padding: 1.5rem 1.3rem; border-radius: 22px; }
  .ot-stat-value { font-size: 1.7rem; }
}
"""


def _safe(value) -> str:
    return escape("" if value is None else str(value), quote=True)


def css_block() -> str:
    return f"<style>{CSS}</style>"


def sidebar_brand() -> str:
    return (
        '<div class="ot-side-brand">' + _logo_img("ot-logo-sm") +
        '<span class="ot-wordmark-sm">GreenTrak</span>'
        '<span class="ot-byline-sm">by OSH Ventures</span></div>'
    )


def hero() -> str:
    pills = ["Real SBTi and TPI data", "Gaps shown, never passed", "Every colour traceable"]
    return (
        '<div class="ot-hero">'
        + _logo_img("ot-logo") +
        '<div class="ot-eyebrow">Climate evidence checker</div>'
        '<div class="ot-wordmark">GreenTrak</div>'
        '<div class="ot-byline">by OSH Ventures</div>'
        '<p class="ot-tagline">Test the climate credentials of listed companies against independent evidence. '
        "See who has validated targets, how well climate is governed, whether emissions are on a credible path, "
        "and where the evidence simply is not there.</p>"
        '<div class="ot-pills">' + "".join(f'<span class="ot-pill">{_safe(p)}</span>' for p in pills) + "</div>"
        "</div>"
    )


def stat_card(label: str, value, colour: str) -> str:
    return (
        f'<div class="ot-stat"><div class="ot-stat-label">{_safe(label)}</div>'
        f'<div class="ot-stat-value" style="color:{_safe(colour)}">{_safe(value)}</div></div>'
    )


def rag_card(label: str, rag: str, reasons: list, overall: bool = False) -> str:
    colour = RAG_COLOURS.get(rag, RAG_COLOURS["NA"])
    symbol = RAG_SYMBOLS.get(rag, RAG_SYMBOLS["NA"])
    text = _safe("; ".join(reasons)) if reasons else ""
    head = f'<div class="ot-rag-label">{_safe(label)}</div>'
    if overall:
        body = f'<div class="ot-rag-big">{symbol} {_safe(rag)}</div>'
        if reasons:
            text = "Driven by " + text.lower() if text else text
    else:
        body = f'<span class="ot-rag-pill">{symbol} {_safe(rag)}</span>'
    css_class = "ot-rag ot-rag-overall" if overall else "ot-rag"
    return f'<div class="{css_class}" style="--accent:{colour}">{head}{body}<div class="ot-rag-reason">{text}</div></div>'


def run_header(count: int, basis: str, generated_at: str, chips: list) -> str:
    parts = [f'<span class="ot-chip">{_safe(c)}</span>' for c in chips]
    return (
        f'<div class="ot-company"><div class="ot-company-name">{_safe(count)} companies assessed</div>'
        f'<div class="ot-chips"><span class="ot-chip">{_safe(basis)}</span>{"".join(parts)}'
        f'<span class="ot-chip">{_safe(generated_at)}</span></div></div>'
    )


def company_title(name: str, chips: list) -> str:
    parts = "".join(f'<span class="ot-chip">{_safe(c)}</span>' for c in chips if c)
    return (
        f'<div class="ot-company"><div class="ot-company-name">{_safe(name)}</div>'
        f'<div class="ot-chips">{parts}</div></div>'
    )


def share_bar(label: str, share: float, colour: str, note: str = "") -> str:
    pct = max(0.0, min(100.0, share * 100))
    note_html = f'<span class="ot-bar-note">{_safe(note)}</span>' if note else ""
    return (
        '<div class="ot-bar-row">'
        f'<div class="ot-bar-head"><span>{_safe(label)}</span><span class="ot-bar-pct">{pct:.0f}%</span></div>'
        f'<div class="ot-bar-track"><div class="ot-bar-fill" style="width:{pct:.1f}%;background:{_safe(colour)}"></div></div>'
        f'{note_html}</div>'
    )


def verdict_card(verdict: str, claim: str, detail: str) -> str:
    rag = {"SUPPORTED": "GREEN", "PARTLY": "AMBER", "CONTRADICTED": "RED", "UNTESTABLE": "NA"}.get(verdict, "NA")
    accent = RAG_COLOURS[rag]
    return (
        f'<div class="ot-flag" style="--accent:{accent}"><span class="ot-sev">{_safe(verdict)}</span>'
        f'<div><div class="ot-flag-title">{_safe(claim)}</div>'
        f'<div class="ot-flag-detail">{_safe(detail)}</div></div></div>'
    )


def note_card(text: str) -> str:
    return (
        f'<div class="ot-flag" style="--accent:{CAUTION}"><span class="ot-sev">CHECK</span>'
        f'<div><div class="ot-flag-detail">{_safe(text)}</div></div></div>'
    )


def step_card(number: str, title: str, text: str) -> str:
    return (
        f'<div class="ot-step"><div class="ot-step-n">{_safe(number)}</div>'
        f'<div class="ot-step-title">{_safe(title)}</div><div class="ot-step-text">{_safe(text)}</div></div>'
    )
