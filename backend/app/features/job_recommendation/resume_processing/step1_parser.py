"""Extract raw text from a resume file. Supports .docx, .pdf, .txt.

Uses pdfplumber (already in this project's interview feature) instead of
pdfminer so we do not add a duplicate PDF library.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".txt"}


_W_P, _W_T = qn("w:p"), qn("w:t")
_W_TAB, _W_BR, _W_CR = qn("w:tab"), qn("w:br"), qn("w:cr")
_W_NUMPR, _W_NUMID = qn("w:numPr"), qn("w:numId")
_W_PPR, _W_PSTYLE, _W_VAL = qn("w:pPr"), qn("w:pStyle"), qn("w:val")
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _own_text(element) -> str:
    out = []
    for child in element:
        if child.tag == _W_P:
            continue
        if child.tag == _W_T:
            out.append(child.text or "")
        elif child.tag in (_W_TAB, _W_BR, _W_CR):
            out.append(" ")
        else:
            out.append(_own_text(child))
    return "".join(out)


def _is_list_item(p_el) -> bool:
    ppr = p_el.find(_W_PPR)
    if ppr is None:
        return False
    numpr = ppr.find(_W_NUMPR)
    if numpr is not None:
        num_id = numpr.find(_W_NUMID)
        if num_id is None or num_id.get(_W_VAL) != "0":
            return True
    style = ppr.find(_W_PSTYLE)
    return style is not None and (style.get(_W_VAL) or "").lower().startswith("list")


def parse_docx_bytes(raw: bytes) -> str:
    doc = Document(io.BytesIO(raw))
    lines = []
    for p_el in doc.element.body.iter(_W_P):
        if any(a.tag == _MC_FALLBACK for a in p_el.iterancestors()):
            continue
        text = " ".join(_own_text(p_el).split())
        if not text:
            continue
        lines.append(f"\u2022 {text}" if _is_list_item(p_el) else text)
    return "\n".join(lines)


def parse_pdf_bytes(raw: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
    lines = [line.strip() for page in pages for line in page.splitlines() if line.strip()]
    return "\n".join(lines)


def parse_txt_bytes(raw: bytes) -> str:
    return raw.decode("utf-8", errors="ignore").strip()


def parse_resume_bytes(raw: bytes, filename: str) -> dict:
    """Parse uploaded resume bytes into the dict expected by process_one()."""
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file format. Use .pdf, .docx, or .txt")

    if ext == ".docx":
        text = parse_docx_bytes(raw)
    elif ext == ".pdf":
        text = parse_pdf_bytes(raw)
    else:
        text = parse_txt_bytes(raw)

    if not (text or "").strip():
        raise ValueError("Could not read any text from this resume. The file may be empty or image-only.")

    return {
        "filename": os.path.basename(filename) or "resume",
        "raw_text": text.strip(),
        "file_type": ext.lstrip("."),
    }
