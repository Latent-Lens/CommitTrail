#!/usr/bin/env python3
"""Unit test orchestrator.

Called from drive_flow.py after the e2e phase. Navigates a separate Playwright
page to the test harness, waits for window.CommitTrail to be ready, then runs
all unit test modules and records results into the provided TestContext.
"""

import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

# Ensure helpers (in tests/e2e/) and unit test case modules (in tests/unit/cases/)
# are importable
_E2E = Path(__file__).resolve().parent.parent / "e2e"
_CASES = Path(__file__).resolve().parent / "cases"
for _p in (_E2E, _CASES):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from helpers import TestContext  # noqa: E402

HARNESS_PATH = "/tests/unit/test_harness.html"
LIBS_READY_TIMEOUT = 15000  # ms to wait for app.js + test_utils.js


def run_unit_tests(ctx: TestContext, app_url: str):
    """Navigate ctx.page to the test harness and run all unit test suites."""
    page = ctx.page
    load_diagnostics = []

    page.on("pageerror", lambda error: load_diagnostics.append(f"page error: {error}"))
    page.on("console", lambda message: load_diagnostics.append(
        f"console {message.type}: {message.text}"
    ) if message.type == "error" else None)
    page.on("requestfailed", lambda request: load_diagnostics.append(
        f"request failed: {request.url}: {request.failure}"
    ))

    parsed = urlparse(app_url)
    harness_url = urlunparse(parsed._replace(path=HARNESS_PATH, query="", fragment=""))

    page.goto(harness_url)
    page.wait_for_load_state("domcontentloaded")

    try:
        page.wait_for_function(
            "() => !!(window.CommitTrail && window.CommitTrailTestUtils)",
            timeout=LIBS_READY_TIMEOUT,
        )
    except Exception as err:
        detail = " | ".join([str(err), *load_diagnostics])
        ctx.warn("Unit / Setup", "app.js / test_utils.js did not load", detail, screenshot=False)
        return

    from unit_tests_gitdir_scan import run_gitdir_scan_tests
    run_gitdir_scan_tests(ctx)

    from unit_tests_browsed import run_browsed_tests
    run_browsed_tests(ctx)

    from unit_tests_classify import run_classify_tests
    run_classify_tests(ctx)

    from unit_tests_url import run_url_tests
    run_url_tests(ctx)
