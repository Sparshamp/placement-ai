# app/features/interview_simulation/resume_reader.py
import io

def extract_resume_text(raw_bytes: bytes, filename: str) -> str:
    name = filename.lower()

    if name.endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages).strip()

    elif name.endswith(".docx"):
        from docx import Document
        doc = Document(io.BytesIO(raw_bytes))
        return "\n".join(p.text for p in doc.paragraphs).strip()

    elif name.endswith(".doc"):
        return _read_legacy_doc(raw_bytes)

    elif name.endswith(".txt"):
        return raw_bytes.decode("utf-8", errors="ignore").strip()

    raise ValueError("Unsupported file format. Use .pdf, .doc, .docx, or .txt")

def _read_legacy_doc(raw_bytes: bytes) -> str:
    """Old binary .doc: needs `antiword` or LibreOffice on the server (python-docx can't read it)."""
    import os, shutil, subprocess, tempfile

    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.doc")
        with open(src, "wb") as f:
            f.write(raw_bytes)

        if shutil.which("antiword"):
            out = subprocess.run(["antiword", src], capture_output=True, timeout=30)
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout.decode("utf-8", errors="ignore").strip()

        office = shutil.which("soffice") or shutil.which("libreoffice")
        if office:
            subprocess.run(
                [office, "--headless", "--convert-to", "txt:Text", "--outdir", tmp, src],
                capture_output=True, timeout=90,
            )
            txt = os.path.join(tmp, "in.txt")
            if os.path.exists(txt):
                with open(txt, encoding="utf-8", errors="ignore") as f:
                    return f.read().strip()

    raise ValueError(
        "Old .doc files need antiword or LibreOffice installed on the server. "
        "Please upload a .docx or PDF instead."
    )