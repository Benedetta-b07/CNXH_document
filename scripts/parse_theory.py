#!/usr/bin/env python3
"""
Parse a summarized Markdown theory file (converted from PDF/DOCX) into structured
Chapters and Major Sections, and export to data/theory.js as `const THEORY_DATA = [...]`
for offline HTML usage.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# Matches chapter header line: e.g. "**Chương 1** **NHẬP MÔN ...**" or "**Chương 3**"
CHAPTER_RE = re.compile(r"^\*{0,3}Chương\s+(\d+)\*{0,3}(.*)$", re.IGNORECASE)

# Matches a table-wrapped major section, e.g.: "| 2. | NHÀ NƯỚC XÃ HỘI CHỦ NGHĨA |"
TABLE_MAJOR_SEC_RE = re.compile(r"^\|\s*(\d+)\.\s*\|\s*(.+?)\s*\|$")

# Matches normal major section, e.g.:
#   "1. SỰ RA ĐỜI CỦA CHỦ NGHĨA XÃ HỘI KHOA HỌC"
#   "2\. GIAI ĐOẠN PHÁT TRIỂN CƠ BẢN CỦA CHỦ NGHĨA XÃ HỘI KHOA HỌC"
#   "3 QUAN HỆ DÂN TỘC VÀ TÔN GIÁO Ở VIỆT NAM"
MAJOR_SEC_RE = re.compile(r"^(\d+)(?:\\\.|\.)?\s+(.+)$")

# Matches image placeholders and base64 reference definitions
IMG_REF_RE = re.compile(r"^!\[[^\]]*\]\[[^\]]+\]$")
IMG_DEF_RE = re.compile(r"^\[[^\]]+\]:\s*data:image/", re.IGNORECASE)

# Matches standalone page numbers (1..999)
PAGE_NUM_RE = re.compile(r"^\d{1,3}$")

# Matches markdown table separator rows like "| --- | --- |" or "| ---: | --- |"
TABLE_SEP_RE = re.compile(r"^\|\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|$")


def strip_md_wrappers(text: str) -> str:
    """Remove markdown bold/italic markers and collapse extra spaces."""
    text = re.sub(r"[*_]+", "", text)
    text = text.replace("\\.", ".")
    return re.sub(r"\s+", " ", text).strip()


def is_uppercase_word(word: str) -> bool:
    """Return True if a token contains at least one letter and is all uppercase."""
    cleaned = re.sub(r"[^A-Za-zÀ-ỹà-ỹ0-9]", "", word)
    letters = [ch for ch in cleaned if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters)


def is_all_caps_title(text: str) -> bool:
    """Check whether cleaned text is a chapter continuation title (all uppercase)."""
    clean = strip_md_wrappers(text)
    if not clean:
        return False
    letters = [ch for ch in clean if ch.isalpha()]
    return len(letters) >= 4 and all(ch.isupper() for ch in letters)


def split_major_section_heading_and_body(rest: str) -> tuple[str, str] | None:
    """
    If `rest` begins with an ALL-CAPS major section title (at least 2 uppercase words),
    separate the ALL-CAPS title from any trailing normal-case body text on the same line.
    Returns (title, trailing_body) or None if it does not look like a major section.
    """
    clean_rest = rest.strip()
    tokens = clean_rest.split()
    if len(tokens) < 2:
        return None

    # Count leading tokens that belong to the ALL-CAPS heading
    # (uppercase words or pure punctuation like "-", ",", ":")
    title_tokens: list[str] = []
    upper_word_count = 0
    for tok in tokens:
        stripped_tok = strip_md_wrappers(tok)
        if not stripped_tok:
            continue
        if is_uppercase_word(stripped_tok):
            title_tokens.append(stripped_tok)
            upper_word_count += 1
        elif all(not ch.isalpha() for ch in stripped_tok) and title_tokens:
            title_tokens.append(stripped_tok)
        else:
            break

    if upper_word_count < 2:
        return None

    # Trim trailing standalone punctuation from title if body follows
    while title_tokens and all(not ch.isalpha() for ch in title_tokens[-1]):
        title_tokens.pop()

    title = " ".join(title_tokens).strip()
    trailing_tokens = tokens[len(title_tokens) :]
    trailing_body = " ".join(trailing_tokens).strip()
    return title, trailing_body


def clean_content_lines(raw_lines: list[str]) -> str:
    """Clean PDF-to-Markdown artifacts while preserving readable Markdown formatting."""
    cleaned: list[str] = []

    for line in raw_lines:
        s = line.strip()

        # Skip image watermarks, base64 image definitions, and standalone page numbers
        if IMG_REF_RE.match(s) or IMG_DEF_RE.match(s) or PAGE_NUM_RE.match(s):
            continue

        # Skip markdown table separator rows from broken PDF table conversions
        if TABLE_SEP_RE.match(s):
            continue

        # Flatten broken single-row PDF table artifacts: "| a | b |" -> "a b"
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            cells = [c for c in cells if c]
            s = " ".join(cells)

        # Unescape common pandoc/pdf-to-md escapes
        s = re.sub(r"^\\-\s*", "- ", s)
        s = re.sub(r"^(\d+)\\\.\s*", r"\1. ", s)

        # Merge adjacent split bold/italic spans: "**foo** **bar**" -> "**foo bar**"
        s = re.sub(r"\*\*\*\s+\*\*\*", " ", s)
        s = re.sub(r"\*\*\s+\*\*", " ", s)
        s = re.sub(r"_\s+_", " ", s)

        # Collapse multiple blank lines
        if not s:
            if cleaned and cleaned[-1] != "":
                cleaned.append("")
            continue

        cleaned.append(s)

    # Strip leading/trailing blank lines
    while cleaned and cleaned[0] == "":
        cleaned.pop(0)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()

    return "\n\n".join(
        "\n".join(block)
        for block in _split_blocks(cleaned)
    )


def _split_blocks(lines: list[str]) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if line == "":
            if current:
                blocks.append(current)
                current = []
        else:
            current.append(line)
    if current:
        blocks.append(current)
    return blocks


def parse_markdown(md_text: str) -> list[dict]:
    lines = md_text.splitlines()
    chapters: list[dict] = []
    current_chapter: dict | None = None
    current_section: dict | None = None
    expecting_chapter_title = False

    def finalize_section() -> None:
        nonlocal current_section
        if current_section is not None:
            current_section["content"] = clean_content_lines(
                current_section.pop("_raw_lines")
            )
            current_section = None

    for raw_line in lines:
        s = raw_line.strip()

        # Always ignore base64 definitions and image placeholders at top level
        if IMG_DEF_RE.match(s) or IMG_REF_RE.match(s):
            continue

        # 1. Detect Chapter heading
        chap_match = CHAPTER_RE.match(s)
        if chap_match:
            finalize_section()
            chap_num = int(chap_match.group(1))
            chap_title = strip_md_wrappers(chap_match.group(2))
            current_chapter = {
                "id": f"chuong-{chap_num}",
                "number": chap_num,
                "chapterLabel": f"Chương {chap_num}",
                "title": chap_title,
                "sections": [],
            }
            chapters.append(current_chapter)
            expecting_chapter_title = True
            continue

        if current_chapter is None:
            continue

        # 2. Check if the next non-empty line is a continuation of the Chapter title
        if expecting_chapter_title:
            if not s:
                continue
            # If it's a major section (starts with a digit), chapter title is done
            if not re.match(r"^\d", strip_md_wrappers(s)) and is_all_caps_title(s):
                extra_title = strip_md_wrappers(s)
                if current_chapter["title"]:
                    current_chapter["title"] = f"{current_chapter['title']} {extra_title}"
                else:
                    current_chapter["title"] = extra_title
                continue
            else:
                expecting_chapter_title = False

        # 3. Detect table-wrapped Major Section (e.g. "| 2. | NHÀ NƯỚC XÃ HỘI CHỦ NGHĨA |")
        table_sec_match = TABLE_MAJOR_SEC_RE.match(s)
        if table_sec_match:
            sec_num = int(table_sec_match.group(1))
            sec_rest = table_sec_match.group(2)
            split_res = split_major_section_heading_and_body(sec_rest)
            if split_res is not None:
                sec_title, trailing_body = split_res
                finalize_section()
                current_section = {
                    "id": f"chuong-{current_chapter['number']}-muc-{sec_num}",
                    "number": sec_num,
                    "title": sec_title,
                    "_raw_lines": [trailing_body] if trailing_body else [],
                }
                current_chapter["sections"].append(current_section)
                continue

        # 4. Detect standard Major Section (1., 2\., 3 ..., followed by ALL-CAPS title)
        sec_match = MAJOR_SEC_RE.match(s)
        if sec_match:
            sec_num = int(sec_match.group(1))
            sec_rest = sec_match.group(2)
            # Guard against subsection numbers like "1.1 ..." or "2.2.1 ..."
            if not re.match(r"^\d", sec_rest.strip()):
                split_res = split_major_section_heading_and_body(sec_rest)
                if split_res is not None:
                    sec_title, trailing_body = split_res
                    finalize_section()
                    current_section = {
                        "id": f"chuong-{current_chapter['number']}-muc-{sec_num}",
                        "number": sec_num,
                        "title": sec_title,
                        "_raw_lines": [trailing_body] if trailing_body else [],
                    }
                    current_chapter["sections"].append(current_section)
                    continue

        # 5. Otherwise, append line to current section's content
        if current_section is not None:
            current_section["_raw_lines"].append(raw_line)

    finalize_section()
    return chapters


def find_default_input(repo_root: Path) -> Path:
    direct = repo_root / "raw_md.md"
    if direct.is_file():
        return direct
    raw_dir = repo_root / "raw_md"
    if raw_dir.is_dir():
        md_files = sorted(raw_dir.glob("*.md"))
        if md_files:
            return md_files[0]
    raise FileNotFoundError(
        "Không tìm thấy file Markdown nguồn (raw_md.md hoặc raw_md/*.md)."
    )


def export_to_js(data: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    json_str = json.dumps(data, ensure_ascii=False, indent=2)
    js_content = (
        "// Auto-generated by scripts/parse_theory.py\n"
        "// Offline theory dataset grouped by Chapter and Major Section\n"
        f"const THEORY_DATA = {json_str};\n"
    )
    output_path.write_text(js_content, encoding="utf-8")


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent

    parser = argparse.ArgumentParser(
        description="Tách file lý thuyết Markdown theo Chương và Mục lớn ra data/theory.js"
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=None,
        help="Đường dẫn file Markdown nguồn (mặc định tự tìm raw_md.md hoặc raw_md/*.md)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=repo_root / "data" / "theory.js",
        help="Đường dẫn file JS xuất ra (mặc định: data/theory.js)",
    )
    args = parser.parse_args()

    input_path = args.input if args.input is not None else find_default_input(repo_root)
    md_text = input_path.read_text(encoding="utf-8")
    chapters = parse_markdown(md_text)
    export_to_js(chapters, args.output)

    total_sections = sum(len(ch["sections"]) for ch in chapters)
    print(f"Input : {input_path}")
    print(f"Output: {args.output}")
    print(f"Parsed: {len(chapters)} chương, {total_sections} mục lớn\n")
    for ch in chapters:
        print(f"- {ch['chapterLabel']}: {ch['title']} ({len(ch['sections'])} mục)")
        for sec in ch["sections"]:
            print(f"    {sec['number']}. {sec['title']} [{len(sec['content'])} ký tự]")

    return 0


if __name__ == "__main__":
    sys.exit(main())
