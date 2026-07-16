#!/usr/bin/env python3
"""Unit tests for app.js's classifyGitDirs pure decision function."""

GROUP = "Unit / classifyGitDirs"


def run_classify_tests(ctx):
    page = ctx.page

    result = page.evaluate("() => window.CommitTrail.classifyGitDirs([])")
    ctx.check(GROUP, "Zero matches classify as 'none'", result["status"] == "none",
               detail=f"got {result!r}", screenshot=False)

    result = page.evaluate(
        """() => {
          const entry = { name: '.git' };
          return window.CommitTrail.classifyGitDirs([entry], 'my-repo');
        }"""
    )
    ctx.check(GROUP, "One match classifies as 'ok' and carries the repo label",
               result["status"] == "ok" and "my-repo" in result["message"],
               detail=f"got {result!r}", screenshot=False)

    result = page.evaluate(
        """() => {
          const entries = [{ name: 'a' }, { name: 'b' }];
          return window.CommitTrail.classifyGitDirs(entries);
        }"""
    )
    ctx.check(GROUP, "Multiple matches classify as 'multiple' and mention the count",
               result["status"] == "multiple" and "2" in result["message"],
               detail=f"got {result!r}", screenshot=False)
