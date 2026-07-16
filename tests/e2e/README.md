# End-to-end + Unit test driver

`drive_flow.py` is the single entry point. It launches the real app in headless
Chromium (Playwright), records a per-test WebM video via ffmpeg, runs the full
e2e flow, then runs JavaScript unit tests against a minimal test harness page.
Both result sets are combined into a single timestamped HTML + Markdown report
in `results/`.

## One-time setup

```bash
python3 -m venv .venv
.venv/bin/pip install playwright
.venv/bin/python -m playwright install chromium
```

ffmpeg must be on `$PATH` for per-test video clips (`apt install ffmpeg` on
Ubuntu). Without it the run still completes — it just falls back to screenshots.

## Run

```bash
.venv/bin/python tests/e2e/drive_flow.py
```

It automatically starts a background static file server on a free port. Flags:
- `--url` — app URL (default: start a local server and use it)
- `--headed` — run with a visible browser window

Reports are written to `results/` (e.g. `results/committrail_e2e_20260716-120000.html`).
Screenshots go to `results/assets/img/`, WebM clips to `results/assets/vid/`.
Both are cleared at the start of each run. The directory is tracked but its
contents are git-ignored.

Synthetic repo-folder fixtures (directories with a minimal `.git` structure,
built by `helpers.make_repo_folder` / `make_bare_git_dir` / `make_no_git_folder`
/ `make_multi_repo_folder`) are generated fresh under `tests/test_data/` on
each run.

## Commit-time regression gate

This repository includes a tracked Git hook in `.githooks/pre-commit`. Enable it
once per clone:

```bash
git config core.hooksPath .githooks
```

After it is enabled, `git commit` runs the full e2e + unit regression driver.
If your Playwright environment is not at `.venv/bin/python`, set
`COMMITTRAIL_TEST_PYTHON` to the Python executable that has Playwright installed.

```bash
tail -f tests/e2e/results/pre_commit_latest.log
```

## File layout

```
tests/
├── e2e/
│   ├── drive_flow.py       ← entry point
│   ├── helpers.py           ← TestContext, fixtures, report writers
│   ├── tests_dropzone.py    ← drop zone / browse / GitHub URL form tests
│   └── results/
├── unit/
│   ├── run_unit_tests.py    ← unit test orchestrator
│   ├── test_harness.html    ← minimal page loading app.js + test utils
│   ├── test_utils.js        ← mock FileSystemEntry/FileList builders
│   └── cases/
│       ├── unit_tests_gitdir_scan.py   ← findGitDirsInEntry / resolveDroppedGitDirs
│       ├── unit_tests_browsed.py       ← resolveBrowsedGitDirs
│       ├── unit_tests_classify.py      ← classifyGitDirs
│       └── unit_tests_url.py           ← parseGithubRepoUrl
└── test_data/
```

## What it checks

### E2E — Page load
- Landing page loads with the drop zone and URL form present
- No uncaught JavaScript errors

### E2E — Browse flow
- Browsing a folder containing exactly one `.git` directory reports success
- Browsing a folder with no `.git` directory shows an error
- Browsing a folder containing multiple `.git` directories (sibling repos)
  shows a "multiple" error
- Browsing a `.git` folder directly (not its parent) reports success
- Pressing Enter while the drop zone is focused opens the file chooser

### E2E — Drag visuals
- `dragover` adds the `drag-over` class; `dragleave` removes it

### E2E — GitHub URL form
- A valid `https://github.com/owner/repo` URL reports success
- Invalid, empty, and non-github.com URLs each show a clear error

### Unit — Dropped-folder scanning (`window.CommitTrail`)
- `.git` dropped directly, `.git` one level deep, `.git` nested two levels
  deep, no `.git` anywhere, two separately dropped repos, and a workspace
  folder containing multiple sibling repos

### Unit — Browsed-folder scanning
- `resolveBrowsedGitDirs` against mock `webkitRelativePath` lists for the
  same shapes as above

### Unit — classifyGitDirs / parseGithubRepoUrl
- Pure decision and URL-parsing logic across valid and invalid inputs
