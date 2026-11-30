"""Replaceable text providers, independent of speech engines and compute providers."""

from typing import Protocol


class TextProvider(Protocol):
    id: str
    owns_cache: bool

    def analyze(self, text, known=(), context=None, supplied=None) -> dict: ...


class LocalRulesProvider:
    id = "local"
    owns_cache = False

    def analyze(self, text, known=(), context=None, supplied=None):
        from .text_intelligence import local_result, validate_result

        return validate_result(local_result(text, known), text)


class ManualJSONProvider:
    id = "manual"
    owns_cache = False

    def analyze(self, text, known=(), context=None, supplied=None):
        from .intelligence_schema import validated_annotations
        from .text_intelligence import validate_result

        if isinstance(supplied, dict) and supplied.get("schema_version") == 2:
            return validated_annotations(supplied, text, "manual-json-v2", known)
        return validate_result(supplied, text)


class DisabledProvider:
    id = "disabled"
    owns_cache = False

    def analyze(self, text, known=(), context=None, supplied=None):
        from .text_intelligence import validate_result

        return validate_result(dict(schema_version=1, names=[], suggestions=[]), text)


class UnavailableCLIProvider:
    id = "cli"
    owns_cache = False

    def analyze(self, text, known=(), context=None, supplied=None):
        raise ValueError("CLI provider chưa được bật/xác minh; dùng Local hoặc Manual JSON")
