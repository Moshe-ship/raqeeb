"""Rich terminal display for raqeeb results."""

from __future__ import annotations

import json

from rich.console import Console
from rich.table import Table

from raqeeb.checks import Issue, Severity

console = Console()

SEVERITY_COLORS: dict[Severity, str] = {
    Severity.ERROR: "red bold",
    Severity.WARNING: "yellow",
    Severity.INFO: "blue",
}

SEVERITY_ICONS: dict[Severity, str] = {
    Severity.ERROR: "ERR",
    Severity.WARNING: "WARN",
    Severity.INFO: "INFO",
}

BRANDING = "[bold magenta]raqeeb[/bold magenta] [dim]- Arabic RTL Testing[/dim]"

# ── Check categories for explain ──────────────────────────────────

CHECK_CATEGORIES: dict[str, list[dict[str, str]]] = {
    "Direction": [
        {
            "check": "missing_dir_rtl",
            "severity": "error",
            "description": (
                "The <html> tag must have dir=\"rtl\". Without it, browsers "
                "default to LTR and Arabic text displays incorrectly."
            ),
        },
        {
            "check": "missing_lang_ar",
            "severity": "warning",
            "description": (
                "The <html> tag must have lang=\"ar\" (or an ar- variant). "
                "This affects screen readers, hyphenation, and font selection."
            ),
        },
        {
            "check": "hardcoded_ltr",
            "severity": "error",
            "description": (
                "Explicit dir=\"ltr\" on elements that contain Arabic text "
                "forces wrong text direction."
            ),
        },
    ],
    "CSS Layout": [
        {
            "check": "physical_css_properties",
            "severity": "warning",
            "description": (
                "Use CSS logical properties (margin-inline-start, padding-inline-end) "
                "instead of physical properties (margin-left, padding-right). Logical "
                "properties adapt automatically to the writing direction."
            ),
        },
        {
            "check": "text_align_left",
            "severity": "warning",
            "description": (
                "Use text-align: start/end instead of text-align: left/right. "
                "The start value resolves to right in RTL context."
            ),
        },
        {
            "check": "float_left_right",
            "severity": "warning",
            "description": (
                "float: left/right may need to be swapped for RTL layouts. "
                "Consider using flexbox or grid with logical ordering instead."
            ),
        },
        {
            "check": "fixed_width_overflow",
            "severity": "info",
            "description": (
                "Fixed pixel widths on text containers may overflow with Arabic "
                "text, which tends to be wider than Latin."
            ),
        },
    ],
    "Text Rendering": [
        {
            "check": "bidi_isolation",
            "severity": "warning",
            "description": (
                "Mixed-direction text (e.g. Arabic with embedded English) should "
                "use <bdi> or unicode-bidi: isolate to prevent bidi reordering issues."
            ),
        },
        {
            "check": "number_rendering",
            "severity": "info",
            "description": (
                "Numbers embedded in Arabic text can display in unexpected order. "
                "Wrap them with <bdi> or dir=\"ltr\" for correct rendering."
            ),
        },
        {
            "check": "missing_unicode_bidi",
            "severity": "info",
            "description": (
                "Explicit unicode-bidi and direction CSS properties can override "
                "document direction. Ensure they are intentional."
            ),
        },
    ],
    "Typography": [
        {
            "check": "missing_arabic_font",
            "severity": "warning",
            "description": (
                "Font stacks should include Arabic-capable fonts. Common choices: "
                "Noto Sans Arabic, Cairo, Amiri, Tajawal."
            ),
        },
        {
            "check": "small_font_for_arabic",
            "severity": "info",
            "description": (
                "Arabic script needs a minimum of 14px to be legible. Smaller "
                "sizes make diacritics (tashkeel) unreadable."
            ),
        },
        {
            "check": "line_height_too_tight",
            "severity": "info",
            "description": (
                "Arabic script is taller than Latin. Line-height values below 1.4 "
                "can cause clipping of diacritics (tashkeel)."
            ),
        },
    ],
    "Content": [
        {
            "check": "placeholder_latin",
            "severity": "info",
            "description": (
                "Placeholder text in Latin on an Arabic page suggests missing "
                "localization."
            ),
        },
        {
            "check": "alt_text_missing_arabic",
            "severity": "info",
            "description": (
                "Image alt text should be in Arabic on Arabic pages for "
                "accessibility and SEO."
            ),
        },
        {
            "check": "meta_description_not_arabic",
            "severity": "info",
            "description": (
                "Meta description should be in Arabic on Arabic pages for "
                "correct search engine indexing."
            ),
        },
    ],
    "Accessibility": [
        {
            "check": "input_direction",
            "severity": "warning",
            "description": (
                "Form inputs intended for Arabic text should have dir=\"rtl\" or "
                "dir=\"auto\" to ensure proper cursor and text alignment."
            ),
        },
        {
            "check": "table_direction",
            "severity": "info",
            "description": (
                "Tables displaying Arabic data should have a dir attribute so "
                "columns and cell alignment follow RTL order."
            ),
        },
    ],
}


# ---------------------------------------------------------------------------
# Scan output
# ---------------------------------------------------------------------------


def display_scan(issues: list[Issue], console: Console = console) -> None:
    """Render full scan results: issues table and summary per severity/check."""
    if not issues:
        console.print()
        console.print("[green]No issues found.[/green]")
        console.print()
        return

    console.print()
    console.print(BRANDING)
    console.print()

    # ── Issues table ──
    table = Table(
        show_header=True,
        header_style="bold cyan",
        border_style="dim",
        padding=(0, 1),
    )

    table.add_column("Severity", style="bold", min_width=6)
    table.add_column("File", style="bold white")
    table.add_column("Line", justify="right", style="dim white")
    table.add_column("Check", style="yellow")
    table.add_column("Message", style="dim white")
    table.add_column("Snippet", max_width=50)

    for issue in issues:
        color = SEVERITY_COLORS.get(issue.severity, "white")
        icon = SEVERITY_ICONS.get(issue.severity, "?")

        table.add_row(
            f"[{color}]{icon}[/{color}]",
            issue.file,
            str(issue.line),
            issue.check,
            issue.message,
            issue.snippet,
        )

    console.print(table)
    console.print()

    # ── Summary per severity ──
    severity_counts: dict[Severity, int] = {s: 0 for s in Severity}
    check_counts: dict[str, int] = {}
    for issue in issues:
        severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1
        check_counts[issue.check] = check_counts.get(issue.check, 0) + 1

    console.print(f"[bold]Found {len(issues)} issue(s):[/bold]")
    for severity in sorted(severity_counts, reverse=True):
        count = severity_counts[severity]
        if count == 0:
            continue
        color = SEVERITY_COLORS.get(severity, "white")
        icon = SEVERITY_ICONS.get(severity, "?")
        console.print(f"  [{color}]{icon}[/{color}]  {count}")

    # ── Summary per check ──
    console.print()
    console.print("[bold]By check:[/bold]")
    for check, count in sorted(check_counts.items(), key=lambda x: -x[1]):
        console.print(f"  {check}: {count}")
    console.print()


# ---------------------------------------------------------------------------
# Compact summary
# ---------------------------------------------------------------------------


def display_summary(issues: list[Issue], console: Console = console) -> None:
    """Print a compact one-line summary: X errors, Y warnings, Z info."""
    severity_counts: dict[Severity, int] = {s: 0 for s in Severity}
    for issue in issues:
        severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1

    parts: list[str] = []
    e = severity_counts[Severity.ERROR]
    w = severity_counts[Severity.WARNING]
    i = severity_counts[Severity.INFO]
    if e:
        parts.append(f"[red bold]{e} error(s)[/red bold]")
    if w:
        parts.append(f"[yellow]{w} warning(s)[/yellow]")
    if i:
        parts.append(f"[blue]{i} info[/blue]")

    if parts:
        console.print(", ".join(parts))
    else:
        console.print("[green]No issues found.[/green]")


# ---------------------------------------------------------------------------
# JSON output
# ---------------------------------------------------------------------------


def display_json(issues: list[Issue]) -> None:
    """Print results as pretty-printed JSON."""
    records = []
    for issue in issues:
        records.append(
            {
                "file": issue.file,
                "line": issue.line,
                "column": issue.column,
                "check": issue.check,
                "severity": issue.severity.name.lower(),
                "message": issue.message,
                "snippet": issue.snippet,
            }
        )
    print(json.dumps(records, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Explain
# ---------------------------------------------------------------------------


def display_explain(console: Console = console) -> None:
    """Explain all checks grouped by category."""
    console.print()
    console.print(BRANDING)
    console.print()
    console.print("[bold]RTL checks grouped by category:[/bold]")
    console.print()

    for category, checks in CHECK_CATEGORIES.items():
        console.print(f"  [bold cyan]{category}[/bold cyan]")
        console.print()

        for check in checks:
            severity = check["severity"]
            sev_enum = Severity[severity.upper()]
            color = SEVERITY_COLORS.get(sev_enum, "white")
            icon = SEVERITY_ICONS.get(sev_enum, "?")

            console.print(f"    [{color}]{icon}[/{color}]  [bold]{check['check']}[/bold]")
            for line in check["description"].split("\n"):
                console.print(f"        {line.strip()}")
            console.print()

    console.print()


# ---------------------------------------------------------------------------
# Report with score
# ---------------------------------------------------------------------------


def display_report(
    issues: list[Issue],
    total_checks: int,
    console: Console = console,
) -> None:
    """Display a detailed RTL quality report with score and category breakdown."""
    console.print()
    console.print(BRANDING)
    console.print()

    # ── RTL Score ──
    failed_checks = len({issue.check for issue in issues})
    passed = max(0, total_checks - failed_checks)
    score = round((passed / total_checks) * 100) if total_checks > 0 else 0

    if score >= 80:
        score_color = "green"
    elif score >= 50:
        score_color = "yellow"
    else:
        score_color = "red"

    console.print(f"  [bold]RTL Score: [{score_color}]{score}/100[/{score_color}][/bold]")
    console.print(f"  [dim]{passed}/{total_checks} checks passed[/dim]")
    console.print()

    # ── Category breakdown ──
    console.print("[bold]Category breakdown:[/bold]")
    console.print()

    failed_by_category: dict[str, list[str]] = {}
    for issue in issues:
        for category, checks in CHECK_CATEGORIES.items():
            for check in checks:
                if check["check"] == issue.check:
                    failed_by_category.setdefault(category, []).append(issue.check)
                    break

    for category, checks in CHECK_CATEGORIES.items():
        total_in_cat = len(checks)
        failed_in_cat = len(set(failed_by_category.get(category, [])))
        passed_in_cat = total_in_cat - failed_in_cat

        if failed_in_cat == 0:
            status = "[green]PASS[/green]"
        else:
            status = f"[red]{failed_in_cat} failed[/red]"

        console.print(f"  {category:20s}  {passed_in_cat}/{total_in_cat}  {status}")

    console.print()

    # ── Top 3 issues to fix first ──
    if issues:
        console.print("[bold]Top issues to fix first:[/bold]")
        console.print()

        # Prioritize by severity: error > warning > info
        sorted_issues = sorted(issues, key=lambda x: -x.severity.value)

        seen_checks: set[str] = set()
        shown = 0
        for issue in sorted_issues:
            if issue.check in seen_checks:
                continue
            seen_checks.add(issue.check)

            color = SEVERITY_COLORS.get(issue.severity, "white")
            icon = SEVERITY_ICONS.get(issue.severity, "?")

            console.print(
                f"  [{color}]{icon}[/{color}]  [bold]{issue.check}[/bold] - {issue.message}"
            )

            shown += 1
            if shown >= 3:
                break

        console.print()
