"""Local text intelligence and bounded manual JSON. No network or command execution."""

import hashlib
import json
import re
import unicodedata

STARTER_NAMES = {
    "Touya": ["Touya", "Tô-ya", "Tô ya"],
    "Masachika": ["Masachika", "Ma-sa-chi-ka", "Ma sa chi ka"],
    "Yusho": ["Yusho", "Yu-shô", "Yu shô"],
    "Nonoa": ["Nonoa", "Nô-nô-a", "Nô nô a"],
    "Alisa": ["Alisa", "A-li-sa", "A li sa"],
    "Chisaki": ["Chisaki", "Chi-sa-ki", "Chi sa ki"],
    "Yuki": ["Yuki", "Yu-ki", "Yu ki"],
    "Kuze": ["Kuze", "Ku-zê", "Ku zê"],
    "Elena-senpai": ["Elena-senpai", "Ê-lê-na sen-pai", "Ê lê na sen pai"],
}
STOPWORDS = {
    "Trong",
    "Sau",
    "Khi",
    "Con",
    "Anh",
    "Em",
    "Theo",
    "Ban",
    "Mot",
    "Ngay",
    "Toi",
    "Co",
    "Chi",
    "Tai",
    "The",
    "Va",
}


def text_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def bounded_text(value, maximum=20000):
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        raise ValueError(f"Nội dung phải có 1–{maximum} ký tự. Hãy chọn một đoạn để thử.")
    return value


def candidates(term):
    return [
        {
            "input": value,
            "provenance": "as-written" if value == term else "local-hypothesis-v1",
            "review_status": "UNREVIEWED",
        }
        for value in STARTER_NAMES.get(term, [term])
    ]


def local_result(text, known=()):
    bounded_text(text)
    terms = list(STARTER_NAMES) + list(known)
    terms += [
        m[0]
        for m in re.finditer(r"(?<![\w-])[A-Z][a-z]{1,24}(?:-[a-z]{2,12})?(?![\w-])", text)
        if m[0] not in STOPWORDS
    ]
    found = []
    seen = set()
    for term in terms:
        identity = unicodedata.normalize("NFC", term).casefold()
        if identity in seen or not re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text):
            continue
        seen.add(identity)
        found.append(
            dict(
                original_term=term,
                language="ja" if term in STARTER_NAMES else "und",
                native_reading=None,
                candidates=candidates(term),
                provenance="local-heuristic-v1; language/reading unverified",
            )
        )
    suggestions = []
    for pattern, replacement in [(r"\.{3}", "…"), (r"--", "—"), (r" {2,}", " ")]:
        for match in re.finditer(pattern, text):
            suggestions.append(
                dict(
                    kind="punctuation",
                    start=match.start(),
                    end=match.end(),
                    before=match[0],
                    after=replacement,
                )
            )
    # Suggest whitespace-only sentence boundaries, never insert/rewrite words.
    for match in list(re.finditer(r"(?<=[.!?…]) +", text))[:40]:
        if not any(s["start"] < match.end() and match.start() < s["end"] for s in suggestions):
            suggestions.append(
                dict(kind="boundary", start=match.start(), end=match.end(), before=match[0], after="\n")
            )
    return dict(
        schema_version=1,
        offset_unit="unicode-codepoints",
        names=found[:50],
        suggestions=suggestions[:100],
        warnings=["Tên và ứng viên là gợi ý chưa được nghe duyệt. Có thể nhận nhầm tên hoặc bỏ sót."],
    )


def validate_result(value, text):
    bounded_text(text)
    if not isinstance(value, dict) or set(value) - {
        "schema_version",
        "offset_unit",
        "names",
        "suggestions",
        "warnings",
    }:
        raise ValueError("JSON không đúng schema text-intelligence-v1")
    if (
        value.get("schema_version") != 1
        or value.get("offset_unit", "unicode-codepoints") != "unicode-codepoints"
    ):
        raise ValueError("Schema/offset unit không được hỗ trợ")
    names = value.get("names", [])
    suggestions = value.get("suggestions", [])
    if (
        not isinstance(names, list)
        or len(names) > 50
        or not isinstance(suggestions, list)
        or len(suggestions) > 100
    ):
        raise ValueError("Tối đa 50 tên và 100 đề xuất mỗi batch")
    dedup = {}
    for name in names:
        if not isinstance(name, dict) or set(name) - {
            "original_term",
            "language",
            "native_reading",
            "candidates",
            "provenance",
        }:
            raise ValueError("Trường tên không hợp lệ; không nhận lệnh hoặc approval từ JSON")
        term = bounded_text(name.get("original_term"), 120)
        if not re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text):
            raise ValueError("Tên trong JSON không xuất hiện trong kịch bản")
        language = name.get("language", "und")
        if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Z]{2})?", language):
            raise ValueError("Language cần mã ngôn ngữ; dùng und nếu chưa biết")
        native = name.get("native_reading")
        if native is not None:
            bounded_text(native, 200)
        options = name.get("candidates", [])
        if not isinstance(options, list) or not 1 <= len(options) <= 5:
            raise ValueError("Mỗi tên cần 1–5 ứng viên")
        validated = []
        for option in options:
            if not isinstance(option, dict) or set(option) - {"input", "provenance", "review_status"}:
                raise ValueError("Ứng viên chỉ chứa input và provenance")
            if option.get("review_status", "UNREVIEWED") != "UNREVIEWED":
                raise ValueError("JSON nhập không được tự phê duyệt cách đọc")
            reading = bounded_text(option.get("input"), 120)
            if any(c in reading for c in "<>[]{}\r\n"):
                raise ValueError("Ứng viên cần văn bản đọc thuần, không chứa thẻ/lệnh")
            validated.append(
                dict(
                    input=reading,
                    provenance=str(option.get("provenance", "manual-json"))[:500],
                    review_status="UNREVIEWED",
                )
            )
        dedup[unicodedata.normalize("NFC", term).casefold()] = dict(
            original_term=term,
            language=language,
            native_reading=native,
            candidates=list({c["input"]: c for c in validated}.values()),
            provenance=str(name.get("provenance", "manual-json"))[:500],
        )
    occupied = []
    for suggestion in suggestions:
        if not isinstance(suggestion, dict) or set(suggestion) != {"kind", "start", "end", "before", "after"}:
            raise ValueError("Đề xuất cần kind/start/end/before/after")
        start, end = suggestion["start"], suggestion["end"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError("Vị trí đề xuất không hợp lệ")
        before, after = suggestion["before"], suggestion["after"]
        if (
            not isinstance(before, str)
            or not isinstance(after, str)
            or len(after) > 200
            or text[start:end] != before
        ):
            raise ValueError("Nội dung gốc đã thay đổi hoặc đề xuất quá dài")
        if suggestion["kind"] not in ("punctuation", "symbols", "boundary"):
            raise ValueError("Chỉ hỗ trợ gợi ý dấu câu, ký hiệu và ranh giới")
        if re.sub(r"[\W_]+", "", before) != re.sub(r"[\W_]+", "", after):
            raise ValueError("Không cho phép text intelligence viết lại nội dung truyện")
        if any(a < end and start < b for a, b in occupied):
            raise ValueError("Đề xuất bị chồng lấn")
        occupied.append((start, end))
    return dict(
        schema_version=1,
        offset_unit="unicode-codepoints",
        names=list(dedup.values()),
        suggestions=suggestions,
        warnings=["Ứng viên nhập chưa được xác minh hoặc nghe duyệt."],
    )


class TextIntelligenceRouter:
    def __init__(self, store, providers=None):
        self.store = store
        from .gemini_provider import GeminiTextProvider

        self.gemini = GeminiTextProvider(store)
        from .text_providers import (
            DisabledProvider,
            LocalRulesProvider,
            ManualJSONProvider,
            UnavailableCLIProvider,
        )

        implementations = [
            DisabledProvider(),
            LocalRulesProvider(),
            ManualJSONProvider(),
            UnavailableCLIProvider(),
            self.gemini,
        ]
        self.providers = {p.id: p for p in implementations}
        self.providers.update(providers or {})

    def status(self):
        return [
            dict(id="disabled", available=True, label="Tắt gợi ý; chỉ dùng từ điển đã duyệt"),
            dict(id="local", available=True, label="Từ điển và gợi ý local"),
            dict(id="manual", available=True, label="JSON thủ công"),
            dict(
                id="gemini",
                available=self.gemini.public_status()["configured"],
                label="Gemini API",
                reason=self.gemini.public_status()["reason"],
            ),
            dict(
                id="cli",
                available=False,
                label="CLI provider",
                reason="Chưa xác minh CLI/model/quota/quyền gọi tự động",
            ),
        ]

    def analyze(self, text, mode="local", supplied=None, known=(), context=None):
        bounded_text(text)
        from .dotenv import reject_credentials

        reject_credentials(text)
        if supplied is not None:
            reject_credentials(json.dumps(supplied, ensure_ascii=False))
        if mode not in self.providers:
            raise ValueError("Provider live chưa được cấp quyền/cấu hình; không gửi kịch bản ra ngoài")
        provider = self.providers[mode]
        if provider.owns_cache:
            return provider.analyze(text, known=known, context=context, supplied=supplied)
        body = dict(
            version="text-intelligence-v1",
            text_sha256=text_hash(text),
            mode=mode,
            known=sorted(set(known)),
            supplied=supplied,
        )
        key = text_hash(json.dumps(body, ensure_ascii=False, sort_keys=True))
        try:
            result = self.store.get("intelligence", key)
            return {**result, "cache_hit": True}
        except KeyError:
            pass
        result = provider.analyze(text, known=known, context=context, supplied=supplied)
        result.update(text_sha256=text_hash(text), provider=mode, cache_key=key, cache_hit=False)
        self.store.put("intelligence", key, result)
        return result

    def apply(self, text, cache_key, approved_indices):
        result = self.store.get("intelligence", cache_key)
        if text_hash(text) != result["text_sha256"]:
            raise ValueError("Kịch bản đã thay đổi; hãy tạo diff mới")
        if not isinstance(approved_indices, list) or any(
            type(i) is not int or not 0 <= i < len(result["suggestions"]) for i in approved_indices
        ):
            raise ValueError("Chọn các đề xuất hợp lệ để phê duyệt")
        selected = [result["suggestions"][i] for i in sorted(set(approved_indices))]
        updated = text
        for suggestion in sorted(selected, key=lambda s: s["start"], reverse=True):
            updated = updated[: suggestion["start"]] + suggestion["after"] + updated[suggestion["end"] :]
        return dict(
            original=text,
            updated=updated,
            diff=selected,
            applied_by="explicit_owner_selection",
            persisted=False,
        )
