---
name: dev-env-preflight
description: "Verify that git, the GitHub CLI (gh), uv, and a uv-managed Python 3.14 are installed, configured, and authenticated before doing repo or Python project work. Use this skill at the start of a session, when the user asks to check, verify, or troubleshoot their git, GitHub, uv, or Python setup, and whenever a git push, git fetch, gh pr create, uv command, or other gh command fails with an authentication, credential, or \"command not found\" error. Make sure to use it even if the user only says things like \"is my setup OK?\", \"can I push?\", \"why can't I open a PR?\", or \"is Python set up?\". Read-only: it reports problems and gives fix commands, but never installs software or logs in."
---

# Dev environment preflight (git, GitHub CLI, uv, Python)

Run a short set of read-only checks and report pass/fail. Do not fix anything.

**Target Python minor version: 3.14.** To check a different minor version later (for example 3.15), change `3.14` in check 7 and in the fix commands below.

## Ground rules

- **Read-only.** Run only the commands listed below. Do not install packages or Python versions, edit git config, change remotes, or push anything.
- **Never run `gh auth login`, `gh auth refresh`, or `gh auth setup-git`.** Authentication involves tokens or a browser flow, so the user must do it themselves. Give them the command and stop.
- **Never run `uv python install`, `uv self update`, or any installer script.** Give the user the command and stop.
- **Never print secrets.** Do not use `--show-token` and do not echo `GITHUB_TOKEN` or any credential. If a command's output contains a token, redact it in your report.
- **Don't guess.** If a command fails, report the actual error text. Do not assume the cause.

## Checks

Run these in order. If a check fails, still run the later checks that don't depend on it, so the user gets the full picture in one pass. Checks 6 and 7 depend on uv: if uv is missing, mark check 7 SKIPPED.

1. **git installed:** `git --version`
2. **git identity:** `git config --get user.name` and `git config --get user.email`. Both must return a value, or commits will fail or be misattributed.
3. **gh installed:** `gh --version`
4. **gh authenticated:** `gh auth status`. Confirm that it shows a logged-in account on the expected host (usually github.com). Note which account is active. If the output lists token scopes, note whether `repo` is among them, since PR creation needs it.
5. **Remote reachable** (only if the current directory is a git repository, check with `git rev-parse --is-inside-work-tree`):
   - `git remote -v` to show configured remotes
   - `GIT_TERMINAL_PROMPT=0 git ls-remote --heads origin` to test credentials against the real remote. The environment variable makes git fail instead of hanging on a password prompt.
   - If not in a repository, mark this check SKIPPED and say why. If there is no `origin` remote, report that instead of failing.
6. **uv installed:** `uv --version`
7. **Managed Python 3.14.x:** `uv python list --only-installed --python-preference only-managed 3.14`
   - Use `--python-preference only-managed` rather than `--managed-python`. If the user has `UV_PYTHON_PREFERENCE` set, uv rejects `--managed-python` ("cannot be used with `--python-preference`"), but an explicit `--python-preference` flag overrides the environment variable, so these commands work whether or not it is set.
   - PASS if at least one 3.14.x entry is listed. Report the exact version(s).
   - If the output is empty, also run `uv python list --only-installed --python-preference system 3.14`, which lists both uv-managed and other installations regardless of `UV_PYTHON_PREFERENCE`. If that shows a 3.14.x entry that is not uv-managed (for example one from the OS or another tool), report FAIL with the detail "3.14 found, but not uv-managed". If it is also empty, report FAIL with the detail "no 3.14 installed".

## Report format

Finish with a short summary table:

| Check | Result | Detail |
|---|---|---|
| git installed | PASS / FAIL | version, or the error |
| git identity | PASS / FAIL | name and email, or which is missing |
| gh installed | PASS / FAIL | version, or the error |
| gh authenticated | PASS / FAIL | account and host, or the error |
| Remote reachable | PASS / FAIL / SKIPPED | remote URL, or the error |
| uv installed | PASS / FAIL | version, or the error |
| Managed Python 3.14.x | PASS / FAIL / SKIPPED | exact version, or what was found instead |

Then, for each FAIL, give the exact fix command for the user to run themselves (see below). End by asking them to tell you when they've run it so you can re-check. If everything passes, say so in one line and carry on with the user's task.

## Fix commands to suggest (the user runs these)

| Problem | macOS | Windows | Linux (Debian/Ubuntu) |
|---|---|---|---|
| git missing | `brew install git` | `winget install Git.Git` | `sudo apt-get install git` |
| gh missing | `brew install gh` | `winget install GitHub.cli` | See https://github.com/cli/cli#installation (may need the GitHub CLI apt repo) |
| uv missing | `brew install uv` | `winget install --id=astral-sh.uv -e` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` (official installer) |

- **Identity missing:** `git config --global user.name "Your Name"` and `git config --global user.email "you@example.com"`
- **Not logged in to gh, or token expired:** `gh auth login`
- **gh logged in but git push still fails:** `gh auth setup-git` (configures git to use gh's credentials), then re-run the remote check
- **Missing `repo` scope:** `gh auth refresh -s repo`
- **Wrong account active:** `gh auth switch`
- **No managed Python 3.14 (any platform, once uv is installed):** `uv python install 3.14`, then re-run check 7

## Remote and SSH sessions

If the work is happening on a remote machine (for example an SSH session), run the checks on that machine, not the local one. Git, gh, and uv must be installed there, and git and gh must be authenticated there, because commits, pushes, `gh pr create`, and Python environments all run on the remote host.
