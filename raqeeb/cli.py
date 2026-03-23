"""CLI entry point for raqeeb."""

from __future__ import annotations

import argparse
import sys
from typing import NoReturn

from raqeeb.checks import Issue, Severity
from raqeeb.display import (
    CHECK_CATEGORIES,
    console,
    display_explain,
    display_json,
    display_report,
    display_scan,
)

# ── .raqeebrc default content ────────────────────────────────────

RAQEEBRC = """\
# raqeeb configuration
severity: warning
checks:
  - missing_dir_rtl
  - missing_lang_ar
  - hardcoded_ltr
  - physical_css_properties
  - text_align_left
  - float_left_right
  - fixed_width_overflow
  - bidi_isolation
  - number_rendering
  - missing_unicode_bidi
  - missing_arabic_font
  - small_font_for_arabic
  - line_height_too_tight
  - placeholder_latin
  - alt_text_missing_arabic
  - meta_description_not_arabic
  - input_direction
  - table_direction
"""

GITHUB_ACTION = """\
name: raqeeb
on: [push, pull_request]
jobs:
  rtl-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.x"
      - run: pip install raqeeb
      - run: raqeeb scan --severity warning
"""


# ── Severity parsing ──────────────────────────────────────────────

_SEVERITY_MAP: dict[str, Severity] = {
    "error": Severity.ERROR,
    "warning": Severity.WARNING,
    "info": Severity.INFO,
}


# ── Fix patterns ──────────────────────────────────────────────────

import re

_FIX_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    # Add dir="rtl" to <html> that lacks it
    (re.compile(r"<html(?![^>]*\bdir\b)([^>]*)>", re.IGNORECASE), r'<html dir="rtl"\1>', "Add dir=\"rtl\" to <html>"),
    # Add lang="ar" to <html> that lacks it
    (re.compile(r"<html(?![^>]*\blang\b)([^>]*)>", re.IGNORECASE), r'<html lang="ar"\1>', "Add lang=\"ar\" to <html>"),
    # text-align: left -> text-align: start
    (re.compile(r"text-align:\s*left", re.IGNORECASE), "text-align: start", "Replace text-align: left with start"),
    # margin-left -> margin-inline-start
    (re.compile(r"margin-left", re.IGNORECASE), "margin-inline-start", "Replace margin-left with margin-inline-start"),
    # margin-right -> margin-inline-end
    (re.compile(r"margin-right", re.IGNORECASE), "margin-inline-end", "Replace margin-right with margin-inline-end"),
    # padding-left -> padding-inline-start
    (re.compile(r"padding-left", re.IGNORECASE), "padding-inline-start", "Replace padding-left with padding-inline-start"),
    # padding-right -> padding-inline-end
    (re.compile(r"padding-right", re.IGNORECASE), "padding-inline-end", "Replace padding-right with padding-inline-end"),
]


def _apply_fixes(content: str) -> tuple[str, list[str]]:
    """Apply all auto-fix patterns to *content*.

    Returns a tuple of (fixed_content, list_of_descriptions).
    """
    descriptions: list[str] = []
    for pattern, replacement, desc in _FIX_PATTERNS:
        new_content = pattern.sub(replacement, content)
        if new_content != content:
            descriptions.append(desc)
            content = new_content
    return content, descriptions


# ── Subcommand handlers ──────────────────────────────────────────


def _cmd_scan(args: argparse.Namespace) -> int:
    """Run the scan subcommand."""
    from raqeeb.scanner import scan_directory, scan_file

    min_severity = _SEVERITY_MAP[args.severity]
    all_issues: list[Issue] = []

    for path_str in args.paths:
        from pathlib import Path

        path = Path(path_str)
        if path.is_dir():
            results = scan_directory(path)
        elif path.is_file():
            results = [scan_file(path)]
        else:
            console.print(f"[yellow]Skipping {path_str}: not a file or directory[/yellow]")
            continue

        for result in results:
            for issue in result.issues:
                if issue.severity >= min_severity:
                    # Filter by check names if specified
                    if args.checks:
                        checks = _parse_checks(args.checks)
                        if issue.check not in checks:
                            continue
                    all_issues.append(issue)

    if args.json:
        display_json(all_issues)
    else:
        display_scan(all_issues)

    errors = [i for i in all_issues if i.severity == Severity.ERROR]
    return 1 if errors else 0


def _cmd_url(args: argparse.Namespace) -> int:
    """Run the url subcommand -- scan a live URL."""
    from raqeeb.scanner import scan_url

    min_severity = _SEVERITY_MAP[args.severity]
    result = scan_url(args.url)

    issues = [i for i in result.issues if i.severity >= min_severity]

    if args.json:
        display_json(issues)
    else:
        display_scan(issues)

    errors = [i for i in issues if i.severity == Severity.ERROR]
    return 1 if errors else 0


def _cmd_report(args: argparse.Namespace) -> int:
    """Run the report subcommand -- detailed RTL quality report."""
    from pathlib import Path
    from raqeeb.scanner import scan_directory, scan_file

    all_issues: list[Issue] = []

    for path_str in args.paths:
        path = Path(path_str)
        if path.is_dir():
            results = scan_directory(path)
        elif path.is_file():
            results = [scan_file(path)]
        else:
            continue

        for result in results:
            all_issues.extend(result.issues)

    total_checks = sum(len(checks) for checks in CHECK_CATEGORIES.values())
    display_report(all_issues, total_checks)
    return 0


def _cmd_fix(args: argparse.Namespace) -> int:
    """Run the fix subcommand -- auto-fix RTL issues."""
    from pathlib import Path
    from raqeeb.scanner import DEFAULT_EXTENSIONS

    changed: list[tuple[str, str, str, list[str]]] = []  # (path, original, fixed, descriptions)

    for path_str in args.paths:
        path = Path(path_str)
        if path.is_file():
            files = [path]
        elif path.is_dir():
            files = sorted(
                f for f in path.rglob("*")
                if f.is_file() and f.suffix.lower() in DEFAULT_EXTENSIONS
            )
        else:
            continue

        for filepath in files:
            try:
                original = filepath.read_text(encoding="utf-8", errors="replace")
            except (OSError, PermissionError):
                continue

            fixed, descriptions = _apply_fixes(original)
            if fixed != original:
                changed.append((str(filepath), original, fixed, descriptions))

    if not changed:
        console.print("[green]No fixable issues found.[/green]")
        return 0

    # Show what would change
    for filepath, _original, _fixed, descriptions in changed:
        console.print(f"\n[bold]{filepath}[/bold]")
        for desc in descriptions:
            console.print(f"  [dim]{desc}[/dim]")

    if not args.yes:
        console.print(f"\n[bold]{len(changed)} file(s) would be modified.[/bold]")
        try:
            answer = console.input("\n[bold]Apply these fixes? [y/N] [/bold]")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            console.print("[dim]Aborted.[/dim]")
            return 0

    # Actually write fixes
    from pathlib import Path as P

    for filepath, _original, fixed, _descriptions in changed:
        P(filepath).write_text(fixed, encoding="utf-8")

    console.print(f"[green]Fixed {len(changed)} file(s).[/green]")
    return 0


def _cmd_explain(_args: argparse.Namespace) -> int:
    """Run the explain subcommand -- explain all RTL checks."""
    display_explain()
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    """Run the init subcommand -- generate config files."""
    import pathlib

    wrote_something = False

    if args.type in (None, "config"):
        path = pathlib.Path(".raqeebrc")
        if path.exists() and not args.force:
            console.print(f"[yellow]{path} already exists. Use --force to overwrite.[/yellow]")
        else:
            path.write_text(RAQEEBRC)
            console.print(f"[green]Wrote {path}[/green]")
        wrote_something = True

    if args.type == "github-action":
        action_path = pathlib.Path(".github/workflows/raqeeb.yml")
        action_path.parent.mkdir(parents=True, exist_ok=True)
        action_path.write_text(GITHUB_ACTION)
        console.print(f"[green]Wrote {action_path}[/green]")
        wrote_something = True

    if not wrote_something:
        console.print("[yellow]Specify a type: config, github-action[/yellow]")

    return 0


# ── Utilities ─────────────────────────────────────────────────────


def _parse_checks(raw: str) -> list[str]:
    """Parse a comma-separated checks string into a list."""
    return [c.strip() for c in raw.split(",") if c.strip()]


def _get_version() -> str:
    """Return the package version string."""
    from raqeeb import __version__

    return __version__


# ── Argument parser construction ──────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    """Build and return the argument parser."""
    parser = argparse.ArgumentParser(
        prog="raqeeb",
        description="Arabic RTL testing CLI -- scan HTML/CSS for RTL issues.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_get_version()}",
    )

    subparsers = parser.add_subparsers(dest="command")

    # ── scan ──
    scan_parser = subparsers.add_parser(
        "scan", help="Scan HTML/CSS files for RTL issues (default)"
    )
    scan_parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Files or directories to scan (default: current directory)",
    )
    scan_parser.add_argument(
        "--severity",
        choices=["error", "warning", "info"],
        default="info",
        help="Minimum severity to report (default: info)",
    )
    scan_parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Output results as JSON",
    )
    scan_parser.add_argument(
        "--checks",
        default=None,
        help="Comma-separated list of checks to run (e.g. missing_dir_rtl,missing_lang_ar)",
    )

    # ── url ──
    url_parser = subparsers.add_parser(
        "url", help="Scan a live URL for RTL issues"
    )
    url_parser.add_argument(
        "url",
        help="URL to fetch and scan",
    )
    url_parser.add_argument(
        "--severity",
        choices=["error", "warning", "info"],
        default="info",
        help="Minimum severity to report (default: info)",
    )
    url_parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Output results as JSON",
    )

    # ── report ──
    report_parser = subparsers.add_parser(
        "report", help="Generate a detailed RTL quality report with score"
    )
    report_parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Files or directories to analyze (default: current directory)",
    )

    # ── fix ──
    fix_parser = subparsers.add_parser(
        "fix", help="Auto-fix common RTL issues"
    )
    fix_parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Files or directories to fix (default: current directory)",
    )
    fix_parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Show what would change without modifying files (default)",
    )
    fix_parser.add_argument(
        "--yes",
        action="store_true",
        default=False,
        help="Skip confirmation prompt and apply fixes",
    )

    # ── explain ──
    subparsers.add_parser(
        "explain", help="Explain all RTL checks by category"
    )

    # ── init ──
    init_parser = subparsers.add_parser(
        "init", help="Generate a .raqeebrc config file or CI config"
    )
    init_parser.add_argument(
        "type",
        nargs="?",
        default=None,
        choices=["config", "github-action"],
        help="Type of config to generate (default: config)",
    )
    init_parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Overwrite existing files",
    )

    return parser


# ── Entry point ───────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> NoReturn:
    """Main entry point for the raqeeb CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    # Default to scan when no subcommand is given.
    if args.command is None:
        args = parser.parse_args(["scan", *(argv or sys.argv[1:])])

    dispatch = {
        "scan": _cmd_scan,
        "url": _cmd_url,
        "report": _cmd_report,
        "fix": _cmd_fix,
        "explain": _cmd_explain,
        "init": _cmd_init,
    }

    try:
        handler = dispatch[args.command]
        code = handler(args)
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted.[/dim]")
        code = 130
    except BrokenPipeError:
        code = 0

    sys.exit(code)
