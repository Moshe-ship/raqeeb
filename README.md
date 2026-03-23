# raqeeb (رقيب) — Arabic RTL Testing CLI

> bidi-guard protects your code. raqeeb protects your UI.

## Why

Every Arabic web developer fights RTL bugs manually. Wrong text direction, broken CSS, overflow issues, missing Arabic fonts, inaccessible forms. raqeeb scans HTML/CSS and catches them all automatically.

24 checks across 8 categories. An RTL Score from 0-100. Auto-fix for the most common issues.

## Install

```bash
pip install raqeeb
```

## Quick Start

```bash
# Scan your project
raqeeb scan .

# Scan a live URL
raqeeb url https://example.com

# Get a full RTL quality report with score
raqeeb report .

# Auto-fix common RTL issues
raqeeb fix . --yes
```

## Commands

| Command | Description |
|---------|-------------|
| `scan` | Find RTL issues in HTML/CSS files. Rich table output with severity, line numbers, and code snippets. |
| `url` | Fetch a live URL and run all checks against it. Works with any public page. |
| `report` | Generate a full RTL quality report with score (0-100) and category breakdown. |
| `fix` | Auto-fix common issues: adds `dir="rtl"`, `lang="ar"`, replaces physical CSS with logical properties. Use `--yes` to skip confirmation. |
| `explain` | List all 24 checks grouped by category with descriptions and severity levels. |
| `init` | Generate a GitHub Actions workflow for CI integration. Use `--write` to create the file directly. |

## Checks

raqeeb runs **24 checks** across **8 categories**:

### Direction (3 checks)
- **missing_dir_rtl** `ERR` — HTML lacks `dir="rtl"` when containing Arabic text
- **hardcoded_ltr** `ERR` — Explicit `dir="ltr"` on elements containing Arabic text
- **missing_lang_ar** `WARN` — Missing `lang="ar"` on `<html>` tag

### CSS Layout (4 checks)
- **physical_css_properties** `WARN` — Physical CSS properties instead of logical (`margin-left` vs `margin-inline-start`)
- **fixed_width_overflow** `INFO` — Fixed pixel widths that may overflow with Arabic text
- **text_align_left** `WARN` — `text-align: left` instead of `start` for RTL support
- **float_left_right** `WARN` — `float: left/right` instead of logical equivalents

### Text Rendering (3 checks)
- **bidi_isolation** `WARN` — LTR content inside RTL without bidi isolation
- **number_rendering** `INFO` — Numbers in Arabic text without LTR wrapper
- **missing_unicode_bidi** `INFO` — Missing `unicode-bidi` CSS property on direction-switching elements

### Typography (3 checks)
- **missing_arabic_font** `WARN` — `font-family` without Arabic-supporting fallback font
- **small_font_for_arabic** `INFO` — Font size below 14px on Arabic text containers
- **line_height_too_tight** `INFO` — Line-height below 1.4 on Arabic text (diacritics need space)

### Content (3 checks)
- **placeholder_latin** `INFO` — Placeholder attributes with Latin-only text in Arabic forms
- **alt_text_missing_arabic** `INFO` — Image alt text in English on an Arabic page
- **meta_description_not_arabic** `INFO` — Meta description not in Arabic on an Arabic page

### Accessibility (2 checks)
- **input_direction** `WARN` — Input/textarea without explicit `dir` attribute
- **table_direction** `INFO` — Table without `dir` attribute for Arabic data

## RTL Score

`raqeeb report .` gives your site an **RTL Score from 0-100** based on how many checks pass. The report includes:

- Overall score with color coding (green 80+, yellow 50+, red below 50)
- Per-category breakdown (Direction, CSS Layout, Text Rendering, Typography, Content, Accessibility)
- Top 3 issues to fix first, prioritized by severity

## Auto-fix

`raqeeb fix .` automatically patches the most common RTL issues:

- Adds `dir="rtl"` to the `<html>` tag
- Adds `lang="ar"` to the `<html>` tag
- Replaces physical CSS properties with logical equivalents (`margin-left` to `margin-inline-start`, `text-align: left` to `text-align: start`, etc.)

Shows a diff preview before writing. Use `--yes` to skip the prompt.

## CI Integration

Add raqeeb to your GitHub Actions workflow:

```yaml
name: RTL Check
on: [push, pull_request]
jobs:
  raqeeb:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install raqeeb
      - run: raqeeb scan . --ci
```

Or generate the workflow file directly:

```bash
raqeeb init --write
```

---

<p dir="rtl">مقدمة من <a href="https://x.com/i/communities/2032184341682643429">مجتمع الذكاء الاصطناعي السعودي</a> للعرب أولا وللعالم أجمع</p>

Brought to you by the [Saudi AI Community](https://x.com/i/communities/2032184341682643429) — for Arabs first, and the world at large.

## License

MIT — [Musa the Carpenter](https://github.com/Moshe-ship)

---

**The Series:** [artok](https://github.com/Moshe-ship/artok) · [bidi-guard](https://github.com/Moshe-ship/bidi-guard) · [arabench](https://github.com/Moshe-ship/arabench) · [majal](https://github.com/Moshe-ship/majal) · [khalas](https://github.com/Moshe-ship/khalas) · [safha](https://github.com/Moshe-ship/safha) · [raqeeb](https://github.com/Moshe-ship/raqeeb)
