#!/usr/bin/env python3
"""Shared test infrastructure for the CommitTrail test suite.

Provides TestContext, TestResult, DOM/action helpers, synthetic repo-folder
generation, video-clip extraction, and combined HTML+Markdown report writers.

Adapted from PhaseFinder's tests/e2e/helpers.py, trimmed to CommitTrail's needs.
"""

import html
import shutil
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from playwright.sync_api import Page

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_WARN = "WARN"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class TestResult:
    number: int
    group: str
    name: str
    status: str
    detail: str = ""
    screenshot: str = ""
    video_clip: str = ""
    video_start_sec: float = 0.0
    video_end_sec: float = 0.0
    duration_ms: int = 0


@dataclass
class TestContext:
    page: Page
    results_dir: Path
    report_stem: str
    results: List[TestResult] = field(default_factory=list)
    page_errors: List[str] = field(default_factory=list)
    video_record_start: float = 0.0
    number_offset: int = 0

    def __post_init__(self):
        self._last_test_end = self.video_record_start

    def record(self, group: str, name: str, status: str, detail: str = "", screenshot: bool = True):
        now = time.monotonic()
        start_sec = self._last_test_end - self.video_record_start
        end_sec = now - self.video_record_start
        self._last_test_end = now

        number = len(self.results) + 1 + self.number_offset
        shot_rel = ""

        if screenshot or status == STATUS_FAIL:
            img_dir, _ = results_asset_dirs(self.results_dir)
            img_dir.mkdir(parents=True, exist_ok=True)
            shot_name = f"{self.report_stem}_{number:03d}.png"
            shot_path = img_dir / shot_name
            try:
                self.page.screenshot(path=str(shot_path), full_page=False)
                shot_rel = f"assets/img/{shot_name}"
            except Exception as error:
                if status == STATUS_PASS:
                    status = STATUS_WARN
                detail = join_detail(detail, f"screenshot failed: {error}")

        result = TestResult(
            number=number,
            group=group,
            name=name,
            status=status,
            detail=detail,
            screenshot=shot_rel,
            video_start_sec=start_sec,
            video_end_sec=end_sec,
            duration_ms=int((end_sec - start_sec) * 1000),
        )
        self.results.append(result)
        return result

    def check(self, group: str, name: str, ok: bool, detail: str = "", screenshot: bool = True):
        self.record(group, name, STATUS_PASS if ok else STATUS_FAIL, detail, screenshot)

    def warn(self, group: str, name: str, detail: str, screenshot: bool = True):
        self.record(group, name, STATUS_WARN, detail, screenshot)


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def join_detail(*parts):
    return " | ".join(str(p) for p in parts if p)


def wait_briefly(seconds=0.25):
    time.sleep(seconds)


def results_asset_dirs(results_dir: Path):
    assets_dir = results_dir / "assets"
    return assets_dir / "img", assets_dir / "vid"


def prepare_results_dir(results_dir: Path):
    """Create result asset directories and clear generated media/reports."""
    results_dir.mkdir(parents=True, exist_ok=True)
    img_dir, vid_dir = results_asset_dirs(results_dir)

    for asset_dir in (img_dir, vid_dir):
        asset_dir.mkdir(parents=True, exist_ok=True)
        for path in asset_dir.iterdir():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()

    for pattern in ("*.html", "*.md", "*.png", "committrail_e2e_*.webm", "page@*.webm"):
        for path in results_dir.glob(pattern):
            if path.is_file() or path.is_symlink():
                path.unlink()

    return img_dir, vid_dir


@contextmanager
def suspended_path(path: Path):
    """Temporarily move a file/dir out of the way for the duration of a run."""
    backup_path = path.with_name(path.name + ".e2e_suspended")
    moved = False
    if path.exists():
        path.rename(backup_path)
        moved = True
    try:
        yield
    finally:
        if moved:
            backup_path.rename(path)


# ---------------------------------------------------------------------------
# Synthetic repo-folder fixtures
# ---------------------------------------------------------------------------

MINIMAL_GIT_FILES = {
    "HEAD": "ref: refs/heads/main\n",
    "config": "[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
    "description": "Unnamed repository; edit this file to name it.\n",
}


def write_minimal_git_dir(git_dir: Path):
    """Create a directory structure that *looks* like a .git folder for
    detection purposes, without needing a real, functioning repository."""
    git_dir.mkdir(parents=True, exist_ok=True)
    for name, contents in MINIMAL_GIT_FILES.items():
        (git_dir / name).write_text(contents, encoding="utf-8")
    (git_dir / "objects").mkdir(exist_ok=True)
    (git_dir / "refs" / "heads").mkdir(parents=True, exist_ok=True)


def make_repo_folder(base_dir: Path, name="my-repo", extra_files=("README.md",)):
    """Create <base_dir>/<name>/ containing a single .git folder plus a few
    ordinary project files, and return its path."""
    repo_dir = base_dir / name
    repo_dir.mkdir(parents=True, exist_ok=True)
    write_minimal_git_dir(repo_dir / ".git")
    for filename in extra_files:
        (repo_dir / filename).write_text("placeholder\n", encoding="utf-8")
    return repo_dir


def make_bare_git_dir(base_dir: Path, name=".git"):
    """Create a standalone .git folder (as if the user selected the .git
    folder itself rather than its parent) and return its path."""
    git_dir = base_dir / name
    write_minimal_git_dir(git_dir)
    return git_dir


def make_no_git_folder(base_dir: Path, name="not-a-repo"):
    """Create a folder with no .git directory anywhere inside it."""
    folder = base_dir / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "README.md").write_text("placeholder\n", encoding="utf-8")
    return folder


def make_multi_repo_folder(base_dir: Path, name="workspace", repo_count=2):
    """Create <base_dir>/<name>/ containing several sibling project folders,
    each with its own .git folder, and return the parent path."""
    parent = base_dir / name
    parent.mkdir(parents=True, exist_ok=True)
    for idx in range(repo_count):
        make_repo_folder(parent, name=f"project-{idx + 1}")
    return parent


# ---------------------------------------------------------------------------
# DOM query helpers
# ---------------------------------------------------------------------------

def status_text(page):
    return page.eval_on_selector("#status", "e => e.textContent.trim()")


def status_kind(page):
    return page.eval_on_selector(
        "#status",
        "e => e.classList.contains('error') ? 'error' : (e.classList.contains('success') ? 'success' : 'neutral')",
    )


def has_class(page, selector, class_name):
    return page.eval_on_selector(
        selector, "(e, cls) => e.classList.contains(cls)", class_name
    )


# ---------------------------------------------------------------------------
# Action helpers
# ---------------------------------------------------------------------------

def browse_for_folder(page, click_selector, folder_path):
    """Simulate the click-to-browse flow: click the drop zone, then supply a
    real directory path to the file chooser (Playwright reads it recursively
    and populates webkitRelativePath for each file, matching real browser
    behavior for <input webkitdirectory>)."""
    with page.expect_file_chooser() as chooser_info:
        page.click(click_selector)
    chooser_info.value.set_files(str(folder_path))


# ---------------------------------------------------------------------------
# Video clip extraction
# ---------------------------------------------------------------------------

def extract_video_clips(ctx: TestContext, full_video_path: str, results_dir: Path, stem: str):
    """Use ffmpeg to trim per-test video clips from the full session recording."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return

    for result in ctx.results:
        start = max(0.0, result.video_start_sec - 0.3)
        duration = max(0.5, (result.video_end_sec - result.video_start_sec) + 0.6)
        clip_name = f"{stem}_{result.number:03d}.webm"
        _, vid_dir = results_asset_dirs(results_dir)
        vid_dir.mkdir(parents=True, exist_ok=True)
        clip_path = vid_dir / clip_name
        try:
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss", f"{start:.3f}",
                    "-t", f"{duration:.3f}",
                    "-i", full_video_path,
                    "-filter:v", "setpts=2.0*PTS",
                    "-r", "12.5",
                    "-avoid_negative_ts", "make_zero",
                    str(clip_path),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            result.video_clip = f"assets/vid/{clip_name}"
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Result tallying
# ---------------------------------------------------------------------------

def result_counts(results):
    groups = []
    for r in results:
        if r.group not in groups:
            groups.append(r.group)
    counts = {g: {STATUS_PASS: 0, STATUS_WARN: 0, STATUS_FAIL: 0} for g in groups}
    for r in results:
        counts[r.group][r.status] += 1
    return groups, counts


# ---------------------------------------------------------------------------
# Combined report writers
# ---------------------------------------------------------------------------

def _badge_html(status):
    return f"<span class='badge {status.lower()}'>{status}</span>"


def _test_card_html(result: TestResult):
    media = ""
    if result.video_clip:
        fallback = f"<img src='{html.escape(result.screenshot)}' />" if result.screenshot else ""
        media = (
            f"<div class='video-wrap'>"
            f"<video src='{html.escape(result.video_clip)}' controls preload='metadata'>"
            f"{fallback}"
            f"</video></div>"
        )
    elif result.screenshot:
        media = f"<img src='{html.escape(result.screenshot)}' alt='screenshot' />"

    detail_html = f"<p class='detail'>{html.escape(result.detail)}</p>" if result.detail else ""

    return (
        f"<div class='test-card'>"
        f"<div class='test-header'>"
        f"<span class='test-label'>{result.number}. {html.escape(result.name)}</span>"
        f"{_badge_html(result.status)}"
        f"</div>"
        f"{detail_html}"
        f"{media}"
        f"</div><hr />"
    )


def _summary_table_html(groups, counts):
    header = "<tr><th>Group</th><th>PASS</th><th>WARN</th><th>FAIL</th></tr>"
    rows = "\n".join(
        f"<tr><td>{html.escape(g)}</td>"
        f"<td>{counts[g][STATUS_PASS]}</td>"
        f"<td>{counts[g][STATUS_WARN]}</td>"
        f"<td>{counts[g][STATUS_FAIL]}</td></tr>"
        for g in groups
    )
    return f"<table>{header}\n{rows}</table>"


def write_combined_report(
    e2e_ctx: TestContext,
    unit_ctx: Optional["TestContext"],
    results_dir: Path,
    stem: str,
):
    """Write combined HTML and Markdown reports covering e2e and unit test results."""
    all_results = list(e2e_ctx.results) + (list(unit_ctx.results) if unit_ctx else [])
    total = len(all_results)
    passed = sum(1 for r in all_results if r.status == STATUS_PASS)
    warned = sum(1 for r in all_results if r.status == STATUS_WARN)
    failed = sum(1 for r in all_results if r.status == STATUS_FAIL)

    e2e_groups, e2e_counts = result_counts(e2e_ctx.results)
    unit_groups, unit_counts = result_counts(unit_ctx.results) if unit_ctx else ([], {})

    _write_html_report(
        e2e_ctx, unit_ctx, e2e_groups, e2e_counts, unit_groups, unit_counts,
        total, passed, warned, failed, results_dir, stem,
    )
    _write_md_report(
        e2e_ctx, unit_ctx, e2e_groups, e2e_counts, unit_groups, unit_counts,
        total, passed, warned, failed, results_dir, stem,
    )
    return results_dir / f"{stem}.md", results_dir / f"{stem}.html"


def _write_html_report(
    e2e_ctx, unit_ctx, e2e_groups, e2e_counts, unit_groups, unit_counts,
    total, passed, warned, failed, results_dir, stem,
):
    ts = datetime.now().isoformat(timespec="seconds")

    e2e_summary = _summary_table_html(e2e_groups, e2e_counts) if e2e_groups else ""
    unit_summary = _summary_table_html(unit_groups, unit_counts) if unit_groups else ""

    def sections_html(ctx, groups):
        out = []
        for g in groups:
            cards = "".join(
                _test_card_html(r) for r in ctx.results if r.group == g
            )
            out.append(f"<h3>{html.escape(g)}</h3>{cards}")
        return "".join(out)

    e2e_sections = sections_html(e2e_ctx, e2e_groups)
    unit_sections = sections_html(unit_ctx, unit_groups) if unit_ctx else ""

    html_out = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>CommitTrail Test Report</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 32px; color: #172033; max-width: 1200px; margin: 32px auto; }}
    h1, h2 {{ color: #072c67; }}
    h3 {{ color: #1a3a6b; border-bottom: 1px solid #d7deea; padding-bottom: 4px; margin-top: 28px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0 20px; }}
    th, td {{ border: 1px solid #d7deea; padding: 8px 10px; text-align: right; }}
    th:first-child, td:first-child {{ text-align: left; }}
    th {{ background: #eef1f8; }}
    hr {{ border: 0; border-top: 1px solid #d7deea; margin: 20px 0; }}
    .test-card {{ margin: 12px 0 4px; }}
    .test-header {{ display: flex; justify-content: space-between; align-items: center; gap: 16px;
                    font-size: 1.05rem; font-weight: 600; padding: 6px 0; }}
    .test-label {{ flex: 1; }}
    .badge {{ border-radius: 4px; color: white; font-weight: 800; padding: 4px 12px;
              min-width: 60px; text-align: center; flex-shrink: 0; }}
    .pass {{ background: #16803c; }}
    .fail {{ background: #c81e1e; }}
    .warn {{ background: #b7791f; }}
    .detail {{ color: #444; font-size: 0.9rem; margin: 4px 0 8px; white-space: pre-wrap; }}
    img {{ max-width: 100%; border: 1px solid #d7deea; display: block; margin: 8px auto; }}
    .video-wrap {{ display: flex; justify-content: center; margin: 12px 0; }}
    .video-wrap video {{ width: 960px; max-width: 100%; border: 1px solid #d7deea; }}
    .overall {{ background: #f4f6fb; border: 1px solid #d7deea; border-radius: 6px; padding: 12px 16px; margin: 16px 0; }}
    .overall span {{ margin-right: 20px; font-weight: 600; }}
    .overall .p {{ color: #16803c; }}
    .overall .w {{ color: #b7791f; }}
    .overall .f {{ color: #c81e1e; }}
  </style>
</head>
<body>
  <h1>CommitTrail Test Report</h1>
  <p>Generated: {html.escape(ts)}</p>
  <div class='overall'>
    <span>Total: {total}</span>
    <span class='p'>&#10003; PASS: {passed}</span>
    <span class='w'>&#9888; WARN: {warned}</span>
    <span class='f'>&#10007; FAIL: {failed}</span>
  </div>

  <h2>E2E Test Summary</h2>
  {e2e_summary}

  {"<h2>Unit Test Summary</h2>" + unit_summary if unit_summary else ""}

  <hr />

  <h2>E2E Tests</h2>
  {e2e_sections}

  {"<h2>Unit Tests</h2>" + unit_sections if unit_sections else ""}
</body>
</html>
"""
    (results_dir / f"{stem}.html").write_text(html_out, encoding="utf-8")


def _md_badge(status):
    colors = {STATUS_PASS: "green", STATUS_FAIL: "red", STATUS_WARN: "goldenrod"}
    return f"<span style='float:right;color:{colors[status]};font-weight:bold'>{status}</span>"


def _write_md_report(
    e2e_ctx, unit_ctx, e2e_groups, e2e_counts, unit_groups, unit_counts,
    total, passed, warned, failed, results_dir, stem,
):
    ts = datetime.now().isoformat(timespec="seconds")
    lines = [
        "# CommitTrail Test Report",
        "",
        f"Generated: {ts}",
        "",
        f"**Total: {total}** &nbsp; ✓ PASS: {passed} &nbsp; ⚠ WARN: {warned} &nbsp; ✗ FAIL: {failed}",
        "",
        "## E2E Test Summary",
        "",
        "| Group | PASS | WARN | FAIL |",
        "|---|---:|---:|---:|",
    ]
    for g in e2e_groups:
        lines.append(f"| {g} | {e2e_counts[g][STATUS_PASS]} | {e2e_counts[g][STATUS_WARN]} | {e2e_counts[g][STATUS_FAIL]} |")

    if unit_groups:
        lines += [
            "",
            "## Unit Test Summary",
            "",
            "| Group | PASS | WARN | FAIL |",
            "|---|---:|---:|---:|",
        ]
        for g in unit_groups:
            lines.append(f"| {g} | {unit_counts[g][STATUS_PASS]} | {unit_counts[g][STATUS_WARN]} | {unit_counts[g][STATUS_FAIL]} |")

    lines += ["", "---", "", "## E2E Tests"]

    for g in e2e_groups:
        lines += ["", f"### {html.escape(g)}", ""]
        for r in [x for x in e2e_ctx.results if x.group == g]:
            lines.append(
                f"**{r.number}. {html.escape(r.name)}** {_md_badge(r.status)}"
            )
            if r.detail:
                lines += ["", html.escape(r.detail)]
            if r.video_clip:
                lines += ["", f"<video src='{r.video_clip}' controls width='960' style='display:block;margin:8px auto'></video>"]
            elif r.screenshot:
                lines += ["", f"![{r.number}. {r.name}]({r.screenshot})"]
            lines += ["", "---", ""]

    if unit_ctx and unit_groups:
        lines += ["## Unit Tests"]
        for g in unit_groups:
            lines += ["", f"### {html.escape(g)}", ""]
            for r in [x for x in unit_ctx.results if x.group == g]:
                lines.append(
                    f"**{r.number}. {html.escape(r.name)}** {_md_badge(r.status)}"
                )
                if r.detail:
                    lines += ["", html.escape(r.detail)]
                if r.screenshot:
                    lines += ["", f"![{r.number}. {r.name}]({r.screenshot})"]
                lines += ["", "---", ""]

    (results_dir / f"{stem}.md").write_text("\n".join(lines), encoding="utf-8")
