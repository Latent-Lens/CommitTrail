#!/usr/bin/env python3
"""CommitTrail end-to-end + unit test runner.

This script is the single entry point. It:
  1. Runs all e2e tests against a headed or headless Chromium instance, with a
     full-session WebM recorded via Playwright and per-test clips trimmed by ffmpeg.
  2. Runs JavaScript unit tests via a second Playwright page pointed at
     tests/unit/test_harness.html.
  3. Writes a combined HTML + Markdown report to tests/e2e/results/.

Usage:
  .venv/bin/python tests/e2e/drive_flow.py [--headed] [--url URL]
"""

import argparse
import http.server
import shutil
import socketserver
import sys
import threading
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

_UNIT = _HERE.parent / "unit"
if str(_UNIT) not in sys.path:
    sys.path.insert(0, str(_UNIT))

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from helpers import (
    TestContext,
    extract_video_clips,
    prepare_results_dir,
    write_combined_report,
)
from tests_dropzone import run_dropzone_tests

RESULTS_DIR = Path(__file__).resolve().parent / "results"
TEST_DATA_DIR = Path(__file__).resolve().parents[1] / "test_data"


def prepare_test_data_dir(test_data_dir: Path):
    test_data_dir.mkdir(parents=True, exist_ok=True)
    for path in test_data_dir.iterdir():
        if path.name == ".gitkeep":
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    return test_data_dir


def run(args):
    print("\n--- CommitTrail Test Runner ---", flush=True)
    print(f"Cleaning results directory ({RESULTS_DIR})...", flush=True)
    _, vid_dir = prepare_results_dir(RESULTS_DIR)

    print(f"Cleaning test fixtures directory ({TEST_DATA_DIR})...", flush=True)
    fixtures_dir = prepare_test_data_dir(TEST_DATA_DIR)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    report_stem = f"committrail_e2e_{stamp}"

    e2e_ctx = None
    unit_ctx = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headed)

        # ----------------------------------------------------------------
        # E2E phase — recorded to WebM
        # ----------------------------------------------------------------
        e2e_context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            record_video_dir=str(vid_dir),
            record_video_size={"width": 1280, "height": 900},
        )
        e2e_page = e2e_context.new_page()
        e2e_ctx = TestContext(
            page=e2e_page,
            results_dir=RESULTS_DIR,
            report_stem=report_stem,
        )
        e2e_ctx.video_record_start = time.monotonic()
        e2e_ctx._last_test_end = e2e_ctx.video_record_start

        run_dropzone_tests(e2e_ctx, args.url, fixtures_dir)

        # ----------------------------------------------------------------
        # Unit test phase — a new tab in the same context.
        # ----------------------------------------------------------------
        unit_page = e2e_context.new_page()
        unit_ctx = TestContext(
            page=unit_page,
            results_dir=RESULTS_DIR,
            report_stem=report_stem,
            number_offset=len(e2e_ctx.results),
        )

        try:
            from run_unit_tests import run_unit_tests
            run_unit_tests(unit_ctx, args.url)
        except Exception as unit_err:
            print(f"[WARN] Unit tests failed to run: {unit_err}", flush=True)

        e2e_context.close()

        try:
            if e2e_page.video:
                full_video = e2e_page.video.path()
                if full_video and Path(full_video).exists():
                    extract_video_clips(e2e_ctx, full_video, RESULTS_DIR, report_stem)
        except Exception as vid_err:
            print(f"[WARN] Video clip extraction failed: {vid_err}", flush=True)

        browser.close()

    md_path, html_path = write_combined_report(e2e_ctx, unit_ctx, RESULTS_DIR, report_stem)

    all_results = e2e_ctx.results + (unit_ctx.results if unit_ctx else [])
    total_tests = len(all_results)

    print("\nTest Execution Results:")
    for idx, r in enumerate(all_results, 1):
        color = "\033[92m" if r.status == "PASS" else "\033[93m" if r.status == "WARN" else "\033[91m"
        reset = "\033[0m"
        detail_str = f" — {r.detail}" if r.detail else ""
        print(f"[{color}{r.status}{reset}] {idx}|{total_tests}. {r.name}{detail_str}")

    print(f"\nReport markdown  → {md_path}", flush=True)
    print(f"Report html      → {html_path}", flush=True)

    failed = [r for r in all_results if r.status == "FAIL"]
    return 1 if failed else 0


def start_test_server(directory: str) -> tuple:
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Suppress HTTP access logs

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=directory, **kwargs)

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return port, httpd


def main():
    parser = argparse.ArgumentParser(description="CommitTrail E2E + unit test runner")
    parser.add_argument("--url", default=None, help="App URL. If omitted, starts a local server on a random port.")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()

    httpd = None

    if not args.url:
        repo_root = _HERE.parents[1]
        print("Starting up a new local server process to serve the app...", flush=True)
        port, httpd = start_test_server(str(repo_root))
        args.url = f"http://127.0.0.1:{port}/index.html"
        print(f"Server successfully started at {args.url}", flush=True)

    try:
        ret = run(args)
    except PlaywrightTimeoutError as err:
        print(f"Playwright timed out: {err}", file=sys.stderr)
        ret = 1
    except Exception as err:
        print(f"Test runner failed: {err}", file=sys.stderr)
        ret = 1
    finally:
        if httpd:
            print("\nShutting down local test server process...", flush=True)
            httpd.shutdown()
            httpd.server_close()
            print("Server shutdown complete.", flush=True)

    return ret


if __name__ == "__main__":
    sys.exit(main())
