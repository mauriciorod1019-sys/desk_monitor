"""Hub pages: several closely related tools on one page, one tab each."""
from __future__ import annotations

import importlib

from ui import *  # noqa: F401,F403


def hub(demo: bool, title: str, sub: str, guide: str | None, tabs: list[tuple[str, str]]) -> None:
    page_header(title, sub, demo)
    if guide:
        explain(guide)
    for (label, mod), tab in zip(tabs, st.tabs([t for t, _ in tabs])):
        with tab:
            importlib.import_module(f"views.{mod}").render(demo, embedded=True)
