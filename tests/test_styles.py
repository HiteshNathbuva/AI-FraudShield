"""Regression checks on the generated CSS (components/styles.py) for both themes.

These confirm the rules exist. Browser checks verify how they render.
"""

from __future__ import annotations

import pytest

from components.styles import _css
from components.tokens import tokens


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_collapsed_sidebar_is_fully_hidden_on_narrow_screens(theme):
    css = _css(tokens(theme))
    assert "@media (max-width: 767px)" in css
    assert '[data-testid="stSidebar"][aria-expanded="false"] { transform: translateX(-100%) !important;' in css


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_segmented_control_sets_both_states_explicitly(theme):
    css = _css(tokens(theme))
    assert '[data-testid="stBaseButton-segmented_controlActive"] {' in css
    assert "--fs-accent-text" in css


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_theme_switch_track_uses_theme_tokens(theme):
    css = _css(tokens(theme))
    t = tokens(theme)
    assert f"--fs-toggle-off: {t['toggle_off']};" in css
    assert f"--fs-toggle-off-border: {t['toggle_off_border']};" in css
    assert 'label[data-baseweb=\"checkbox\"]:has(input:checked)' in css
