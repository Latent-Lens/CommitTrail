#!/usr/bin/env python3
"""E2E tests for the CommitTrail landing page: the drop zone / browse flow
and the GitHub URL form."""

from pathlib import Path

from helpers import (
    browse_for_folder,
    has_class,
    make_bare_git_dir,
    make_multi_repo_folder,
    make_no_git_folder,
    make_repo_folder,
    status_kind,
    status_text,
    wait_briefly,
)

GROUP_LOAD = "E2E / Page load"
GROUP_BROWSE = "E2E / Browse flow"
GROUP_DRAG = "E2E / Drag visuals"
GROUP_URL = "E2E / GitHub URL form"


def run_dropzone_tests(ctx, app_url: str, fixtures_dir: Path):
    page = ctx.page

    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    page.goto(app_url)
    page.wait_for_selector("#drop-zone")
    ctx.check(GROUP_LOAD, "Landing page loads with drop zone and URL form",
               page.query_selector("#drop-zone") is not None
               and page.query_selector("#url-form") is not None)

    ctx.check(GROUP_LOAD, "No uncaught JS errors on load", len(page_errors) == 0,
               detail="; ".join(page_errors))

    # --- Browse flow -------------------------------------------------------

    repo_dir = make_repo_folder(fixtures_dir, name="my-repo")
    browse_for_folder(page, "#drop-zone", repo_dir)
    wait_briefly(0.3)
    ctx.check(GROUP_BROWSE, "Browsing a folder with one .git shows success",
               status_kind(page) == "success" and "my-repo" in status_text(page),
               detail=status_text(page))

    no_git_dir = make_no_git_folder(fixtures_dir, name="not-a-repo")
    browse_for_folder(page, "#drop-zone", no_git_dir)
    wait_briefly(0.3)
    ctx.check(GROUP_BROWSE, "Browsing a folder with no .git shows an error",
               status_kind(page) == "error" and "No .git" in status_text(page),
               detail=status_text(page))

    multi_dir = make_multi_repo_folder(fixtures_dir, name="workspace", repo_count=2)
    browse_for_folder(page, "#drop-zone", multi_dir)
    wait_briefly(0.3)
    ctx.check(GROUP_BROWSE, "Browsing a folder with multiple .git dirs shows an error",
               status_kind(page) == "error" and "Multiple" in status_text(page),
               detail=status_text(page))

    bare_git = make_bare_git_dir(fixtures_dir, name=".git")
    browse_for_folder(page, "#drop-zone", bare_git)
    wait_briefly(0.3)
    ctx.check(GROUP_BROWSE, "Browsing a .git folder directly shows success",
               status_kind(page) == "success",
               detail=status_text(page))

    # --- Keyboard activation -------------------------------------------------

    page.focus("#drop-zone")
    with page.expect_file_chooser() as chooser_info:
        page.keyboard.press("Enter")
    ctx.check(GROUP_BROWSE, "Enter on focused drop zone opens the file chooser",
               chooser_info.value is not None)

    # --- Drag visuals (no real filesystem entries needed) -------------------

    page.evaluate(
        """() => {
          const zone = document.getElementById('drop-zone');
          const transfer = new DataTransfer();
          zone.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: transfer }));
        }"""
    )
    ctx.check(GROUP_DRAG, "dragover adds the drag-over class", has_class(page, "#drop-zone", "drag-over"))

    page.evaluate(
        """() => {
          const zone = document.getElementById('drop-zone');
          zone.dispatchEvent(new DragEvent('dragleave', { bubbles: true, cancelable: true }));
        }"""
    )
    ctx.check(GROUP_DRAG, "dragleave removes the drag-over class", not has_class(page, "#drop-zone", "drag-over"))

    # --- GitHub URL form -----------------------------------------------------

    page.fill("#repo-url", "https://github.com/octocat/Hello-World")
    page.click("#url-submit")
    wait_briefly(0.2)
    ctx.check(GROUP_URL, "Valid GitHub URL shows success",
               status_kind(page) == "success" and "octocat/Hello-World" in status_text(page),
               detail=status_text(page))

    page.fill("#repo-url", "not a url")
    page.click("#url-submit")
    wait_briefly(0.2)
    ctx.check(GROUP_URL, "Invalid URL text shows an error",
               status_kind(page) == "error",
               detail=status_text(page))

    page.fill("#repo-url", "")
    page.click("#url-submit")
    wait_briefly(0.2)
    ctx.check(GROUP_URL, "Empty URL submission shows an error",
               status_kind(page) == "error" and "Enter a GitHub" in status_text(page),
               detail=status_text(page))

    page.fill("#repo-url", "https://gitlab.com/owner/repo")
    page.click("#url-submit")
    wait_briefly(0.2)
    ctx.check(GROUP_URL, "Non-GitHub URL shows an error",
               status_kind(page) == "error" and "github.com" in status_text(page),
               detail=status_text(page))
