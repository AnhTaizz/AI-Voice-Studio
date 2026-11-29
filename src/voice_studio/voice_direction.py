"""Source-bound intentions and truthful realization for the installed adapters."""

import copy
import re

from .intelligence_schema import check_schema, items, obj, string
from .quality_settings import EXPERIMENT_VERSION, turbo_experiment
from .segmentation import semantic_segments
from .text_intelligence import bounded_text, text_hash
from .workspace import fingerprint

VERSION = "voice-director-lite-v1"
NARRATION = ["Narrator", "Dialogue", "Internal monologue", "Description", "Transition"]
INTENTS = ["neutral", "gentle", "affectionate", "amused", "sad", "tense", "reflective"]
PACES = ["slow", "natural", "brisk"]
PAUSES = ["continuation", "clause", "sentence", "scene"]
DIRECTION_SCHEMA = obj(
    dict(
        schema_version=dict(type="integer", enum=[1]),
        segments=items(
            obj(
                dict(
                    segment_id=string(64),
                    original_text_hash=string(64),
                    narration_type=dict(type="string", enum=NARRATION),
                    speaker_context=string(200),
                    emotional_intent=dict(type="string", enum=INTENTS),
                    emotional_intensity=dict(type="integer"),
                    intended_pace=dict(type="string", enum=PACES),
                    emphasis_spans=items(string(120), 8),
                    pause_intent=dict(type="string", enum=PAUSES),
                    confidence=dict(type="integer"),
                )
            ),
            80,
        ),
    )
)


def contextual_segments(text, limit=120, protected_terms=()):
    """Prefer scene/turn boundaries before length splitting; preserve every source character."""
    bounded_text(text, 20000)
    # A paragraph/explicit turn carries discourse context; short turns are not merged across scenes.
    # Use source offsets to keep separators verbatim.
    cuts = [m.end() for m in re.finditer(r"\n\s*\n|\n(?=[—–])", text)] + [len(text)]
    result, start = [], 0
    for end in cuts:
        part = text[start:end]
        if part.strip():
            result.extend(semantic_segments(part, limit, protected_terms))
        elif result:
            result[-1] += part
        else:
            continue  # Retain a leading blank prefix in the first nonempty source slice.
        start = end
    assert "".join(result) == text
    return result


def source_segments(chunks, ids=None):
    whole = "".join(chunks)
    result, position = [], 0
    for i, text in enumerate(chunks):
        end = position + len(text)
        result.append(
            dict(
                segment_id=ids[i] if ids else text_hash(f"{position}:{end}:" + text)[:32],
                original_text_hash=text_hash(text),
                original=text,
                start=position,
                end=end,
                context_before=whole[max(0, position - 600) : position],
                context_after=whole[end : end + 600],
            )
        )
        position = end
    return result


def local_directions(sources):
    result = []
    for source in sources:
        text = source["original"]
        context = source["context_before"][-200:] + text + source["context_after"][:200]
        kind = "Narrator"
        if re.search(r"nghĩ|tự nhủ|trong lòng|ước gì", text, re.I):
            kind = "Internal monologue"
        elif re.search(r'[“"「]|^\s*[—–]', text):
            kind = "Dialogue"
        elif re.search(r"hôm sau|sáng hôm|vài ngày|bên kia|chuyển|chiều hôm|đêm xuống", text, re.I):
            kind = "Transition"
        elif re.search(r"mưa|nắng|gió|bầu trời|căn phòng|con đường", text, re.I):
            kind = "Description"
        intent = "neutral"
        for name, pattern in [
            ("tense", r"căng thẳng|nín thở|bóng đen|tiếng động|run lên"),
            ("sad", r"buồn|nước mắt|vĩnh biệt|mất đi|nghẹn"),
            ("amused", r"bật cười|buồn cười|hài hước|nhầm"),
            ("affectionate", r"đỏ mặt|thương|nắm tay|rung động"),
            ("reflective", r"tự nhủ|ước gì|nhớ lại|nghĩ"),
            ("gentle", r"dịu|nhẹ nhàng|khẽ|bình yên"),
        ]:
            if re.search(pattern, context, re.I):
                intent = name
                break
        result.append(
            dict(
                segment_id=source["segment_id"],
                original_text_hash=source["original_text_hash"],
                narration_type=kind,
                speaker_context="unknown; local context heuristic",
                emotional_intent=intent,
                emotional_intensity=0 if intent == "neutral" else 1,
                intended_pace="slow" if intent in ("sad", "reflective", "gentle") else "natural",
                emphasis_spans=[],
                pause_intent="scene"
                if text.endswith(("\n\n", "\r\n\r\n"))
                else "sentence"
                if re.search(r'[.!?…][”"\s]*$', text)
                else "continuation",
                confidence=35,
            )
        )
    return dict(schema_version=1, segments=result)


def validate_directions(value, sources):
    check_schema(value, DIRECTION_SCHEMA)
    if len(value["segments"]) != len(sources):
        raise ValueError("Direction plan cần đúng một bản ghi cho mỗi segment")
    for direction, source in zip(value["segments"], sources):
        if any(direction[k] != source[k] for k in ("segment_id", "original_text_hash")):
            raise ValueError("Segment ID/hash đã đổi; phân tích lại ngữ cảnh")
        if not 0 <= direction["emotional_intensity"] <= 3 or not 0 <= direction["confidence"] <= 100:
            raise ValueError("Intensity 0..3; confidence 0..100")
        spans = direction["emphasis_spans"]
        if len(set(spans)) != len(spans) or any(source["original"].count(s) != 1 for s in spans):
            raise ValueError("Emphasis phải là trích đoạn gốc xác định duy nhất")
    return copy.deepcopy(value)


def controls(engine):
    supported = [
        "context_segmentation",
        "punctuation_normalization",
        "additive_pause",
        "fixed_voice_identity",
    ]
    if engine in ("vieneu-nano", "vieneu-turbo"):
        supported += ["fixed_preset_reference"]
    if engine in ("vieneu-nano", "piper"):
        supported += ["speaking_rate"]
    if engine == "vieneu-turbo":
        supported += ["bounded_sampling"]
    return dict(
        version=VERSION,
        engine=engine,
        supported=supported,
        unsupported=[
            "emotion",
            "emotional_intensity",
            "emphasis",
            "speaker_switch",
            "custom_reference_style",
            "phoneme_override",
            "non_verbal_tags",
            "pitch",
            "time_stretch",
        ]
        + ([] if "speaking_rate" in supported else ["speaking_rate"]),
        emotion_control_verified=False,
    )


def realize(direction, source, engine, parameters, pronunciation_references=()):
    validate_directions(dict(schema_version=1, segments=[direction]), [source])
    capability = controls(engine)
    parameters = copy.deepcopy(parameters)
    if "speaking_rate" in capability["supported"]:
        parameters["speed"] = {"slow": 0.92, "natural": 1.0, "brisk": 1.08}[direction["intended_pace"]]
    if "bounded_sampling" in capability["supported"]:
        # A bounded research hypothesis, never a mapping from temperature to emotion.
        parameters["experiment"] = turbo_experiment(dict(version=EXPERIMENT_VERSION, temperature=0.75))
        parameters["experiment"]["version"] = EXPERIMENT_VERSION
    original = source["original"]
    spans = [
        dict(start=original.index(s), end=original.index(s) + len(s), quote=s)
        for s in direction["emphasis_spans"]
    ]
    effective = dict(
        parameters=parameters,
        pause_target_seconds={"continuation": 0.12, "clause": 0.30, "sentence": 0.50, "scene": 0.70}[
            direction["pause_intent"]
        ],
        normalization="punctuation-only-v1",
        reference="unchanged voice identity; no custom reference",
        emotion_applied=False,
        emphasis_applied=False,
        pitch_modified=False,
        supported=capability["supported"],
        unsupported=capability["unsupported"],
        sampling_note="fixed .75 temperature hypothesis; no emotion mapping"
        if engine == "vieneu-turbo"
        else None,
    )
    return dict(
        **source,
        intended=copy.deepcopy(direction),
        effective=effective,
        emphasis_offsets=spans,
        pronunciation_references=list(pronunciation_references),
        supported_controls=capability["supported"],
        unsupported_controls=capability["unsupported"],
        realization_fingerprint=fingerprint(
            dict(version=VERSION, source=source["original_text_hash"], effective=effective)
        ),
    )


def normalize_punctuation(text):
    # Separate spoken transform; no added emotion tags, words, pitch or synthetic emphasis.
    return text.replace("...", "…").replace("--", "—")
