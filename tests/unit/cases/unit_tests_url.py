#!/usr/bin/env python3
"""Unit tests for app.js's parseGithubRepoUrl pure function."""

GROUP = "Unit / parseGithubRepoUrl"


def _parse(page, value):
    return page.evaluate(
        """(value) => {
          try {
            return { ok: true, result: window.CommitTrail.parseGithubRepoUrl(value) };
          } catch (error) {
            return { ok: false, message: error.message };
          }
        }""",
        value,
    )


def run_url_tests(ctx):
    page = ctx.page

    outcome = _parse(page, "https://github.com/owner/repo")
    ctx.check(GROUP, "Plain owner/repo URL parses", outcome["ok"] and outcome["result"] == {
        "owner": "owner", "repo": "repo",
    }, detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "https://github.com/owner/repo.git")
    ctx.check(GROUP, "Trailing .git suffix is stripped", outcome["ok"] and outcome["result"]["repo"] == "repo",
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "https://www.github.com/owner/repo")
    ctx.check(GROUP, "www.github.com host is accepted", outcome["ok"] and outcome["result"]["owner"] == "owner",
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "https://github.com/owner/repo/tree/main")
    ctx.check(GROUP, "Extra path segments after owner/repo are ignored",
               outcome["ok"] and outcome["result"] == {"owner": "owner", "repo": "repo"},
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "")
    ctx.check(GROUP, "Empty input is rejected with a clear message",
               not outcome["ok"] and "Enter a GitHub" in outcome["message"],
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "not a url")
    ctx.check(GROUP, "Unparseable input is rejected",
               not outcome["ok"] and "valid URL" in outcome["message"],
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "https://gitlab.com/owner/repo")
    ctx.check(GROUP, "Non-github.com hosts are rejected",
               not outcome["ok"] and "github.com" in outcome["message"],
               detail=f"got {outcome!r}", screenshot=False)

    outcome = _parse(page, "https://github.com/owner")
    ctx.check(GROUP, "Missing repo segment is rejected",
               not outcome["ok"] and "owner/repo" in outcome["message"],
               detail=f"got {outcome!r}", screenshot=False)
