"""Regression tests for HTML injection in table cells (components/cards.py).

Cells carry user-supplied text (city, merchant, CSV values), so they must render as literal text.
Raw markup is only allowed through the explicit ``raw_html=True`` option.
"""

from __future__ import annotations

import pytest

from components import cards

MALICIOUS = [
    "<img src=x onerror=alert(1)>",
    "<script>alert('x')</script>",
    "<b onmouseover=alert(1)>Pune</b>",
    "<a href=javascript:alert(1)>click</a>",
    "<svg/onload=alert(1)>",
    "<span>Mumbai</span>",
    "&lt;img src=x&gt;",
]


@pytest.mark.parametrize("payload", MALICIOUS)
def test_table_escapes_markup_in_cells_by_default(payload):
    out = cards.table(["City"], [[payload]])
    # The payload must appear escaped, and no live tag from it may remain in the markup.
    assert cards.esc(payload) in out
    body = out.split("<tbody>", 1)[1]
    assert "<img" not in body and "<script" not in body and "<svg" not in body
    assert "<a href" not in body and "<b onmouseover" not in body and "<span>" not in body


def test_cell_starting_with_angle_bracket_is_escaped_not_passed_through():
    # Regression: the old code passed any cell starting with '<' through unchanged.
    out = cards.table(["x"], [["<img src=x onerror=alert(1)>"]])
    assert "<td>&lt;img src=x onerror=alert(1)&gt;</td>" in out


def test_headers_are_escaped():
    out = cards.table(["<img src=x onerror=alert(1)>"], [["ok"]])
    assert "<th>&lt;img src=x onerror=alert(1)&gt;</th>" in out


def test_numeric_and_wrap_cells_are_escaped_too():
    out = cards.table(["a", "b"], [["<i>1</i>", "<i>2</i>"]], numeric=(0,), wrap=(1,))
    assert '<td class="num">&lt;i&gt;1&lt;/i&gt;</td>' in out
    assert '<td class="wrap">&lt;i&gt;2&lt;/i&gt;</td>' in out


def test_non_string_cells_are_escaped_and_none_is_blank():
    out = cards.table(["a", "b"], [[None, 12.5]])
    assert "<td></td>" in out
    assert "<td>12.5</td>" in out


def test_raw_html_option_passes_trusted_markup_through():
    out = cards.table(["a"], [['<span class="fs-badge">LOW</span>']], raw_html=True)
    assert '<td><span class="fs-badge">LOW</span></td>' in out


def test_raw_html_is_off_unless_requested():
    # Same input, default options: the markup is shown as text.
    out = cards.table(["a"], [['<span class="fs-badge">LOW</span>']])
    assert "&lt;span class=&quot;fs-badge&quot;&gt;LOW&lt;/span&gt;" in out
    assert "<span class=" not in out


def test_show_table_forwards_escaping_to_markdown(monkeypatch):
    captured = []
    monkeypatch.setattr(cards, "render", lambda markup: captured.append(markup))
    cards.show_table(["City"], [[MALICIOUS[0]]])
    assert len(captured) == 1
    assert "<img src=x" not in captured[0]
    assert cards.esc(MALICIOUS[0]) in captured[0]


def test_show_table_raw_html_flag_is_forwarded(monkeypatch):
    captured = []
    monkeypatch.setattr(cards, "render", lambda markup: captured.append(markup))
    cards.show_table(["City"], [["<b>bold</b>"]], raw_html=True)
    assert "<td><b>bold</b></td>" in captured[0]


def test_empty_table_still_renders_placeholder():
    out = cards.table(["a", "b"], [])
    assert "No rows to show." in out
