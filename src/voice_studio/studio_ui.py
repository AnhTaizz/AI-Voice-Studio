"""Gradio adapter for the production workspace; callbacks use the public domain service."""

import json
from pathlib import Path

import psutil

from .engine_catalog import EngineCatalog
from .library import VoiceLibrary
from .resources import preflight
from .ui_inputs import prepare_creation
from .workspace import Workspace


def mount_studio(service, choices, initial):
    import gradio as gr

    workspace = Workspace(service)

    def project_choices():
        return [(p["name"], p["id"]) for p in workspace.projects() if not p["archived"]]

    def view(key):
        p = workspace.get(key)
        rows = [
            [
                s["position"] + 1,
                s["original"],
                s["spoken"],
                {
                    "pending": "Chưa tạo",
                    "running": "Đang tạo",
                    "succeeded": "Đã tạo",
                    "failed": "Lỗi",
                    "interrupted": "Cần tiếp tục",
                }.get(s["status"], s["status"]),
                {
                    "UNREVIEWED": "Chưa nghe duyệt",
                    "APPROVED": "Đã duyệt",
                    "REJECTED": "Cần tạo lại",
                    "NEEDS_REVIEW": "Cần nghe lại",
                }.get(s["review"], s["review"]),
                s["current"]["duration"] if s["current"] else None,
                s["error"],
            ]
            for s in p["segments"]
        ]
        return (
            rows,
            p,
            gr.Dropdown(
                choices=[(f"{s['position'] + 1}: {s['original'][:45]}", s["id"]) for s in p["segments"]],
                value=p["segments"][0]["id"],
            ),
        )

    def create(name, channel, text, file, voice, limit, params, profile):
        name, text, parsed = prepare_creation(name, text, params, file)
        p = workspace.create(
            name,
            text,
            voice,
            channel,
            int(limit),
            parsed,
            profile or None,
        )
        return gr.Dropdown(choices=project_choices(), value=p["id"]), *view(p["id"])

    def create_form(*inputs):
        try:
            result = create(*inputs)
            p = result[2]
            return (
                *result,
                f"Đã lưu **{p['name']}** · {len(p['segments'])} đoạn. Tiếp theo, nhấn **Tạo giọng đọc**.",
                p["name"],
            )
        except (ValueError, OSError, KeyError) as exc:
            message = str(exc)
            if message.startswith("Unsupported parameters"):
                message = "Giọng đã chọn không hỗ trợ tham số này. Hãy để trống phần tham số nâng cao hoặc chọn thiết lập phù hợp."
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), f"⚠️ {message}", gr.skip()

    def run(key, segment, mode):
        selected = None if mode == "all" else [segment]
        for _ in workspace.run(key, selected, regenerate=mode == "regenerate"):
            yield view(key)

    def edit(key, segment, text):
        workspace.edit(key, segment, text)
        return view(key)

    def selected(key, segment):
        s = next(s for s in workspace.get(key)["segments"] if s["id"] == segment)
        return s["original"], str(
            service._output(s["current"]["job_id"]) / "narration.wav"
        ) if workspace.valid(s) else None

    def export(key, pause):
        result = workspace.export(key, pause)
        folder = Path(result["directory"])
        return (
            result["audio"],
            [str(p) for p in folder.iterdir() if p.is_file()],
            result,
        )

    def overview():
        jobs = service.registry.jobs()
        models = {
            m.id: EngineCatalog(service).status(m) for m in service.registry.models() if m.engine != "mock"
        }
        return dict(
            installed_engines=sum(m["status"] == "READY" for m in models.values()),
            available_voices=sum(
                v.model_id in models and models[v.model_id]["engine_status"] == "READY"
                for v in service.registry.voices()
            ),
            productions=len(workspace.projects()),
            generation_jobs=len(jobs),
            audio_seconds=sum(
                (j.get("result") or {}).get("quality", {}).get("duration_seconds", 0)
                for j in jobs
                if j["status"] == "succeeded"
            ),
            models=models,
            available_ram_bytes=psutil.virtual_memory().available,
            storage=preflight(service.settings, 0),
            assets=str(service.settings.assets),
            providers=list(service.providers),
            recent_jobs=jobs[-10:],
        )

    with gr.Tab("Tạo giọng đọc", id="studio"):
        gr.Markdown(
            "## Tạo giọng đọc\n**1. Nhập kịch bản → 2. Chọn giọng → 3. Tạo bản thu.** Bạn có thể nghe và sửa từng đoạn sau đó."
        )
        with gr.Row():
            project = gr.Dropdown(project_choices(), label="Mở bản thu đã lưu")
            reload = gr.Button("Mở bản thu")
        with gr.Row():
            name = gr.Textbox(
                label="Tên bản thu (không bắt buộc)",
                placeholder="Để trống để đặt tên theo nội dung kịch bản",
            )
            voice = gr.Dropdown(choices, value=initial, label="Giọng đọc")
        preview = gr.Audio(label="Preview giọng", type="filepath", interactive=False)
        gr.Button("Nghe preview có sẵn").click(
            lambda v: (VoiceLibrary(service).existing_preview(v) or {}).get("audio"),
            [voice],
            preview,
            api_name="studio_voice_preview",
        )
        text = gr.Textbox(label="Kịch bản", placeholder="Dán nội dung bạn muốn đọc vào đây…", lines=8)
        with gr.Accordion("Hoặc nhập từ tệp TXT / Markdown", open=False):
            file = gr.File(
                label="Chọn tệp UTF-8 (tệp được ưu tiên nếu đã chọn)",
                file_types=[".txt", ".md"],
                type="filepath",
            )
        with gr.Accordion("Thiết lập nâng cao (có thể giữ mặc định)", open=False):
            channel = gr.Textbox(label="Mã kênh (tùy chọn)")
            profile = gr.Dropdown(
                [(p["name"], p["id"]) for p in workspace.entries("profiles")],
                value=None,
                label="Cấu hình kênh đã lưu",
            )
            limit = gr.Slider(40, 600, value=280, step=10, label="Độ dài mỗi đoạn tối đa")
            params = gr.Textbox(value="", label="Tham số JSON riêng của giọng (để trống dùng mặc định)")
        create_button = gr.Button("Chuẩn bị bản thu", variant="primary")
        creation_message = gr.Markdown(
            "Tên bản thu sẽ được đặt tự động nếu bạn bỏ trống. Kịch bản gốc được giữ nguyên."
        )
        listing = gr.Dataframe(
            headers=[
                "Thứ tự",
                "Kịch bản",
                "Nội dung đọc",
                "Trạng thái",
                "Duyệt nghe",
                "Audio (s)",
                "Lỗi",
            ],
            interactive=False,
        )
        with gr.Accordion("Thông tin kỹ thuật và lịch sử phiên bản", open=False):
            state = gr.JSON(label="Chi tiết bản thu")
        segment = gr.Dropdown(label="Segment đang chọn")
        editor = gr.Textbox(label="Sửa riêng đoạn này", lines=4)
        audio = gr.Audio(label="Nghe segment hợp lệ hiện hành", type="filepath", interactive=False)
        outputs = [listing, state, segment]
        gr.Timer(2).tick(
            lambda key: view(key)[:2] if key else (gr.skip(), gr.skip()),
            [project],
            outputs[:2],
            queue=False,
            api_name=False,
        )
        # Retain the existing four-output API for callers; the form adds inline feedback.
        gr.Button(visible=False).click(
            create,
            [name, channel, text, file, voice, limit, params, profile],
            [project, *outputs],
            api_name="production_create",
        )
        create_button.click(
            create_form,
            [name, channel, text, file, voice, limit, params, profile],
            [project, *outputs, creation_message, name],
            api_name="production_create_form",
        )
        reload.click(
            lambda key: (gr.Dropdown(choices=project_choices(), value=key), *view(key)),
            [project],
            [project, *outputs],
            api_name="production_open",
        )
        segment.change(selected, [project, segment], [editor, audio], api_name="production_segment")
        with gr.Row():
            gr.Button("Lưu sửa đoạn").click(
                edit, [project, segment, editor], outputs, api_name="production_edit"
            )

            # Direct generator callbacks preserve progress streaming and do not tie work to browser lifetime.
            def all_segments(key):
                yield from run(key, None, "all")

            def one_segment(key, selected):
                yield from run(key, selected, "one")

            def regenerate(key, selected):
                yield from run(key, selected, "regenerate")

        gr.Button("Tạo giọng đọc / Tiếp tục bản thu", variant="primary").click(
            all_segments,
            [project],
            outputs,
            api_name="production_run",
            concurrency_limit=1,
        )
        with gr.Row():
            gr.Button("Generate segment").click(
                one_segment,
                [project, segment],
                outputs,
                api_name="production_run_segment",
                concurrency_limit=1,
            )
            gr.Button("Regenerate bỏ qua cache").click(
                regenerate,
                [project, segment],
                outputs,
                api_name="production_regenerate",
                concurrency_limit=1,
            )
            stop = gr.Textbox(label="Stop status", interactive=False)
            gr.Button("Stop sau segment hiện tại").click(
                workspace.cancel,
                [project],
                stop,
                queue=False,
                api_name="production_stop",
            )
            gr.Button("Đối soát sau restart").click(
                lambda key: (workspace.recover(key), view(key))[1],
                [project],
                outputs,
                api_name="production_recover",
            )
        with gr.Row():
            split = gr.Number(value=100, precision=0, label="Vị trí ký tự để split")
            gr.Button("Split").click(
                lambda k, s, n: (workspace.reshape(k, s, split_at=n), view(k))[1],
                [project, segment, split],
                outputs,
                api_name="production_split",
            )
            gr.Button("Ghép đoạn kế tiếp").click(
                lambda k, s: (workspace.reshape(k, s, merge=True), view(k))[1],
                [project, segment],
                outputs,
                api_name="production_merge",
            )
            review = gr.Dropdown(
                ["UNREVIEWED", "APPROVED", "NEEDS_REVIEW", "REJECTED"],
                value="UNREVIEWED",
                label="Owner nghe và đánh giá",
            )
            gr.Button("Lưu review Owner").click(
                lambda k, s, r: (workspace.review(k, s, r), view(k))[1],
                [project, segment, review],
                outputs,
                api_name="production_review",
            )
        pause = gr.Slider(0, 5, value=0.2, step=0.05, label="Khoảng nghỉ giữa segment (giây)")
        joined = gr.Audio(label="Audio đã ghép", type="filepath", interactive=False)
        exports = gr.File(
            label="Tải các file export (thư mục bundle đầy đủ ở manifest)",
            file_count="multiple",
            interactive=False,
        )
        export_state = gr.JSON(label="Export manifest / rights / quality")
        gr.Button("Ghép và export WAV + SRT").click(
            export,
            [project, pause],
            [joined, exports, export_state],
            api_name="production_export",
        )
        gr.Button("Archive project (giữ artifacts)").click(
            lambda key: (
                workspace.archive(key),
                gr.Dropdown(choices=project_choices(), value=None),
            )[1],
            [project],
            project,
            api_name="production_archive",
        )
    with gr.Tab("Overview & Resources"):
        gr.Markdown(
            "Dữ liệu thực tế từ SQLite và local resources. Engine READY yêu cầu WAV thật; chất lượng giọng vẫn chờ Owner."
        )
        refresh = gr.Button("Làm mới tổng quan")
        stats = gr.JSON()
        refresh.click(overview, outputs=stats, api_name="production_overview")
    with gr.Tab("Pronunciation & Channel Profiles"):
        entries = gr.JSON(label="Entries / profiles")
        gr.Button("Làm mới").click(
            lambda: dict(dictionary=workspace.entries(), profiles=workspace.entries("profiles")),
            outputs=entries,
            api_name="dictionary_list",
        )
        with gr.Row():
            entry_id = gr.Textbox(label="Entry ID (trống: thêm)")
            source = gr.Textbox(label="Từ gốc")
            target = gr.Textbox(label="Cách đọc Owner cấu hình")
            scope = gr.Dropdown(["global", "channel", "project"], value="global", label="Scope")
            scope_id = gr.Textbox(label="Scope ID")
            enabled = gr.Checkbox(value=True, label="Enabled")
            delete = gr.Checkbox(label="Delete entry")
        gr.Button("Lưu entry").click(
            workspace.dictionary,
            [source, target, scope, scope_id, enabled, entry_id, delete],
            entries,
            api_name="dictionary_save",
        )
        sample = gr.Textbox(label="Preview nguyên văn")
        spoken = gr.JSON(label="Spoken + dictionary fingerprint")
        gr.Button("Preview phát âm").click(
            workspace.spoken,
            [sample, channel, project],
            spoken,
            api_name="dictionary_preview",
        )
        gr.Markdown(
            "Thay đổi dictionary áp dụng khi tạo project hoặc lưu lại segment; project cũ không tự đổi âm thầm. Dùng Lưu sửa đoạn để áp dụng lại."
        )
        profile_name = gr.Textbox(label="Tên channel profile")
        profile_id = gr.Textbox(label="Profile ID (trống: thêm)")
        gr.Button("Lưu channel profile từ voice/config hiện tại").click(
            lambda n, v, p, g, k: (
                workspace.profile(n, v, json.loads(p) if p.strip() else None, g, k or None),
                gr.Dropdown(
                    choices=[(x["name"], x["id"]) for x in workspace.entries("profiles")],
                    value=None,
                ),
            ),
            [profile_name, voice, params, pause, profile_id],
            [entries, profile],
            api_name="profile_save",
        )
    with gr.Tab("Jobs"):
        jobs = gr.JSON(label="Jobs / attempts / errors / artifacts")
        gr.Button("Làm mới jobs").click(lambda: service.registry.jobs(), outputs=jobs, api_name="studio_jobs")
        job = gr.Textbox(label="Job ID")
        gr.Button("Retry / Resume job (max 3 attempts)").click(
            service.retry, [job], jobs, api_name="studio_job_retry"
        )
