"""HTML/CSS scanner for RTL issues."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .checks import (
    ALL_CHECKS,
    Issue,
    Severity,
    _has_arabic,
    check_bidi_isolation,
    check_fixed_width_overflow,
    check_float_left_right,
    check_line_height_too_tight,
    check_missing_arabic_font,
    check_missing_unicode_bidi,
    check_physical_css_properties,
    check_small_font_for_arabic,
    check_text_align_left,
)


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ScanResult:
    """Result of scanning a single file."""

    file: str
    total_issues: int
    issues: list[Issue]
    has_arabic: bool
    has_rtl_support: bool


# ---------------------------------------------------------------------------
# File-type constants
# ---------------------------------------------------------------------------

DEFAULT_EXTENSIONS: frozenset[str] = frozenset(
    {".html", ".htm", ".css", ".jsx", ".tsx", ".vue", ".svelte"}
)

_CSS_ONLY_CHECKS = [
    check_physical_css_properties,
    check_fixed_width_overflow,
    check_text_align_left,
    check_float_left_right,
    check_missing_arabic_font,
    check_small_font_for_arabic,
    check_line_height_too_tight,
    check_bidi_isolation,
    check_missing_unicode_bidi,
]


# ---------------------------------------------------------------------------
# Arabic detection
# ---------------------------------------------------------------------------


def contains_arabic(text: str) -> bool:
    """Check if *text* contains Arabic characters."""
    return _has_arabic(text)


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------


def _has_rtl_support(content: str) -> bool:
    """Return *True* if *content* has any RTL direction declaration."""
    if re.search(r'dir\s*=\s*["\']?\s*rtl', content, re.IGNORECASE):
        return True
    if re.search(r"direction\s*:\s*rtl", content, re.IGNORECASE):
        return True
    return False


def scan_html(content: str, filename: str) -> ScanResult:
    """Run all HTML checks on *content* and return a :class:`ScanResult`."""
    issues: list[Issue] = []

    for check_fn in ALL_CHECKS:
        issues.extend(check_fn(content, filename))

    return ScanResult(
        file=filename,
        total_issues=len(issues),
        issues=issues,
        has_arabic=_has_arabic(content),
        has_rtl_support=_has_rtl_support(content),
    )


def scan_css(content: str, filename: str) -> ScanResult:
    """Run CSS-specific checks on *content* and return a :class:`ScanResult`."""
    issues: list[Issue] = []

    for check_fn in _CSS_ONLY_CHECKS:
        issues.extend(check_fn(content, filename))

    return ScanResult(
        file=filename,
        total_issues=len(issues),
        issues=issues,
        has_arabic=_has_arabic(content),
        has_rtl_support=_has_rtl_support(content),
    )


def scan_file(path: str | Path) -> ScanResult:
    """Auto-detect HTML/CSS and dispatch to the appropriate scanner.

    The file is read as UTF-8 with ``errors="replace"`` so that
    partially-broken files don't crash the scanner.
    """
    path = Path(path)

    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except (OSError, PermissionError):
        return ScanResult(
            file=str(path),
            total_issues=0,
            issues=[],
            has_arabic=False,
            has_rtl_support=False,
        )

    suffix = path.suffix.lower()

    if suffix == ".css":
        return scan_css(content, str(path))

    # Everything else (HTML, JSX, TSX, Vue, Svelte) gets full checks.
    return scan_html(content, str(path))


def scan_directory(
    path: str | Path,
    extensions: frozenset[str] = DEFAULT_EXTENSIONS,
) -> list[ScanResult]:
    """Walk *path* recursively, scanning files with matching extensions.

    Returns a list of :class:`ScanResult` — one per scanned file.
    """
    root = Path(path)
    results: list[ScanResult] = []

    if not root.is_dir():
        return results

    for child in sorted(root.rglob("*")):
        if not child.is_file():
            continue
        if child.suffix.lower() not in extensions:
            continue
        results.append(scan_file(child))

    return results


# ---------------------------------------------------------------------------
# URL scanning
# ---------------------------------------------------------------------------


def scan_url(url: str) -> ScanResult:
    """Fetch *url* with ``httpx`` and scan the returned HTML.

    Requires the ``httpx`` package to be installed.
    """
    import httpx  # noqa: F811 — lazy import to keep dependency optional

    try:
        response = httpx.get(url, follow_redirects=True, timeout=30)
        response.raise_for_status()
        content = response.text
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        return ScanResult(
            file=url,
            total_issues=0,
            issues=[Issue(
                check="fetch_error",
                severity=Severity.ERROR,
                file=url,
                line=0,
                column=0,
                message=f"Failed to fetch URL: {exc}",
                snippet="",
            )],
            has_arabic=False,
            has_rtl_support=False,
        )

    return scan_html(content, url)


# ---------------------------------------------------------------------------
# Grouping helpers
# ---------------------------------------------------------------------------


def group_by_severity(
    issues: list[Issue],
) -> dict[Severity, list[Issue]]:
    """Group issues by severity level, highest first."""
    grouped: dict[Severity, list[Issue]] = defaultdict(list)
    for issue in issues:
        grouped[issue.severity].append(issue)
    return dict(grouped)


def group_by_check(
    issues: list[Issue],
) -> dict[str, list[Issue]]:
    """Group issues by check name."""
    grouped: dict[str, list[Issue]] = defaultdict(list)
    for issue in issues:
        grouped[issue.check].append(issue)
    return dict(grouped)
