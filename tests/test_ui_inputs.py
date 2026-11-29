import pytest

from voice_studio.ui_inputs import prepare_creation


def test_blank_name_gets_title_without_changing_script():
    text = "  Buổi sáng trong khu vườn.\nLan mở cửa.  "
    name, spoken, params = prepare_creation("", text)
    assert name == "Buổi sáng trong khu vườn. Lan mở cửa" and spoken == text and params is None
    assert prepare_creation(" Tên của tôi ", text)[0] == "Tên của tôi"


def test_empty_script_and_oversized_script_have_specific_vietnamese_errors():
    with pytest.raises(ValueError, match="chưa nhập kịch bản"):
        prepare_creation("Tên", "  ")
    with pytest.raises(ValueError, match="1 triệu"):
        prepare_creation("Tên", "x" * 1000001)


def test_import_uses_file_title_and_preserves_utf8(tmp_path):
    path = tmp_path / "Tập 01.txt"
    path.write_text("\ufeffKịch bản tiếng Việt.", encoding="utf-8")
    assert prepare_creation("", "ignored", file=path) == (
        "Tập 01",
        "Kịch bản tiếng Việt.",
        None,
    )
    path.write_bytes(b"\xff")
    with pytest.raises(ValueError, match="UTF-8"):
        prepare_creation("", "", file=path)


@pytest.mark.parametrize("parameters", ["{bad}", "[]", "42"])
def test_invalid_advanced_parameters_fail_before_creating_project(parameters):
    with pytest.raises(ValueError, match="JSON"):
        prepare_creation("Tên", "Xin chào", parameters)
