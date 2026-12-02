"""Experimental sentence-aware source slices, with protected-name boundaries."""

import re

POLICY = "sentence-names-v1"


def semantic_segments(text, limit=120, protected_terms=()):
    if type(limit) is not int or not 40 <= limit <= 600 or not isinstance(text, str) or not text.strip():
        raise ValueError("Valid script and segmentation limit 40..600 required")
    spans = []
    for term in protected_terms:
        if not isinstance(term, str) or not term:
            continue
        spans.extend(
            (m.start(), m.end()) for m in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text)
        )
    # Multiword ASCII names are heuristic protection, not a pronunciation assertion.
    spans.extend(
        (m.start(), m.end())
        for m in re.finditer(r"\b[A-Z][a-z]+(?:(?: [A-Z][a-z]+)|(?:-[a-z]+)){1,2}\b", text)
    )

    def safe(position):
        return not any(start < position < end for start, end in spans)

    result = []
    start = 0
    while start < len(text):
        if len(text) - start <= limit:
            result.append(text[start:])
            break
        bound = start + limit
        candidates = [
            m.end()
            for m in re.finditer(r'\n\s*\n|[.!?…][”"\')\]]*\s+', text[start:bound])
            if safe(start + m.end())
            and m.end() >= 20
            and not re.search(r'\b(?:TS|ThS|PGS|GS|Dr|Mr|Mrs)\.[”"\')\]]*\s*$', text[start : start + m.end()])
        ]
        if candidates:
            end = start + candidates[-1]
        else:
            spaces = [
                m.end() + start for m in re.finditer(r"\s+", text[start:bound]) if safe(start + m.end())
            ]
            if not spaces:
                raise ValueError("Protected name/word exceeds segment limit; choose a larger safe limit")
            clauses = [
                m.end() + start for m in re.finditer(r"[,;:]\s+", text[start:bound]) if safe(start + m.end())
            ]
            end = clauses[-1] if clauses and clauses[-1] - start >= limit // 2 else spaces[-1]
        result.append(text[start:end])
        start = end
    assert "".join(result) == text
    return result


def narration_segments(text, limit=140, protected_terms=()):
    """Opt-in paragraph-first, word/name-safe source slices; no spelling changes."""
    if type(limit) is not int or not 40 <= limit <= 140:
        raise ValueError("Narration chunk limit must be within the reviewed 40..140 range")
    cuts = [m.end() for m in re.finditer(r"\n[ \t]*\r?\n[ \t]*", text)] + [len(text)]
    result, start = [], 0
    for end in cuts:
        part = text[start:end]
        if part.strip():
            result.extend(semantic_segments(part, limit, protected_terms))
        elif result:
            result[-1] += part
        elif part:
            continue
        start = end
    if not result or "".join(result) != text:
        raise ValueError("Narration segmentation must preserve all source text")
    return result
