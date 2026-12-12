# AGENTS.md

Rubisco is a Python CLI toolchain ("C+++ Repository Utilities") that drives
projects through YAML workflows. Every source file starts with the GPL-3.0
header; keep it when adding files.

## Setup

```bash
uv pip install --system . ".[dev]" ".[ruff]"   # what CI does
```

`dev` and `ruff` are separate extras. The pyproject comment is real: add tooling
with `uv add --optional dev`, **not** `uv add --dev`. Python >= 3.12 (CI lints
3.12/3.13/3.14).

## Commands

These are not argparse subcommands in the usual sense: every file in
`.rubisco/workflows/` is auto-mounted as a CLI command named after its stem.
So the commands work only when run from the repo root.

| Command | What it does |
| --- | --- |
| `python -m rubisco lint` | `ruff check rubisco` (ALL rules, 80 cols) → `pylint` → `pyright --level=warning` |
| `python -m rubisco test` | `pytest -v` (full suite runs in seconds, no services needed) |
| `python -m rubisco build` | hatchling + `python -m build --wheel` into `dist/` |
| `python -m rubisco pot` / `po` | xgettext / msgfmt; needs system gettext tools, MOs go to `.bindir/res/locale` |
| `python -m rubisco clean`, `pack-exts` | remove build artifacts; pack every `extensions/*` into `.rubp` files |

Single test (pytest is configured in `pytest.ini` with `pythonpath = .`):
`python -m pytest tests/rubisco_tests/lib/test_version.py -k <name>`.
Test packages mirror `rubisco/` (`tests/rubisco_tests/kernel/...`).

Lint only covers `rubisco/**/*.py`. Extensions have their own ruff config:
`ruff check extensions/<name> --config extensions/<name>/ruff.toml` (targets
py311, unlike the root py312).

## Architecture

- `rubisco/kernel/` — config loader, command event FS (CEFS), workflow engine.
- `rubisco/kernel/command_event/` — commands are virtual files: register with
  `EventPath("/ext/list").mkfile(...)`, not by adding a CLI parser branch.
- `rubisco/kernel/workflow/steps/` — workflow step types (`mkdir`, `glob`,
  `matrix`, `remove`, ...); each step is a `Step` subclass with `init()`/`run()`.
- `rubisco/cli/` — argparse bridge, output/i18n plumbing, entrypoint
  `rubisco.cli.main.main:main` (also `python -m rubisco`).
- `rubisco/shared/api/` — the only stable API for extensions. Extension code
  must import from here, never from `rubisco.kernel` internals.
- `rubisco/envutils/` — isolated venvs per workspace/user/global scope, their
  SQLite extension DB and lock files.
- `extensions/` — built-in extensions shipped as RuBP packages.

`RUConfiguration` (used for `repo.json`, workflow YAML, `.rubisco/config.json`)
dispatches on suffix (`.json`/`.json5` → JSON5, `.toml`/`.cfg`/`.ini`, `.yml`),
merges an `includes` list, then overlays a sibling `<file>.d/` directory.

## Extensions

Source layouts are not discovered automatically; only installed RuBP packages
load. `.rubisco/extensions/` is gitignored, so a fresh checkout still picks up
extensions from the user/global env (e.g. `rubisco ext list` shows `user`
installs that may be stale relative to `extensions/`).

Each extension environment directory contains
`env/<implementation>-<major>.<minor>-<platform>/` (a venv per interpreter, e.g.
`cpython-3.14-linux-x86_64`), `modules/` (installed extension modules, shared
across Python versions), and `rubisco.db`/`venv.lock` at its root. Requirements stored
in the DB are reinstalled when a venv for a new Python version is first created;
old layouts with the venv directly at the root are ignored, not migrated.

- Module layout: `extensions/<pkg>/<import_name>/__init__.py` must expose a
  module-level `instance` implementing `IRUExtension`.
- Declare CLI hooks in `hooks.json` / metadata in `repo.json` (`includes` pulls
  in `hooks.json`); the hook name becomes the subcommand.
- To test an extension change you must repack and install it, not just edit the
  directory: `python -m rubisco pack-exts`, then
  `python -m rubisco ext install dist/<name>-<version>.rubp -u` (or `-w`).

## i18n

All user-facing strings are wrapped in `_()` from `rubisco.lib.l10n`. New
messages require regenerating `po/rubisco.pot` and merging it into the `.po`
files (`make -C po update-po`); `python -m rubisco po` only compiles MOs. Only
`po/en_US.po` and `po/zh_CN.po` are maintained in-tree.

## Conventions

- Ruff runs ALL rules at 80 columns; pylint allows 100. Docstrings are required
  on public functions (D rules) — follow the Google style already used.
- Type hints everywhere (`from __future__ import annotations`), runtime checks
  via `beartype` and `rubisco.lib.typecheck.get_dict_check`.
- Keep code cross-platform: CI runs Linux, macOS, Windows, MSYS2, FreeBSD,
  OpenBSD and NetBSD. Use `pathlib` and `os.name` branches, not POSIX shell
  assumptions.
