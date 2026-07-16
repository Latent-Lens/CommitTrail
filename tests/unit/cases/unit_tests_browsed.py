#!/usr/bin/env python3
"""Unit tests for app.js's resolveBrowsedGitDirs, exercised against mock
FileList-shaped arrays with webkitRelativePath entries."""

GROUP = "Unit / Browsed-folder scanning"


def run_browsed_tests(ctx):
    page = ctx.page

    prefixes = page.evaluate(
        """() => {
          const u = window.CommitTrailTestUtils;
          const files = [
            u.makeMockFile('my-repo/.git/HEAD'),
            u.makeMockFile('my-repo/.git/config'),
            u.makeMockFile('my-repo/README.md'),
          ];
          return window.CommitTrail.resolveBrowsedGitDirs(files);
        }"""
    )
    ctx.check(GROUP, "Selected project folder yields one .git prefix", prefixes == ["my-repo/.git"],
               detail=f"got {prefixes!r}", screenshot=False)

    prefixes = page.evaluate(
        """() => {
          const u = window.CommitTrailTestUtils;
          const files = [
            u.makeMockFile('.git/HEAD'),
            u.makeMockFile('.git/config'),
          ];
          return window.CommitTrail.resolveBrowsedGitDirs(files);
        }"""
    )
    ctx.check(GROUP, "Selecting the .git folder directly yields one prefix", prefixes == [".git"],
               detail=f"got {prefixes!r}", screenshot=False)

    prefixes = page.evaluate(
        """() => {
          const u = window.CommitTrailTestUtils;
          const files = [
            u.makeMockFile('plain-folder/README.md'),
            u.makeMockFile('plain-folder/src/index.js'),
          ];
          return window.CommitTrail.resolveBrowsedGitDirs(files);
        }"""
    )
    ctx.check(GROUP, "Folder with no .git yields no prefixes", prefixes == [],
               detail=f"got {prefixes!r}", screenshot=False)

    prefixes = page.evaluate(
        """() => {
          const u = window.CommitTrailTestUtils;
          const files = [
            u.makeMockFile('workspace/project-a/.git/HEAD'),
            u.makeMockFile('workspace/project-b/.git/HEAD'),
          ];
          return window.CommitTrail.resolveBrowsedGitDirs(files);
        }"""
    )
    ctx.check(GROUP, "Workspace with sibling repos yields two prefixes", sorted(prefixes) == [
        "workspace/project-a/.git", "workspace/project-b/.git",
    ], detail=f"got {prefixes!r}", screenshot=False)
