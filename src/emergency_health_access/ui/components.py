"""Reusable presentation components for the redesigned pages.

Each helper renders values it is given. None of them loads data or calls a backend.
"""
from html import escape

import streamlit as st


def _html(markup):
    # Markdown, not st.html, so the order of the pages' own st.html blocks is unchanged.
    st.markdown(markup, unsafe_allow_html=True)


def intro(text):
    """One-line page description shown under the page title."""
    _html(f'<div class="eha-intro">{escape(text)}</div>')


def bilingual_intro(english, arabic):
    """Page description with the English text at the start and the Arabic text at the end of the line."""
    _html(f'<div class="eha-intro eha-intro-pair"><span>{escape(english)}</span>'
          f'<span lang="ar" dir="rtl">{escape(arabic)}</span></div>')


def section(step, title):
    """Numbered heading for a step in a control panel."""
    _html(f'<div class="eha-section"><span>{escape(str(step))}</span>{escape(title)}</div>')


def result_header(eyebrow, title, subtitle=""):
    note = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    _html(f'<div class="eha-result"><div class="eha-eyebrow">{escape(eyebrow)}</div>'
          f'<h3>{escape(title)}</h3>{note}</div>')


def context_chips(title, items):
    chips = "".join(f"<li>{escape(str(item))}</li>" for item in items)
    _html(f'<div class="eha-context"><b>{escape(title)}</b><ul>{chips}</ul></div>')


def badges(items):
    """Render (label, tone) pairs; tone is neutral, brand, success, warning, danger or info."""
    if items:
        _html("".join(f'<span class="eha-badge {tone}">{escape(str(label))}</span>'
                      for label, tone in items))


def highlight(eyebrow, title, body):
    _html(f'<div class="eha-highlight"><div class="eha-eyebrow">{escape(eyebrow)}</div>'
          f'<h3>{escape(title)}</h3><p>{escape(body)}</p></div>')


def _card(title, body, step=None):
    marker = f'<div class="eha-step">{escape(str(step))}</div>' if step is not None else ""
    return f'<div class="eha-card">{marker}<h4>{escape(title)}</h4><p>{escape(body)}</p></div>'


def card_grid(cards, *, columns=3, numbered=False):
    """Lay out (title, body) cards in rows of ``columns``, with equal heights in each row."""
    markup = "".join(_card(title, body, index if numbered else None)
                     for index, (title, body) in enumerate(cards, 1))
    _html(f'<div class="eha-grid" style="--columns:{int(columns)}">{markup}</div>')


def metrics(items, *, columns=None):
    """Render (label, value, help) tuples as metric cards."""
    if not items:
        return
    for column, (label, value, help_text) in zip(st.columns(columns or len(items)), items):
        column.metric(label, value, help=help_text)


def empty(title, body):
    _html(f'<div class="eha-empty"><strong>{escape(title)}</strong>{escape(body)}</div>')


def fmt(value, digits=3):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)
