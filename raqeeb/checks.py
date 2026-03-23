"""Arabic RTL layout quality checks."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import IntEnum


class Severity(IntEnum):
    INFO = 1
    WARNING = 2
    ERROR = 3


@dataclass(frozen=True)
class Issue:
    """A single detected RTL layout issue."""

    check: str
    severity: Severity
    file: str
    line: int  # 1-based
    column: int  # 1-based
    message: str
    snippet: str  # the relevant source line


# ---------------------------------------------------------------------------
# Arabic detection
# ---------------------------------------------------------------------------

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def _has_arabic(text: str) -> bool:
    """Return *True* if *text* contains Arabic characters."""
    return bool(_ARABIC_RE.search(text))


def _line_col(content: str, match: re.Match[str]) -> tuple[int, int]:
    """Return 1-based (line, column) for the start of *match* in *content*."""
    start = match.start()
    line = content.count("\n", 0, start) + 1
    col = start - content.rfind("\n", 0, start)
    return line, col


def _line_number(content: str, pos: int) -> int:
    """Return the 1-based line number for byte offset *pos*."""
    return content.count("\n", 0, pos) + 1


def _get_line(content: str, pos: int) -> str:
    """Return the full source line containing offset *pos*."""
    line_start = content.rfind("\n", 0, pos) + 1
    line_end = content.find("\n", pos)
    if line_end == -1:
        line_end = len(content)
    return content[line_start:line_end]


# ---------------------------------------------------------------------------
# Direction checks
# ---------------------------------------------------------------------------


def check_missing_dir_rtl(content: str, filename: str) -> list[Issue]:
    """HTML lacks ``dir="rtl"`` or ``direction: rtl`` when containing Arabic text."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    has_dir_rtl = bool(re.search(r'dir\s*=\s*["\']?\s*rtl', content, re.IGNORECASE))
    has_css_rtl = bool(re.search(r"direction\s*:\s*rtl", content, re.IGNORECASE))

    if not has_dir_rtl and not has_css_rtl:
        issues.append(Issue(
            check="missing_dir_rtl",
            severity=Severity.ERROR,
            file=filename,
            line=1,
            column=1,
            message="Document contains Arabic text but lacks dir=\"rtl\" or direction: rtl",
            snippet=content.splitlines()[0] if content.splitlines() else "",
        ))

    return issues


def check_hardcoded_ltr(content: str, filename: str) -> list[Issue]:
    """Explicit ``dir="ltr"`` on elements containing Arabic text."""
    issues: list[Issue] = []

    # Find all elements with dir="ltr" and check if they contain Arabic.
    pattern = re.compile(
        r'(<[^>]+\bdir\s*=\s*["\']?\s*ltr[^>]*>)(.*?)(</[^>]+>)',
        re.IGNORECASE | re.DOTALL,
    )

    for m in pattern.finditer(content):
        element_content = m.group(2)
        if _has_arabic(element_content):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="hardcoded_ltr",
                severity=Severity.ERROR,
                file=filename,
                line=line,
                column=col,
                message="Element has dir=\"ltr\" but contains Arabic text",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_missing_lang_ar(content: str, filename: str) -> list[Issue]:
    """Missing ``lang="ar"`` on ``<html>`` tag."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    html_tag = re.search(r"<html\b[^>]*>", content, re.IGNORECASE)
    if not html_tag:
        return issues

    if not re.search(r'lang\s*=\s*["\']?\s*ar\b', html_tag.group(), re.IGNORECASE):
        line, col = _line_col(content, html_tag)
        issues.append(Issue(
            check="missing_lang_ar",
            severity=Severity.WARNING,
            file=filename,
            line=line,
            column=col,
            message="<html> tag missing lang=\"ar\" on a page with Arabic content",
            snippet=_get_line(content, html_tag.start()),
        ))

    return issues


# ---------------------------------------------------------------------------
# CSS Layout checks
# ---------------------------------------------------------------------------

_PHYSICAL_CSS_MAP: dict[str, str] = {
    "margin-left": "margin-inline-start",
    "margin-right": "margin-inline-end",
    "padding-left": "padding-inline-start",
    "padding-right": "padding-inline-end",
    "border-left": "border-inline-start",
    "border-right": "border-inline-end",
    "border-top-left-radius": "border-start-start-radius",
    "border-top-right-radius": "border-start-end-radius",
    "border-bottom-left-radius": "border-end-start-radius",
    "border-bottom-right-radius": "border-end-end-radius",
    "text-align: left": "text-align: start",
    "text-align: right": "text-align: end",
    "float: left": "float: inline-start",
    "float: right": "float: inline-end",
}

# Standalone left:/right: positional properties.
_POSITIONAL_MAP: dict[str, str] = {
    "left": "inset-inline-start",
    "right": "inset-inline-end",
    "top": "inset-block-start",
    "bottom": "inset-block-end",
}


def check_physical_css_properties(content: str, filename: str) -> list[Issue]:
    """Using physical CSS properties instead of logical equivalents."""
    issues: list[Issue] = []

    # Check compound properties (margin-left, padding-right, etc.).
    for physical, logical in _PHYSICAL_CSS_MAP.items():
        pattern = re.compile(re.escape(physical), re.IGNORECASE)
        for m in pattern.finditer(content):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="physical_css_properties",
                severity=Severity.WARNING,
                file=filename,
                line=line,
                column=col,
                message=f"Use logical property '{logical}' instead of '{physical}'",
                snippet=_get_line(content, m.start()),
            ))

    # Check standalone positional properties (left: / right:) in CSS context.
    # Match "left:" or "right:" that are CSS declarations (not part of other words).
    for physical, logical in _POSITIONAL_MAP.items():
        pattern = re.compile(rf"(?<![a-zA-Z-]){re.escape(physical)}\s*:", re.IGNORECASE)
        for m in pattern.finditer(content):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="physical_css_properties",
                severity=Severity.WARNING,
                file=filename,
                line=line,
                column=col,
                message=f"Use logical property '{logical}' instead of '{physical}'",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_fixed_width_overflow(content: str, filename: str) -> list[Issue]:
    """Fixed pixel widths on text containers that may break with Arabic."""
    issues: list[Issue] = []

    pattern = re.compile(r"width\s*:\s*(\d+)px", re.IGNORECASE)
    for m in pattern.finditer(content):
        px = int(m.group(1))
        if px < 600:  # small fixed widths are more likely to overflow
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="fixed_width_overflow",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message=f"Fixed width {px}px may overflow with Arabic text (wider characters)",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_text_align_left(content: str, filename: str) -> list[Issue]:
    """``text-align: left`` in CSS — should be ``start`` for RTL support."""
    issues: list[Issue] = []

    pattern = re.compile(r"text-align\s*:\s*left", re.IGNORECASE)
    for m in pattern.finditer(content):
        line, col = _line_col(content, m)
        issues.append(Issue(
            check="text_align_left",
            severity=Severity.WARNING,
            file=filename,
            line=line,
            column=col,
            message="Use 'text-align: start' instead of 'text-align: left' for RTL support",
            snippet=_get_line(content, m.start()),
        ))

    return issues


def check_float_left_right(content: str, filename: str) -> list[Issue]:
    """``float: left/right`` instead of logical equivalents."""
    issues: list[Issue] = []

    pattern = re.compile(r"float\s*:\s*(left|right)", re.IGNORECASE)
    for m in pattern.finditer(content):
        direction = m.group(1).lower()
        logical = "inline-start" if direction == "left" else "inline-end"
        line, col = _line_col(content, m)
        issues.append(Issue(
            check="float_left_right",
            severity=Severity.WARNING,
            file=filename,
            line=line,
            column=col,
            message=f"Use 'float: {logical}' instead of 'float: {direction}' for RTL support",
            snippet=_get_line(content, m.start()),
        ))

    return issues


# ---------------------------------------------------------------------------
# Text rendering checks
# ---------------------------------------------------------------------------


def check_bidi_isolation(content: str, filename: str) -> list[Issue]:
    """Inline LTR content inside RTL context without bidi isolation."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    # Look for inline elements containing Latin text in an Arabic document
    # that lack <bdi> wrapping or unicode-bidi: isolate.
    has_bdi = bool(re.search(r"<bdi\b", content, re.IGNORECASE))
    has_isolate = bool(re.search(r"unicode-bidi\s*:\s*isolate", content, re.IGNORECASE))

    if has_bdi or has_isolate:
        return issues

    # Find <span>/<a>/<em>/<strong> with Latin-only content adjacent to Arabic.
    inline_pattern = re.compile(
        r"(<(?:span|a|em|strong|b|i|code)\b[^>]*>)\s*([A-Za-z][A-Za-z0-9\s.,;:!?@#$%&*()-]*)\s*</",
        re.IGNORECASE,
    )

    for m in inline_pattern.finditer(content):
        # Check surrounding context for Arabic.
        ctx_start = max(0, m.start() - 100)
        ctx_end = min(len(content), m.end() + 100)
        surrounding = content[ctx_start:ctx_end]

        if _has_arabic(surrounding):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="bidi_isolation",
                severity=Severity.WARNING,
                file=filename,
                line=line,
                column=col,
                message="LTR content inside RTL context without <bdi> or unicode-bidi: isolate",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_number_rendering(content: str, filename: str) -> list[Issue]:
    """Numbers in Arabic text without proper LTR wrapping."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    # Find numbers adjacent to Arabic text without <bdi> or dir="ltr".
    pattern = re.compile(
        r"([\u0600-\u06FF])\s*(\d[\d.,]+)\s*([\u0600-\u06FF])",
    )

    for m in pattern.finditer(content):
        # Check if the number is inside a <bdi> or dir="ltr" wrapper.
        ctx_start = max(0, m.start() - 50)
        preceding = content[ctx_start:m.start()]

        if re.search(r"<bdi\b|dir\s*=\s*[\"']?\s*ltr", preceding, re.IGNORECASE):
            continue

        line, col = _line_col(content, m)
        issues.append(Issue(
            check="number_rendering",
            severity=Severity.INFO,
            file=filename,
            line=line,
            column=col,
            message="Number in Arabic text should be wrapped with <bdi> or dir=\"ltr\"",
            snippet=_get_line(content, m.start()),
        ))

    return issues


def check_missing_unicode_bidi(content: str, filename: str) -> list[Issue]:
    """CSS lacks ``unicode-bidi`` on elements that need it."""
    issues: list[Issue] = []

    # Find dir= attributes without a corresponding unicode-bidi CSS rule.
    dir_pattern = re.compile(r'dir\s*=\s*["\']?\s*(rtl|ltr)', re.IGNORECASE)
    has_unicode_bidi = bool(re.search(r"unicode-bidi\s*:", content, re.IGNORECASE))

    if has_unicode_bidi:
        return issues

    dir_matches = list(dir_pattern.finditer(content))
    if len(dir_matches) > 1:  # Multiple direction switches suggest bidi isolation needed.
        m = dir_matches[0]
        line, col = _line_col(content, m)
        issues.append(Issue(
            check="missing_unicode_bidi",
            severity=Severity.INFO,
            file=filename,
            line=line,
            column=col,
            message="Multiple dir attributes found but no unicode-bidi CSS property",
            snippet=_get_line(content, m.start()),
        ))

    return issues


# ---------------------------------------------------------------------------
# Font and typography checks
# ---------------------------------------------------------------------------

_ARABIC_FONTS: frozenset[str] = frozenset({
    "noto kufi arabic",
    "noto naskh arabic",
    "noto sans arabic",
    "amiri",
    "cairo",
    "tajawal",
    "almarai",
    "changa",
    "el messiri",
    "harmattan",
    "lateef",
    "markazi text",
    "mirza",
    "rakkas",
    "reem kufi",
    "scheherazade",
    "scheherazade new",
    "ibm plex sans arabic",
    "droid arabic kufi",
    "droid arabic naskh",
    "geeza pro",
    "arial",
    "tahoma",
    "segoe ui",
    "sans-serif",
})


def check_missing_arabic_font(content: str, filename: str) -> list[Issue]:
    """``font-family`` declarations without an Arabic-supporting fallback."""
    issues: list[Issue] = []

    pattern = re.compile(r"font-family\s*:\s*([^;}]+)", re.IGNORECASE)

    for m in pattern.finditer(content):
        fonts_raw = m.group(1).lower()
        # Parse individual font names.
        fonts = [f.strip().strip("'\"") for f in fonts_raw.split(",")]

        has_arabic_font = any(f in _ARABIC_FONTS for f in fonts)
        if not has_arabic_font:
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="missing_arabic_font",
                severity=Severity.WARNING,
                file=filename,
                line=line,
                column=col,
                message="font-family lacks an Arabic-supporting fallback (e.g., Noto Kufi Arabic, Cairo, Tajawal)",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_small_font_for_arabic(content: str, filename: str) -> list[Issue]:
    """``font-size`` below 14px on Arabic text containers."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*px", re.IGNORECASE)
    for m in pattern.finditer(content):
        size = float(m.group(1))
        if size < 14:
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="small_font_for_arabic",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message=f"Font size {size}px is too small for Arabic text (minimum 14px recommended)",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_line_height_too_tight(content: str, filename: str) -> list[Issue]:
    """``line-height`` below 1.4 on Arabic text."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    # Match unitless line-height values (e.g., line-height: 1.2).
    pattern = re.compile(r"line-height\s*:\s*(\d+(?:\.\d+)?)\s*(?:[;}]|$)", re.IGNORECASE)
    for m in pattern.finditer(content):
        value = float(m.group(1))
        # Only flag unitless values below 1.4 (skip pixel/em values which are > 1.4 typically).
        if value < 1.4:
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="line_height_too_tight",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message=f"Line-height {value} is too tight for Arabic diacritics (minimum 1.4 recommended)",
                snippet=_get_line(content, m.start()),
            ))

    return issues


# ---------------------------------------------------------------------------
# Content checks
# ---------------------------------------------------------------------------


def check_placeholder_latin(content: str, filename: str) -> list[Issue]:
    """``placeholder`` attributes with Latin-only text in Arabic forms."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(r'placeholder\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
    for m in pattern.finditer(content):
        placeholder_text = m.group(1)
        if not _has_arabic(placeholder_text) and re.search(r"[A-Za-z]", placeholder_text):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="placeholder_latin",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message=f"Placeholder text is Latin-only on an Arabic page: \"{placeholder_text}\"",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_alt_text_missing_arabic(content: str, filename: str) -> list[Issue]:
    """``alt`` attributes with English text on an Arabic page."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(r'alt\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
    for m in pattern.finditer(content):
        alt_text = m.group(1).strip()
        if not alt_text:
            continue
        if not _has_arabic(alt_text) and re.search(r"[A-Za-z]", alt_text):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="alt_text_missing_arabic",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message=f"Image alt text is not Arabic on an Arabic page: \"{alt_text}\"",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_meta_description_not_arabic(content: str, filename: str) -> list[Issue]:
    """``<meta name="description">`` without Arabic content."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(
        r'<meta\s+[^>]*name\s*=\s*["\']description["\'][^>]*content\s*=\s*["\']([^"\']*)["\']',
        re.IGNORECASE,
    )

    for m in pattern.finditer(content):
        description = m.group(1).strip()
        if description and not _has_arabic(description):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="meta_description_not_arabic",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message="Meta description is not in Arabic on an Arabic page",
                snippet=_get_line(content, m.start()),
            ))

    return issues


# ---------------------------------------------------------------------------
# Accessibility checks
# ---------------------------------------------------------------------------


def check_input_direction(content: str, filename: str) -> list[Issue]:
    """``<input>`` and ``<textarea>`` without explicit ``dir`` attribute."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(r"<(input|textarea)\b([^>]*)>", re.IGNORECASE)
    for m in pattern.finditer(content):
        attrs = m.group(2)
        if not re.search(r"\bdir\s*=", attrs, re.IGNORECASE):
            line, col = _line_col(content, m)
            tag = m.group(1).lower()
            issues.append(Issue(
                check="input_direction",
                severity=Severity.WARNING,
                file=filename,
                line=line,
                column=col,
                message=f"<{tag}> lacks explicit dir attribute for Arabic text input",
                snippet=_get_line(content, m.start()),
            ))

    return issues


def check_table_direction(content: str, filename: str) -> list[Issue]:
    """Tables without proper ``dir`` for Arabic data."""
    issues: list[Issue] = []

    if not _has_arabic(content):
        return issues

    pattern = re.compile(r"<table\b([^>]*)>", re.IGNORECASE)
    for m in pattern.finditer(content):
        attrs = m.group(1)
        if not re.search(r"\bdir\s*=", attrs, re.IGNORECASE):
            line, col = _line_col(content, m)
            issues.append(Issue(
                check="table_direction",
                severity=Severity.INFO,
                file=filename,
                line=line,
                column=col,
                message="<table> lacks dir attribute for proper Arabic data display",
                snippet=_get_line(content, m.start()),
            ))

    return issues


# ---------------------------------------------------------------------------
# WCAG & Accessibility (new)
# ---------------------------------------------------------------------------


def check_aria_labels_not_arabic(content: str, filename: str) -> list[Issue]:
    """Detect aria-label/aria-labelledby with English text on Arabic pages."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r'aria-label="([^"]+)"', content, re.IGNORECASE):
        text = match.group(1)
        if not any("\u0600" <= c <= "\u06FF" for c in text) and len(text) > 3:
            line = content[:match.start()].count("\n") + 1
            issues.append(Issue(
                check="aria_labels_not_arabic",
                severity=Severity.WARNING,
                file=filename, line=line, column=0,
                message=f'aria-label is not Arabic: "{text[:30]}"',
                snippet=content[match.start():match.start() + 60],
            ))
    return issues


def check_button_text_not_arabic(content: str, filename: str) -> list[Issue]:
    """Detect buttons with English text on Arabic pages."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r"<button[^>]*>([^<]+)</button>", content, re.IGNORECASE):
        text = match.group(1).strip()
        if text and not any("\u0600" <= c <= "\u06FF" for c in text) and len(text) > 2:
            line = content[:match.start()].count("\n") + 1
            issues.append(Issue(
                check="button_text_not_arabic",
                severity=Severity.INFO,
                file=filename, line=line, column=0,
                message=f'Button text is not Arabic: "{text[:30]}"',
                snippet=content[match.start():match.start() + 60],
            ))
    return issues


# ---------------------------------------------------------------------------
# Layout edge cases (new)
# ---------------------------------------------------------------------------


def check_scrollbar_direction(content: str, filename: str) -> list[Issue]:
    """Detect overflow-x/overflow-y without considering RTL scrollbar position."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r"overflow(?:-[xy])?\s*:\s*(?:auto|scroll)", content):
        if "direction" not in content[max(0, match.start() - 200):match.start()]:
            line = content[:match.start()].count("\n") + 1
            issues.append(Issue(
                check="scrollbar_direction",
                severity=Severity.INFO,
                file=filename, line=line, column=0,
                message="overflow scroll/auto without nearby direction — scrollbar may appear on wrong side in RTL",
                snippet=content[match.start():match.start() + 60],
            ))
    return issues


def check_flexbox_without_rtl(content: str, filename: str) -> list[Issue]:
    """Detect flexbox without considering RTL order reversal."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r"flex-direction\s*:\s*row", content):
        line = content[:match.start()].count("\n") + 1
        issues.append(Issue(
            check="flexbox_rtl",
            severity=Severity.INFO,
            file=filename, line=line, column=0,
            message="flex-direction: row reverses in RTL — verify layout order is correct",
            snippet=content[match.start():match.start() + 60],
        ))
    return issues


def check_absolute_positioning(content: str, filename: str) -> list[Issue]:
    """Detect absolute/fixed positioning using left/right instead of inset-inline."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r"position\s*:\s*(?:absolute|fixed)", content):
        context = content[match.start():min(len(content), match.start() + 300)]
        if re.search(r"\b(?:left|right)\s*:", context) and "inset-inline" not in context:
            line = content[:match.start()].count("\n") + 1
            issues.append(Issue(
                check="absolute_positioning",
                severity=Severity.WARNING,
                file=filename, line=line, column=0,
                message="Absolute/fixed positioning uses left/right — use inset-inline-start/end for RTL",
                snippet=content[match.start():match.start() + 60],
            ))
    return issues


def check_text_overflow_ellipsis(content: str, filename: str) -> list[Issue]:
    """Detect text-overflow: ellipsis which renders incorrectly in RTL."""
    if not _has_arabic(content):
        return []
    issues = []
    for match in re.finditer(r"text-overflow\s*:\s*ellipsis", content):
        if "direction" not in content[max(0, match.start() - 200):match.start()]:
            line = content[:match.start()].count("\n") + 1
            issues.append(Issue(
                check="text_overflow_ellipsis",
                severity=Severity.INFO,
                file=filename, line=line, column=0,
                message="text-overflow: ellipsis may render on wrong side in RTL — add dir attribute",
                snippet=content[match.start():match.start() + 60],
            ))
    return issues


# ---------------------------------------------------------------------------
# Check registry
# ---------------------------------------------------------------------------

ALL_CHECKS: list = [
    check_missing_dir_rtl,
    check_hardcoded_ltr,
    check_missing_lang_ar,
    check_physical_css_properties,
    check_fixed_width_overflow,
    check_text_align_left,
    check_float_left_right,
    check_bidi_isolation,
    check_number_rendering,
    check_missing_unicode_bidi,
    check_missing_arabic_font,
    check_small_font_for_arabic,
    check_line_height_too_tight,
    check_placeholder_latin,
    check_alt_text_missing_arabic,
    check_meta_description_not_arabic,
    check_input_direction,
    check_table_direction,
    # New checks
    check_aria_labels_not_arabic,
    check_button_text_not_arabic,
    check_scrollbar_direction,
    check_flexbox_without_rtl,
    check_absolute_positioning,
    check_text_overflow_ellipsis,
]

CHECK_DESCRIPTIONS: dict[str, str] = {
    "missing_dir_rtl": "HTML lacks dir=\"rtl\" or direction: rtl when containing Arabic text",
    "hardcoded_ltr": "Explicit dir=\"ltr\" on elements containing Arabic text",
    "missing_lang_ar": "Missing lang=\"ar\" on <html> tag",
    "physical_css_properties": "Physical CSS properties instead of logical (margin-left vs margin-inline-start)",
    "fixed_width_overflow": "Fixed pixel widths that may overflow with Arabic text",
    "text_align_left": "text-align: left instead of start for RTL support",
    "float_left_right": "float: left/right instead of logical equivalents",
    "bidi_isolation": "LTR content inside RTL without bidi isolation",
    "number_rendering": "Numbers in Arabic text without LTR wrapper",
    "missing_unicode_bidi": "Missing unicode-bidi CSS property on direction-switching elements",
    "missing_arabic_font": "font-family without Arabic-supporting fallback font",
    "small_font_for_arabic": "Font size below 14px on Arabic text containers",
    "line_height_too_tight": "Line-height below 1.4 on Arabic text (diacritics need space)",
    "placeholder_latin": "Placeholder attributes with Latin-only text in Arabic forms",
    "alt_text_missing_arabic": "Image alt text in English on an Arabic page",
    "meta_description_not_arabic": "Meta description not in Arabic on an Arabic page",
    "input_direction": "Input/textarea without explicit dir attribute",
    "table_direction": "Table without dir attribute for Arabic data",
    "aria_labels_not_arabic": "aria-label with English text on an Arabic page",
    "button_text_not_arabic": "Button text in English on an Arabic page",
    "scrollbar_direction": "Scrollbar may appear on wrong side in RTL",
    "flexbox_rtl": "flex-direction: row reverses in RTL — verify order",
    "absolute_positioning": "Absolute/fixed position uses left/right instead of inset-inline",
    "text_overflow_ellipsis": "text-overflow: ellipsis renders incorrectly in RTL",
}
