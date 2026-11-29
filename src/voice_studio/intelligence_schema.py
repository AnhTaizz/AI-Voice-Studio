"""Validated annotations; model offsets and story rewrites are never trusted."""

import re

from .text_intelligence import validate_result

SMOKE_TEXT = "Touya gặp Masachika ở thư viện lúc 12 giờ. “CPU này dùng 50% điện,” Touya nói. Cậu nghĩ: Mình nên chờ Yuki. Elena-senpai khẽ gật đầu."
PROMPT_VERSION = "pronunciation-builder-v3"


def obj(properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def string(maximum=200):
    return dict(type="string", minLength=1, maxLength=maximum)


def items(schema, maximum):
    return dict(type="array", items=schema, maxItems=maximum)


NAME = obj(
    dict(
        original_term=string(120),
        language={
            **string(12),
            "pattern": r"^[a-z]{2,3}(?:-[A-Z]{2})?$",
            "description": "ISO language code such as ja, en, vi; und if uncertain",
        },
        native_reading=string(200),
        candidates=items(string(120), 5),
    )
)
SCHEMA = obj(
    dict(
        schema_version=dict(type="integer", enum=[2]),
        names=items(NAME, 30),
        normalizations=items(
            obj(
                dict(
                    source=string(120),
                    spoken=string(120),
                    kind=dict(type="string", enum=["number", "abbreviation", "symbol"]),
                )
            ),
            20,
        ),
        utterances=items(
            obj(
                dict(quote=string(1000), kind=dict(type="string", enum=["dialogue", "thought", "narration"]))
            ),
            30,
        ),
        boundaries=items(obj(dict(after_quote=string(1000))), 30),
    )
)


def check_schema(value, schema):
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict) or set(value) != set(schema["properties"]):
            raise ValueError("Structured JSON không đúng object schema")
        for key, subschema in schema["properties"].items():
            check_schema(value[key], subschema)
    elif kind == "array":
        if not isinstance(value, list) or len(value) > schema["maxItems"]:
            raise ValueError("Structured array vượt giới hạn")
        for item in value:
            check_schema(item, schema["items"])
    elif kind == "string":
        if not isinstance(value, str) or not schema.get("minLength", 0) <= len(value) <= schema.get(
            "maxLength", 2000
        ):
            raise ValueError("Structured string vượt giới hạn")
    elif kind == "integer" and type(value) is not int:
        raise ValueError("Structured integer không hợp lệ")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError("Structured enum không hợp lệ")


def wire_schema(schema):
    """Use the documented API subset; enforce additional bounds locally after decoding."""
    result = {}
    for key, value in schema.items():
        if key in ("minLength", "maxLength", "pattern", "maxItems", "minItems"):
            continue
        if key == "properties":
            result[key] = {name: wire_schema(child) for name, child in value.items()}
        elif key == "items":
            result[key] = wire_schema(value)
        else:
            result[key] = value
    return result


def anchor(text, quote):
    if text.count(quote) != 1:
        raise ValueError("Trích đoạn không xác định duy nhất trong kịch bản")
    start = text.index(quote)
    return dict(start=start, end=start + len(quote), quote=quote)


def validated_annotations(value, text, provenance, known=()):
    check_schema(value, SCHEMA)
    names = []
    known = {n.casefold() for n in known}
    for name in value["names"]:
        if name["original_term"].casefold() in known:
            continue
        if name["original_term"] not in text or not name["candidates"]:
            raise ValueError("Tên/ứng viên không phù hợp kịch bản")
        names.append(
            {
                **name,
                "native_reading": None if name["native_reading"] == "unknown" else name["native_reading"],
                "candidates": [
                    dict(input=c, provenance=provenance, review_status="UNREVIEWED")
                    for c in name["candidates"]
                ],
                "provenance": provenance,
            }
        )
    result = validate_result(dict(schema_version=1, names=names, suggestions=[]), text)
    normalizations = []
    for rule in value["normalizations"]:
        source = rule["source"]
        if source.casefold() in known:
            continue
        if source not in text or not re.search(r"\d|[A-Z]{2,}|[%$€₫&+°]", source):
            raise ValueError("Chuẩn hóa chỉ dành cho số, viết tắt hoặc ký hiệu có trong nguồn")
        if re.search(r"[<>\[\]{}\r\n]", rule["spoken"]):
            raise ValueError("Cách đọc cần văn bản thuần")
        normalizations.append({**rule, "review_status": "UNREVIEWED", "provenance": provenance})
    utterances = [{**anchor(text, u["quote"]), "kind": u["kind"]} for u in value["utterances"]]
    ordered = sorted(utterances, key=lambda u: u["start"])
    if any(a["end"] > b["start"] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Nhãn lời kể bị chồng lấn")
    boundaries = []
    for boundary in value["boundaries"]:
        point = anchor(text, boundary["after_quote"])["end"]
        if point >= len(text) or not text[point].isspace():
            continue
        if any(
            m.start() < point < m.end()
            for name in names
            for m in re.finditer(re.escape(name["original_term"]), text)
        ):
            raise ValueError("Không được cắt trong tên riêng")
        end = point
        while end < len(text) and text[end].isspace():
            end += 1
        boundaries.append(dict(kind="boundary", start=point, end=end, before=text[point:end], after="\n"))
    unique = {s["start"]: s for s in boundaries}
    result["suggestions"] = list(unique.values())
    result = validate_result({k: result[k] for k in ("schema_version", "names", "suggestions")}, text)
    result.update(
        normalizations=normalizations,
        utterances=utterances,
        warnings=[
            "Gemini đề xuất chưa được nghe/xác minh. Chuẩn hóa số chỉ là ứng viên cách đọc; kịch bản chưa thay đổi."
        ],
    )
    return result
