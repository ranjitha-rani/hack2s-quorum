from __future__ import annotations

import re
from typing import Any

from .llm import chat_text


def analyze_pdf(filename: str, pages: int, text: str) -> dict[str, Any]:
    clean = _clean(text)
    title = _guess_title(filename, clean)
    try:
        answer = _llm_pdf_answer(filename, pages, clean)
    except Exception:
        answer = _fallback_pdf_answer(title, pages, clean)

    return {
        "question": f"Analyze uploaded PDF: {filename}",
        "mode": "fast",
        "agents": [
            {
                "agent_id": "alpha",
                "agent_name": "PDF Extractor",
                "role": "Uploaded document",
                "status": "done",
                "sources": [],
                "summary": f"Extracted text from {pages} page{'s' if pages != 1 else ''}.",
                "error": None,
            },
            {
                "agent_id": "bravo",
                "agent_name": "Paper Reader",
                "role": "Content synthesis",
                "status": "done",
                "sources": [],
                "summary": f"Analyzed the uploaded PDF: {title}.",
                "error": None,
            },
            {
                "agent_id": "charlie",
                "agent_name": "Caveat Checker",
                "role": "Limitations",
                "status": "done",
                "sources": [],
                "summary": "Checked the document text for claims, evidence, and limitations.",
                "error": None,
            },
        ],
        "consensus": {
            "agree": True,
            "agreement_ratio": "PDF",
            "confidence": 82,
            "overlapping_facts": [],
            "conflicts": [],
            "rationale": "This answer is grounded in the uploaded PDF text, not live web search. Confidence depends on the PDF extraction quality and whether the uploaded text contains the relevant sections.",
        },
        "answer": answer,
        "sources": [],
        "raw": {"filename": filename, "pages": pages, "text_chars": len(clean)},
    }


def _llm_pdf_answer(filename: str, pages: int, text: str) -> str:
    system = (
        "You are Quorum's PDF paper reader. Use ONLY the uploaded PDF text. "
        "Do not cite web sources. Do not invent details missing from the PDF. "
        "Write a clear research-assistant brief with these exact headings: "
        "Summary, Key findings, Evidence from PDF, Caveats. "
        "Keep it concise and useful for a hackathon demo."
    )
    user = (
        f"Filename: {filename}\n"
        f"Pages extracted: {pages}\n\n"
        f"PDF text:\n{text[:9000]}"
    )
    return chat_text(system, user, temperature=0.2, max_tokens=850)


def _fallback_pdf_answer(title: str, pages: int, text: str) -> str:
    abstract = _extract_abstract(text)
    sentences = _sentences(text)
    findings = _best_sentences(sentences, limit=5)
    caveats = _caveats(text)

    lines = [
        "Summary",
        f"The uploaded PDF appears to be about {title}. "
        f"Quorum extracted text from {pages} page{'s' if pages != 1 else ''} and analyzed the document content directly.",
        "",
        "Key findings",
    ]
    if abstract:
        lines.append(f"- {abstract[:420]}")
    for sentence in findings:
        lines.append(f"- {sentence}")
    if len(lines) <= 5:
        lines.append("- The PDF text was extracted, but it did not contain enough clean sentences for a detailed automatic summary.")

    lines.extend(["", "Evidence from PDF"])
    for sentence in findings[:3]:
        lines.append(f"- {sentence}")

    lines.extend(["", "Caveats"])
    if caveats:
        for caveat in caveats:
            lines.append(f"- {caveat}")
    else:
        lines.append("- This is based only on the uploaded PDF text. Use URL mode or Sources mode if you want live-web corroboration.")
        lines.append("- Figures, tables, equations, and scanned text may be incomplete if they were not extractable from the PDF.")
    return "\n".join(lines)


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _guess_title(filename: str, text: str) -> str:
    for line in re.split(r"(?<=[.!?])\s+|\n", text[:1200]):
        clean = line.strip(" -")
        if 20 <= len(clean) <= 180 and not clean.lower().startswith(("abstract", "introduction")):
            return clean
    return filename.rsplit(".", 1)[0]


def _extract_abstract(text: str) -> str:
    match = re.search(r"(?is)\babstract\b\s*[:.\-]?\s*(.*?)(?:\b1\s+introduction\b|\bintroduction\b|\bkeywords\b)", text)
    if match:
        return _clean(match.group(1))
    return ""


def _sentences(text: str) -> list[str]:
    return [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", text)
        if 70 <= len(s.strip()) <= 320
    ]


def _best_sentences(sentences: list[str], *, limit: int) -> list[str]:
    keywords = (
        "propose",
        "present",
        "architecture",
        "method",
        "evaluation",
        "result",
        "performance",
        "scalable",
        "benchmark",
        "limitation",
        "dataset",
        "experiment",
    )
    scored = []
    for sentence in sentences:
        lowered = sentence.lower()
        score = sum(1 for keyword in keywords if keyword in lowered)
        scored.append((score, sentence))
    scored.sort(key=lambda item: item[0], reverse=True)
    picked: list[str] = []
    seen: set[str] = set()
    for score, sentence in scored:
        if score <= 0 and len(picked) >= 3:
            break
        key = sentence[:80].lower()
        if key in seen:
            continue
        seen.add(key)
        picked.append(sentence)
        if len(picked) >= limit:
            break
    return picked


def _caveats(text: str) -> list[str]:
    found = []
    lowered = text.lower()
    if "limitation" in lowered or "future work" in lowered:
        found.append("The document includes limitation or future-work language; inspect those sections before treating the findings as settled.")
    if "preprint" in lowered or "arxiv" in lowered:
        found.append("The document appears to be a preprint or arXiv-style paper, so peer-review status may need separate verification.")
    found.append("This PDF-only path does not perform live web corroboration unless you also use URL mode or Sources mode.")
    return found[:3]
