"""Test harness: renders one view. AppTest cannot select pages inside st.navigation, so tests run views directly."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from components.styles import inject_css  # noqa: E402
from components.theme import current_theme  # noqa: E402
from database.connection import init_db  # noqa: E402

init_db()
inject_css(current_theme())

from views import analyze, bulk, dashboard, history, performance, settings  # noqa: E402

VIEWS = {
    "dashboard": dashboard.render,
    "analyze": analyze.render,
    "bulk": bulk.render,
    "history": history.render,
    "performance": performance.render,
    "settings": settings.render,
}
st.session_state.setdefault("_pages", {})
VIEWS[os.environ["FS_PAGE"]]()
