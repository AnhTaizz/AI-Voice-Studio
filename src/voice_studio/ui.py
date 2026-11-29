import json
import os
from pathlib import Path

from .comparison import compare_voices
from .config import Settings
from .contracts import SynthesisRequest
from .library import PREVIEW_TEXT, RATING_FIELDS, VoiceLibrary, default_parameters
from .production import ProductionService
from .studio_ui import mount_studio


def build_app(service=None):
    import gradio as gr

    service = service or ProductionService(Settings.from_env())
    library = VoiceLibrary(service)
    all_rows = library.rows()
    choices = [(f"{r['name']} · {r['engine']}", r["id"]) for r in all_rows]
    initial = "nano-minh-quan" if any(r["id"] == "nano-minh-quan" for r in all_rows) else all_rows[0]["id"]

    def table(rows):
        return [
            [
                r["name"],
                r["engine"],
                r["language"],
                r["gender"],
                r["model_status"],
                r["engine_status"],
                "Có" if r["favorite"] else "",
                "Chưa đánh giá" if r["owner_rating"] is None else f"{r['owner_rating']:.2f}",
                ", ".join(r["tags"]),
                r["id"],
            ]
            for r in rows
        ]

    def refresh(query, engine, language, gender, status, favorites, sort, current):
        rows = library.rows(query, engine, language, gender, status, favorites, sort)
        ids = [row["id"] for row in rows]
        value = current if current in ids else (ids[0] if ids else None)
        return table(rows), gr.Dropdown(
            choices=[(f"{r['name']} · {r['engine']}", r["id"]) for r in rows],
            value=value,
        )

    def selected(voice):
        if not voice:
            return {}, None, [], False, *([None] * 5), "", ""
        details = library.details(voice)
        preview = library.existing_preview(voice)
        reviews = library.registry.reviews(voice)
        # Blank inputs deliberately require Owner to enter a new review explicitly.
        return (
            details,
            preview["audio"] if preview else None,
            reviews,
            details["voice"]["favorite"],
            *([None] * 5),
            "",
            "",
        )

    def preview(voice):
        try:
            result = library.preview(voice)
            return result["audio"], {
                "reused": result["preview_reused"],
                "job": result["job_id"],
                "metrics": result["metrics"],
                "applied_parameters": result["applied_parameters"],
                "voice_quality_approval": "PENDING_OWNER_APPROVAL",
            }
        except Exception as exc:
            raise gr.Error(str(exc)) from exc

    def favorite(voice, value):
        library.registry.set_favorite(voice, value)
        return "Đã lưu yêu thích. Nhấn Làm mới để cập nhật bộ lọc."

    def review(voice, *values):
        try:
            scores = dict(zip(RATING_FIELDS, values[:5]))
            comment, tags = values[5:7]
            library.save_review(
                voice,
                scores,
                comment,
                [s.strip() for s in tags.split(",") if s.strip()],
            )
            return library.registry.reviews(
                voice
            ), "Đã lưu đánh giá của Owner; không tự phê duyệt quyền thương mại."
        except Exception as exc:
            raise gr.Error(str(exc)) from exc

    def generate(text, voice, provider, speed):
        try:
            model = service.registry.model(service.registry.voice(voice).model_id)
            parameters = default_parameters(model)
            if model.capabilities.speed_control:
                parameters["speed"] = speed
            elif speed != 1:
                raise ValueError("Engine này không hỗ trợ điều khiển tốc độ")
            result = service.generate(SynthesisRequest(text, voice, provider=provider, parameters=parameters))
            return result["audio"], json.dumps(
                {
                    "job": result["job_id"],
                    "metrics": result["metrics"],
                    "applied_parameters": parameters,
                    "review": "Cần Owner nghe duyệt",
                    "manifest": result["manifest"],
                },
                ensure_ascii=False,
                indent=2,
            )
        except Exception as exc:
            raise gr.Error(str(exc)) from exc

    def speed_control(voice):
        supported = service.registry.model(service.registry.voice(voice).model_id).capabilities.speed_control
        return gr.Slider(
            value=1,
            interactive=supported,
            label="Tốc độ đọc" if supported else "Engine không hỗ trợ tốc độ",
        )

    corpus = json.loads(
        (Path(__file__).parents[2] / "config/comparison-corpus.json").read_text(encoding="utf-8")
    )
    cases = {item["id"]: item for item in corpus["cases"]}

    def compare_options(engine, favorites, minimum, sort, current):
        rows = library.rows(engine=engine, favorites=favorites, sort=sort)
        if minimum:
            rows = [r for r in rows if r["owner_rating"] is not None and r["owner_rating"] >= minimum]
        ids = {r["id"] for r in rows}
        return gr.Dropdown(
            choices=[(f"{r['name']} · {r['engine']}", r["id"]) for r in rows],
            value=[v for v in (current or []) if v in ids],
        )

    def compare(selected_ids, text):
        try:
            output = compare_voices(service, selected_ids or [], text)
            rows = [
                [
                    r["name"],
                    r["engine"],
                    r["status"],
                    r.get("audio_seconds"),
                    r.get("inference_seconds"),
                    r.get("load_seconds"),
                    r.get("rtf"),
                    r.get("owner_rating"),
                    r.get("error", ""),
                ]
                for r in output["results"]
            ]
            players = [
                gr.Audio(
                    value=r.get("audio"),
                    label=f"{r['name']} · {r['engine']} · {r['status']}",
                    visible=True,
                )
                for r in output["results"]
            ]
            players.extend(gr.Audio(value=None, visible=False) for _ in range(5 - len(players)))
            return rows, output, output["csv"], output["json"], *players
        except Exception as exc:
            raise gr.Error(str(exc)) from exc

    with gr.Blocks(title="AI Voice Studio") as app:
        gr.Markdown("# AI Voice Studio\nThư viện giọng cá nhân • local CPU")
        gr.Markdown(
            "Metadata upstream, điểm Owner và quyền sử dụng được hiển thị riêng. Audio cần nghe duyệt."
        )
        mount_studio(service, choices, initial)
        with gr.Tab("Thư viện giọng"):
            with gr.Row():
                query = gr.Textbox(label="Tìm tên giọng hoặc tag Owner")
                engine = gr.Dropdown(
                    [("Tất cả", "")] + [(s, s) for s in sorted({r["engine"] for r in all_rows})],
                    value="",
                    label="Engine",
                )
                language = gr.Dropdown(
                    [("Tất cả", ""), ("Tiếng Việt", "vi"), ("English", "en")],
                    value="",
                    label="Ngôn ngữ",
                )
            with gr.Row():
                gender = gr.Dropdown(
                    [
                        ("Tất cả", ""),
                        ("Nữ (metadata)", "female"),
                        ("Nam (metadata)", "male"),
                        ("Chưa rõ", "unknown"),
                    ],
                    value="",
                    label="Giới tính upstream",
                )
                status = gr.Dropdown(
                    [("Tất cả", "")]
                    + [
                        (s, s)
                        for s in [
                            "READY",
                            "NOT_INSTALLED",
                            "CORRUPTED",
                            "DOWNLOADING",
                            "FAILED",
                        ]
                    ],
                    value="",
                    label="Trạng thái model files",
                )
                favorites = gr.Checkbox(label="Chỉ yêu thích")
                sort = gr.Dropdown(
                    [("Tên", "name"), ("Điểm Owner mới nhất", "rating")],
                    value="name",
                    label="Sắp xếp",
                )
            refresh_button = gr.Button("Làm mới / Áp dụng bộ lọc")
            listing = gr.Dataframe(
                headers=[
                    "Giọng",
                    "Engine",
                    "Ngôn ngữ",
                    "Giới tính upstream",
                    "Model files",
                    "Engine smoke",
                    "Yêu thích",
                    "Điểm Owner",
                    "Tag Owner",
                    "Voice ID",
                ],
                value=table(all_rows),
                interactive=False,
            )
            voice = gr.Dropdown(choices, value=initial, label="Giọng đang chọn")
            with gr.Row():
                preview_button = gr.Button("Nghe preview / tạo nếu chưa có", variant="primary")
                is_favorite = gr.Checkbox(label="Yêu thích", value=False)
                favorite_button = gr.Button("Lưu yêu thích")
            preview_audio = gr.Audio(label="Preview cùng văn bản chuẩn", type="filepath", interactive=False)
            gr.Textbox(
                value=PREVIEW_TEXT,
                label="Văn bản preview chuẩn",
                interactive=False,
                lines=3,
            )
            preview_metrics = gr.JSON(label="Preview và tham số thực sự áp dụng")
            with gr.Accordion("Nguồn gốc, revision, capabilities và quyền sử dụng", open=False):
                details = gr.JSON(value=library.details(initial), label="Metadata và quyền sử dụng")
            gr.Markdown(
                "### Đánh giá cá nhân của Owner\nNhập đủ 5 điểm 1–5. Ô trống nghĩa là chưa đánh giá; không có điểm tự tạo."
            )
            with gr.Row():
                scores = [
                    gr.Number(value=None, minimum=1, maximum=5, precision=0, label=label)
                    for label in [
                        "Naturalness",
                        "Voice pleasantness",
                        "Expressiveness",
                        "Prosody",
                        "Pronunciation accuracy",
                    ]
                ]
            comment = gr.Textbox(label="Nhận xét", lines=2)
            tags = gr.Textbox(label="Tag thể loại do Owner nhập (phân cách bằng dấu phẩy)")
            review_button = gr.Button("Lưu đánh giá của Owner")
            history = gr.JSON(
                value=library.registry.reviews(initial),
                label="Lịch sử đánh giá (không ghi đè)",
            )
            message = gr.Textbox(label="Trạng thái", interactive=False)
            voice.change(
                selected,
                [voice],
                [details, preview_audio, history, is_favorite, *scores, comment, tags],
                api_name="voice_details",
            )
            preview_button.click(
                preview,
                [voice],
                [preview_audio, preview_metrics],
                concurrency_limit=1,
                api_name="preview",
            )
            favorite_button.click(favorite, [voice, is_favorite], [message], api_name="favorite")
            review_button.click(
                review,
                [voice, *scores, comment, tags],
                [history, message],
                api_name="review",
            )
            refresh_button.click(
                refresh,
                [query, engine, language, gender, status, favorites, sort, voice],
                [listing, voice],
                api_name="library",
            )
        with gr.Tab("Sản xuất"):
            with gr.Row():
                production_voice = gr.Dropdown(
                    choices, value=initial, label="Giọng đọc (engine cố định theo ID)"
                )
                provider = gr.Dropdown([("Máy này · CPU", "local")], value="local", label="Nơi xử lý")
            text = gr.Textbox(label="Văn bản", lines=5, max_length=600)
            speed = gr.Slider(0.75, 1.25, value=1, step=0.05, label="Tốc độ đọc")
            production_voice.change(speed_control, [production_voice], [speed], api_name=False)
            button = gr.Button("Tạo audio", variant="primary")
            audio = gr.Audio(label="Nghe và tải WAV", type="filepath", interactive=False)
            result = gr.Textbox(label="Kết quả / tham số đã áp dụng", lines=10)
            button.click(
                generate,
                [text, production_voice, provider, speed],
                [audio, result],
                concurrency_limit=1,
                api_name="generate",
            )
            voice.change(
                lambda selected_id: selected_id if selected_id else gr.skip(),
                [voice],
                [production_voice],
                api_name=False,
            )
        with gr.Tab("So sánh giọng"):
            gr.Markdown(
                "Chọn tối đa 5 giọng, dùng cùng văn bản. Audio hợp lệ được tái sử dụng. "
                "RTF và thời gian bên dưới thuộc lần sinh gốc; xem cờ preview_reused trong JSON. "
                "Điểm trống nghĩa là Owner chưa đánh giá."
            )
            with gr.Row():
                comparison_engine = gr.Dropdown(
                    [("Tất cả", "")] + [(s, s) for s in sorted({r["engine"] for r in all_rows})],
                    value="",
                    label="Lọc engine",
                )
                comparison_favorites = gr.Checkbox(label="Chỉ yêu thích")
                minimum_rating = gr.Slider(0, 5, value=0, step=1, label="Điểm Owner tối thiểu (0: tất cả)")
                comparison_sort = gr.Dropdown(
                    [("Tên", "name"), ("Điểm Owner mới nhất", "rating")],
                    value="name",
                    label="Sắp xếp",
                )
            filter_comparison = gr.Button("Áp dụng bộ lọc so sánh")
            comparison_voices = gr.Dropdown(
                choices,
                multiselect=True,
                max_choices=5,
                value=[],
                label="Giọng so sánh (tối đa 5)",
            )
            filter_comparison.click(
                compare_options,
                [
                    comparison_engine,
                    comparison_favorites,
                    minimum_rating,
                    comparison_sort,
                    comparison_voices,
                ],
                [comparison_voices],
                api_name="comparison_filter",
            )
            corpus_choice = gr.Dropdown(
                [(item["category"], key) for key, item in cases.items()],
                value=None,
                label="Văn bản thử nghiệm (8 nhóm)",
            )
            comparison_text = gr.Textbox(
                value=PREVIEW_TEXT, lines=5, max_length=600, label="Văn bản dùng chung"
            )
            corpus_choice.change(
                lambda key: cases[key]["text"] if key else PREVIEW_TEXT,
                [corpus_choice],
                [comparison_text],
                api_name="corpus_text",
            )
            compare_button = gr.Button("Tạo / nghe so sánh", variant="primary")
            comparison_table = gr.Dataframe(
                headers=[
                    "Giọng",
                    "Engine",
                    "Trạng thái",
                    "Audio (s)",
                    "Inference (s)",
                    "Load (s)",
                    "RTF",
                    "Điểm Owner",
                    "Lỗi",
                ],
                interactive=False,
            )
            players = [
                gr.Audio(
                    label=f"Giọng {i + 1}",
                    type="filepath",
                    interactive=False,
                    visible=False,
                )
                for i in range(5)
            ]
            with gr.Row():
                csv_export = gr.File(label="Benchmark CSV", interactive=False)
                json_export = gr.File(label="Benchmark JSON", interactive=False)
            comparison_details = gr.JSON(label="Kết quả, revision, lỗi và tham số thực sự áp dụng")
            compare_button.click(
                compare,
                [comparison_voices, comparison_text],
                [
                    comparison_table,
                    comparison_details,
                    csv_export,
                    json_export,
                    *players,
                ],
                concurrency_limit=1,
                api_name="compare",
            )
            gr.Markdown(
                "### Ghi nhận sau khi nghe\nChọn đúng Voice ID đã nghe; điểm do Owner nhập, lịch sử được giữ lại."
            )
            comparison_review_voice = gr.Dropdown(choices, value=initial, label="Giọng đánh giá / yêu thích")
            with gr.Row():
                comparison_favorite = gr.Checkbox(label="Yêu thích")
                comparison_favorite_button = gr.Button("Lưu yêu thích giọng so sánh")
            comparison_scores = [
                gr.Number(value=None, minimum=1, maximum=5, precision=0, label=label)
                for label in [
                    "Naturalness",
                    "Voice pleasantness",
                    "Expressiveness",
                    "Prosody",
                    "Pronunciation accuracy",
                ]
            ]
            comparison_comment = gr.Textbox(label="Nhận xét sau khi nghe")
            comparison_tags = gr.Textbox(label="Tag thể loại (phân cách bằng dấu phẩy)")
            comparison_save = gr.Button("Lưu đánh giá Owner cho giọng so sánh")
            comparison_history = gr.JSON(value=library.registry.reviews(initial), label="Lịch sử đánh giá")
            comparison_message = gr.Textbox(label="Trạng thái lưu", interactive=False)
            comparison_review_voice.change(
                lambda key: (
                    library.registry.reviews(key),
                    library.registry.voice(key).favorite,
                    *([None] * 5),
                    "",
                    "",
                ),
                [comparison_review_voice],
                [
                    comparison_history,
                    comparison_favorite,
                    *comparison_scores,
                    comparison_comment,
                    comparison_tags,
                ],
                api_name=False,
            )
            comparison_favorite_button.click(
                favorite,
                [comparison_review_voice, comparison_favorite],
                [comparison_message],
                api_name=False,
            )
            comparison_save.click(
                review,
                [
                    comparison_review_voice,
                    *comparison_scores,
                    comparison_comment,
                    comparison_tags,
                ],
                [comparison_history, comparison_message],
                api_name=False,
            )
    return app


def launch():
    settings = Settings.from_env()
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["GRADIO_TEMP_DIR"] = str(settings.assets / "cache/gradio")
    build_app(ProductionService(settings)).queue(max_size=8).launch(
        server_name="127.0.0.1",
        server_port=int(os.getenv("AVS_PORT", "7860")),
        share=False,
        show_error=True,
        inbrowser=False,
        allowed_paths=[
            str(settings.assets / "outputs"),
            str(settings.assets / "evidence"),
            str(settings.assets / "productions"),
        ],
    )
