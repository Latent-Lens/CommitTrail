#!/usr/bin/env python3
"""Unit tests for app.js's directory-scanning logic:
findGitDirsInEntry / resolveDroppedGitDirs, exercised against mock
FileSystemEntry trees built by test_utils.js."""

GROUP = "Unit / Dropped-folder scanning"


def run_gitdir_scan_tests(ctx):
    page = ctx.page

    # A single top-level entry that is itself named ".git".
    names = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const gitEntry = u.makeMockDirEntry('.git', []);
          const items = [u.makeMockDataTransferItem(gitEntry)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.map(d => d.name);
        }"""
    )
    ctx.check(GROUP, "Dropping the .git folder directly is recognized", names == [".git"],
               detail=f"got {names!r}", screenshot=False)

    # A project folder containing a .git child one level down.
    names = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const project = u.makeMockDirEntry('my-repo', [
            u.makeMockDirEntry('.git', []),
            u.makeMockFileEntry('README.md'),
          ]);
          const items = [u.makeMockDataTransferItem(project)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.map(d => d.name);
        }"""
    )
    ctx.check(GROUP, "Project folder containing .git is recognized", names == [".git"],
               detail=f"got {names!r}", screenshot=False)

    # .git nested two levels deep.
    names = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const inner = u.makeMockDirEntry('nested', [u.makeMockDirEntry('.git', [])]);
          const outer = u.makeMockDirEntry('outer', [inner]);
          const items = [u.makeMockDataTransferItem(outer)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.map(d => d.name);
        }"""
    )
    ctx.check(GROUP, "Nested .git two levels deep is found", names == [".git"],
               detail=f"got {names!r}", screenshot=False)

    # No .git anywhere.
    count = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const folder = u.makeMockDirEntry('plain-folder', [u.makeMockFileEntry('a.txt')]);
          const items = [u.makeMockDataTransferItem(folder)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.length;
        }"""
    )
    ctx.check(GROUP, "Folder with no .git yields zero matches", count == 0,
               detail=f"got {count}", screenshot=False)

    # Two top-level dropped folders, each with its own .git.
    count = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const repoA = u.makeMockDirEntry('repo-a', [u.makeMockDirEntry('.git', [])]);
          const repoB = u.makeMockDirEntry('repo-b', [u.makeMockDirEntry('.git', [])]);
          const items = [u.makeMockDataTransferItem(repoA), u.makeMockDataTransferItem(repoB)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.length;
        }"""
    )
    ctx.check(GROUP, "Two dropped repos yield two .git matches", count == 2,
               detail=f"got {count}", screenshot=False)

    # A single dropped workspace folder containing multiple sibling repos.
    count = page.evaluate(
        """async () => {
          const u = window.CommitTrailTestUtils;
          const projectA = u.makeMockDirEntry('project-a', [u.makeMockDirEntry('.git', [])]);
          const projectB = u.makeMockDirEntry('project-b', [u.makeMockDirEntry('.git', [])]);
          const workspace = u.makeMockDirEntry('workspace', [projectA, projectB]);
          const items = [u.makeMockDataTransferItem(workspace)];
          const dirs = await window.CommitTrail.resolveDroppedGitDirs(items);
          return dirs.length;
        }"""
    )
    ctx.check(GROUP, "Workspace with sibling repos yields multiple .git matches", count == 2,
               detail=f"got {count}", screenshot=False)
