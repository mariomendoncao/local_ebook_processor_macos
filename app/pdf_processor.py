import os
import re
from dataclasses import dataclass
from typing import List, Tuple, Iterable, Optional

"""
Core PDF text processing utilities used by the GUI.

Note: Heavy third-party modules (pdfplumber, pypdf, reportlab) are imported
on-demand inside functions to allow importing this module in environments
without those dependencies when only pure text helpers are needed (e.g., tests).
"""


@dataclass
class LoadedPDF:
    path: str
    page_texts: List[str]
    page_count: int
    title: Optional[str] = None


def load_pdf_texts(path: str) -> LoadedPDF:
    """Load per-page text using pdfplumber and basic metadata using pypdf.

    Returns a LoadedPDF with raw (unprocessed) page texts.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(path)

    # Metadata via pypdf
    title = None
    try:
        from pypdf import PdfReader  # local import
        reader = PdfReader(path)
        title = (reader.metadata.title if reader.metadata else None) or None
    except Exception:
        # Non-fatal
        pass

    page_texts: List[str] = []
    import pdfplumber  # local import
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            try:
                txt = page.extract_text(x_tolerance=2, y_tolerance=2) or ""
            except Exception:
                txt = ""
            page_texts.append(txt)

    return LoadedPDF(path=path, page_texts=page_texts, page_count=len(page_texts), title=title)


# --------------------------- Cleaning utilities ---------------------------

_roman_re = re.compile(r"^[IVXLCDMivxlcdm]+$")
_digits_re = re.compile(r"^\d+$")
_page_pat_re = re.compile(r"^(?:p|page)\s*\d+(?:\s*/\s*\d+)?\.?$", re.IGNORECASE)
_digits_pair_re = re.compile(r"^\d+\s*/\s*\d+$")


def _is_page_number_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    # Remove common dashes and bullets around page numbers
    s_clean = re.sub(r"[\s\-–—•]+", "", s)
    if _digits_re.fullmatch(s_clean):
        return True
    if _roman_re.fullmatch(s_clean):
        return True
    if _digits_pair_re.fullmatch(s.replace(" ", "")):
        return True
    if _page_pat_re.fullmatch(s):
        return True
    return False


def _strip_headers_footers(lines: List[str]) -> List[str]:
    """Remove likely page numbers specifically when lines are very short
    and appear as standalone lines. We check all lines but this mostly catches
    header/footer page numbers.
    """
    # Remove from starts/ends first (common placement), but ultimately remove all
    out: List[str] = []
    for i, ln in enumerate(lines):
        if _is_page_number_line(ln):
            continue
        out.append(ln)
    return out


def _normalize_whitespace(s: str) -> str:
    # Remove spaces before punctuation, condense multiple spaces
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"\s+", " ", s)
    # Normalize paragraph spacing
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _merge_paragraph_lines(lines: Iterable[str]) -> List[str]:
    """Merge wrapped lines into paragraphs. Blank lines delimit paragraphs.
    Also un-hyphenate word breaks across line joins without introducing spaces.
    """
    paras: List[str] = []
    buf: str = ""
    join_without_space = False  # set when previous line ended with hyphen
    for raw in lines:
        ln_raw = raw.rstrip()
        if not ln_raw.strip():
            # paragraph boundary
            paras.append(buf.strip()) if buf.strip() else paras.append("")
            buf = ""
            join_without_space = False
            continue
        # Detect and remove hyphen at end-of-line
        ended_hyphen = bool(re.search(r"(\w)-\s*$", ln_raw))
        ln = re.sub(r"(\w)-\s*$", r"\1", ln_raw).strip()
        if not buf:
            buf = ln
        else:
            buf = buf + ("" if join_without_space else " ") + ln
        join_without_space = ended_hyphen
    if buf:
        paras.append(buf.strip())
    # Remove consecutive empty paragraphs to a single blank
    compact: List[str] = []
    prev_blank = False
    for p in paras:
        blank = (p.strip() == "")
        if blank and prev_blank:
            continue
        compact.append(p)
        prev_blank = blank
    return compact


def clean_page_text(raw_text: str) -> str:
    # Split into lines, remove obvious page numbers, then merge lines into paragraphs
    lines = raw_text.splitlines()
    lines = _strip_headers_footers(lines)
    paragraphs = _merge_paragraph_lines(lines)
    # Join paragraphs with double newline
    text = "\n\n".join(paragraphs)
    # Normalize spaces and punctuation spacing
    text = _normalize_whitespace(text)
    # Expand common abbreviations to avoid false sentence splits
    text = normalize_abbreviations(text)
    return text


def normalize_abbreviations(text: str) -> str:
    """Expand common Portuguese abbreviations to avoid wrong TTS splitting.

    Rules use regex to match only when the abbreviation stands as a separate
    token (not inside another word), typically written with a trailing dot.
    Handles upper/lower/title case and tries to preserve the case style.
    """

    def apply_case(expansion: str, matched_text: str) -> str:
        letters = ''.join(ch for ch in matched_text if ch.isalpha())
        if not letters:
            return expansion
        if letters.isupper():
            return expansion.upper()
        if letters.islower():
            return expansion.lower()
        # Title/mixed-case: capitalize first word only
        words = expansion.split()
        if not words:
            return expansion
        words[0] = words[0][:1].upper() + words[0][1:].lower()
        for i in range(1, len(words)):
            words[i] = words[i].lower()
        return ' '.join(words)

    subs: list[tuple[re.Pattern, callable]] = []

    def add_simple(pattern: str, expansion: str, flags=re.IGNORECASE):
        rx = re.compile(pattern, flags)

        def repl(m: re.Match) -> str:
            return apply_case(expansion, m.group(0))

        subs.append((rx, repl))

    # Titles and treatments
    add_simple(r"(?<!\w)Sr\.(?!\w)", "Senhor")
    add_simple(r"(?<!\w)Sra\.(?!\w)", "Senhora")
    add_simple(r"(?<!\w)Srta\.(?!\w)", "Senhorita")
    add_simple(r"(?<!\w)Dr\.(?!\w)", "Doutor")
    add_simple(r"(?<!\w)Dra\.(?!\w)", "Doutora")
    add_simple(r"(?<!\w)Prof\.(?!\w)", "Professor")
    add_simple(r"(?<!\w)Profa\.(?!\w)", "Professora")
    add_simple(r"(?<!\w)Eng\.(?!\w)", "Engenheiro")
    add_simple(r"(?<!\w)Arq\.(?!\w)", "Arquiteto")
    add_simple(r"(?<!\w)Pe\.(?!\w)", "Padre")

    # Common abbreviations
    add_simple(r"(?<!\w)etc\.(?!\w)", "etcetera")
    subs.append((re.compile(r"(?<!\w)p\.ex\.(?!\w)", re.IGNORECASE),
                 lambda m: apply_case("por exemplo", m.group(0))))
    add_simple(r"(?<!\w)aprox\.(?!\w)", "aproximadamente")
    add_simple(r"(?<!\w)qtd\.(?!\w)", "quantidade")
    add_simple(r"(?<!\w)qtde\.(?!\w)", "quantidade")
    add_simple(r"(?<!\w)obs\.(?!\w)", "observação")

    # Legal and administrative
    add_simple(r"(?<!\w)Art\.(?!\w)", "Artigo")
    add_simple(r"(?<!\w)Inc\.(?!\w)", "Inciso")
    add_simple(r"(?<!\w)Par\.(?!\w)", "Parágrafo")
    add_simple(r"(?<!\w)Cap\.(?!\w)", "Capítulo")
    add_simple(r"(?<!\w)Vol\.(?!\w)", "Volume")

    # Religion and culture
    add_simple(r"(?<!\w)Sto\.(?!\w)", "Santo")
    add_simple(r"(?<!\w)Sta\.(?!\w)", "Santa")

    # Special: 'S.' before Name -> 'São <Name>' (requires uppercase following letter)
    # Keep the whitespace after the dot; replace entire 'S.' + spaces with 'São '
    def repl_sao(m: re.Match) -> str:
        s = m.group(1)
        # For 'S.' we prefer Title-case when 'S' is uppercase, not full uppercase
        if s.isupper():
            return "São "
        if s.islower():
            return "são "
        return "São "

    subs.append((re.compile(r"(?<!\w)(S)\.\s+(?=[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ])", re.IGNORECASE), repl_sao))

    # Apply all substitutions sequentially
    out = text
    for rx, repl in subs:
        out = rx.sub(repl, out)
    return out


def merge_pages_continuous(page_texts: List[str], include_indices: List[int]) -> Tuple[str, List[int], List[int]]:
    """Clean each page and merge to a continuous text.

    Returns:
    - merged_text
    - page_start_offsets (char index in merged_text for each included page start)
    - page_end_offsets (char index for each included page end, inclusive)
    """
    merged_parts: List[str] = []
    start_offsets: List[int] = []
    end_offsets: List[int] = []
    cursor = 0
    for idx in include_indices:
        cleaned = clean_page_text(page_texts[idx])
        start_offsets.append(cursor)
        merged_parts.append(cleaned)
        cursor += len(cleaned)
        end_offsets.append(cursor - 1 if cleaned else cursor)
        # Insert paragraph break between pages to avoid collisions if needed
        merged_parts.append("\n\n")
        cursor += 2  # account for two newlines
    if merged_parts:
        # Remove trailing extra newlines appended after the last page
        if merged_parts[-1] == "\n\n":
            merged_parts.pop()
            cursor -= 2
            if end_offsets:
                end_offsets[-1] = cursor - 1
    merged_text = "".join(merged_parts)
    return merged_text, start_offsets, end_offsets


def _find_allowed_boundaries(text: str) -> List[int]:
    """Compatibility wrapper: delegate to the safer implementation."""
    return _find_allowed_boundaries2(text)


def compute_split_offsets(merged_text: str, page_end_offsets: List[int], pages_per_block: int) -> List[int]:
    """Compute smart split offsets (character indices into merged_text).

    Targets are around every N included pages; we choose the nearest allowed
    boundary at or after the target page end.
    Returns a list of split offsets (end positions for each block, excluding the final EOF).
    """
    if not merged_text:
        return []
    if pages_per_block <= 0:
        pages_per_block = 50
    allowed = _find_allowed_boundaries2(merged_text)
    if not allowed:
        # fallback: no allowed boundaries found; no splits
        return []

    splits: List[int] = []
    total_pages = len(page_end_offsets)
    # For k=1.., choose page index k*N - 1 as target end page
    k = pages_per_block
    while k < total_pages:
        target_offset = page_end_offsets[k - 1]
        # find nearest allowed boundary >= target_offset, else take last <= target
        pos = None
        # first try forward
        for b in allowed:
            if b >= target_offset:
                pos = b
                break
        # if none forward, take the last allowed before target
        if pos is None:
            for b in reversed(allowed):
                if b <= target_offset:
                    pos = b
                    break
        if pos is not None:
            if not splits or pos > splits[-1]:
                splits.append(pos)
        k += pages_per_block
    return splits


def _find_allowed_boundaries2(text: str) -> List[int]:
    """Like _find_allowed_boundaries, but with safer quote handling.
    Returns indices after boundaries where splitting is allowed.
    """
    boundaries: List[int] = []
    for m in re.finditer(r"\n\n", text):
        boundaries.append(m.end())
    for m in re.finditer(r"(?<!\d)([\.!\?;])(?!\d)", text):
        j = m.end(1)
        closers = {'"', "'", '\u2019', '\u201D', ')', ']'}
        while j < len(text) and text[j] in closers:
            j += 1
        while j < len(text) and text[j] == ' ':
            j += 1
        boundaries.append(j)
    boundaries = sorted(set(boundaries))
    return boundaries


def split_text_by_offsets(text: str, offsets: List[int]) -> List[str]:
    if not text:
        return []
    if not offsets:
        return [text]
    blocks: List[str] = []
    prev = 0
    for off in offsets:
        blocks.append(text[prev:off].strip())
        prev = off
    blocks.append(text[prev:].strip())
    return blocks


def _escape_for_paragraph(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def export_text_to_pdf(text: str, out_path: str, page_size=None, margin_cm: float = 2.0, base_font_size: int = 11) -> None:
    """Render cleaned text to a simple paginated PDF using reportlab.
    Splits paragraphs on double newlines.
    """
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Local imports
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

    if page_size is None:
        page_size = A4

    doc = SimpleDocTemplate(
        out_path,
        pagesize=page_size,
        leftMargin=margin_cm * cm,
        rightMargin=margin_cm * cm,
        topMargin=margin_cm * cm,
        bottomMargin=margin_cm * cm,
    )
    styles = getSampleStyleSheet()
    normal = styles["Normal"]
    normal.fontName = "Helvetica"
    normal.fontSize = base_font_size
    normal.leading = int(base_font_size * 1.4)

    flow = []
    # Split on double newlines; keep empty paragraphs as small spacers
    paragraphs = re.split(r"\n\n", text)
    for para in paragraphs:
        if para.strip():
            flow.append(Paragraph(_escape_for_paragraph(para.strip()), normal))
            flow.append(Spacer(1, 6))
        else:
            flow.append(Spacer(1, 6))

    doc.build(flow)


def export_blocks(base_name: str, blocks: List[str], out_dir: str, export_format: str = "pdf") -> List[str]:
    """Export blocks to the chosen format (pdf or txt).
    Returns list of created file paths.
    """
    os.makedirs(out_dir, exist_ok=True)
    out_paths: List[str] = []
    for i, block_text in enumerate(blocks, start=1):
        suffix = f"_block{i:02d}"
        if export_format.lower() == "txt":
            txt_out = os.path.join(out_dir, f"{base_name}{suffix}.txt")
            with open(txt_out, "w", encoding="utf-8") as f:
                f.write(block_text)
            out_paths.append(txt_out)
        else:
            pdf_out = os.path.join(out_dir, f"{base_name}{suffix}.pdf")
            export_text_to_pdf(block_text, pdf_out)
            out_paths.append(pdf_out)
    return out_paths
