"""Friendly form defaults; the production domain retains its explicit-name contract."""

import json
import re
from pathlib import Path


def prepare_creation(name, text, parameters="", file=None):
    if file:
        path = Path(file)
        if path.suffix.lower() not in (".txt", ".md"):
            raise ValueError("Chỉ nhận tệp TXT hoặc Markdown (.md).")
        if path.stat().st_size > 4 * 1024**2:
            raise ValueError("Tệp quá lớn. Hãy chọn tệp nhỏ hơn 4 MiB.")
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeError as exc:
            raise ValueError(
                "Không đọc được tiếng Việt trong tệp. Hãy lưu tệp bằng UTF-8 rồi nhập lại."
            ) from exc
    text = text or ""
    if not text.strip():
        raise ValueError(
            "Bạn chưa nhập kịch bản. Hãy dán nội dung hoặc chọn một tệp TXT trước khi tạo bản thu."
        )
    if len(text) > 1000000:
        raise ValueError("Kịch bản vượt giới hạn 1 triệu ký tự. Hãy chia thành các bản thu nhỏ hơn.")
    name = (name or "").strip()
    if not name:
        name = Path(file).stem if file else re.sub(r"\s+", " ", text.strip())[:64].rstrip(" ,.;:!?")
    try:
        params = json.loads(parameters) if (parameters or "").strip() else None
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Tham số nâng cao chưa đúng định dạng JSON. Có thể để trống để dùng thiết lập mặc định."
        ) from exc
    if params is not None and not isinstance(params, dict):
        raise ValueError('Tham số nâng cao phải là một đối tượng JSON, ví dụ {"speed": 1}.')
    return name or "Bản thu mới", text, params
