"""GTK4 control window for Gõ Việt."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vietkey import __version__
from vietkey.ai import USD_TO_VND_RATE, USD_TO_VND_RATE_DATE, format_vnd, load_api_key
from vietkey.learning import LearnedWords
from vietkey.settings import load_settings, save_settings


class GoVietWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Gõ Việt")
        self.set_default_size(520, 720)
        self.set_resizable(False)
        self.settings = load_settings()
        self._pairs_window: LearnedPairsWindow | None = None
        self._build()

    def _build(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.add_css_class("window-content")
        self.set_child(outer)

        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.set_margin_top(28)
        hero.set_margin_bottom(22)
        hero.set_margin_start(28)
        hero.set_margin_end(28)
        hero.add_css_class("hero")
        outer.append(hero)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hero.append(title_row)
        mark = Gtk.Label(label="V")
        mark.add_css_class("brand-mark")
        title_row.append(mark)
        title_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_row.append(title_group)
        title = Gtk.Label(label="Gõ Việt")
        title.set_xalign(0)
        title.add_css_class("title-1")
        title_group.append(title)
        subtitle = Gtk.Label(label="Bộ gõ tiếng Việt cho Ubuntu")
        subtitle.set_xalign(0)
        subtitle.add_css_class("dim-label")
        title_group.append(subtitle)

        status_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        status_box.set_margin_start(28)
        status_box.set_margin_end(28)
        status_box.set_margin_bottom(18)
        status_box.add_css_class("status-card")
        outer.append(status_box)
        indicator = Gtk.Label(label="●")
        indicator.add_css_class("status-dot")
        status_box.append(indicator)
        status_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        status_box.append(status_text)
        status_label = Gtk.Label(label="Bộ gõ tiếng Việt Telex")
        status_label.set_xalign(0)
        status_label.add_css_class("heading")
        status_text.append(status_label)
        status_detail = Gtk.Label(label="Cần chọn Gõ Việt trong nguồn nhập GNOME và dùng IBus để gõ toàn hệ thống.")
        status_detail.set_xalign(0)
        status_detail.set_wrap(True)
        status_detail.add_css_class("dim-label")
        status_text.append(status_detail)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        panel.set_margin_start(28)
        panel.set_margin_end(28)
        panel.add_css_class("settings-card")
        outer.append(panel)

        method_row = self._row(panel, "Kiểu gõ", "Telex đang được hỗ trợ")
        method_badge = Gtk.Label(label="Telex")
        method_badge.add_css_class("method-pill")
        method_badge.set_valign(Gtk.Align.CENTER)
        method_row.append(method_badge)

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_start(16)
        separator.set_margin_end(16)
        panel.append(separator)

        enabled_row = self._row(panel, "Gõ tiếng Việt", "Ctrl + Alt + V để chuyển Anh / Việt")
        self.enabled_switch = Gtk.Switch()
        self.enabled_switch.set_valign(Gtk.Align.CENTER)
        self.enabled_switch.set_active(self.settings.get("enabled", True))
        self.enabled_switch.connect("notify::active", self._on_enabled_changed)
        enabled_row.append(self.enabled_switch)

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_start(16)
        separator.set_margin_end(16)
        panel.append(separator)

        suggestions_row = self._row(
            panel,
            "Gợi ý từ tiếp theo",
            "Tự học trên máy; nhấn Tab để nhận gợi ý",
        )
        self.suggestions_switch = Gtk.Switch()
        self.suggestions_switch.set_valign(Gtk.Align.CENTER)
        self.suggestions_switch.set_active(
            self.settings.get("suggestions_enabled", True)
        )
        self.suggestions_switch.connect(
            "notify::active", self._on_suggestions_changed
        )
        suggestions_row.append(self.suggestions_switch)

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_start(16)
        separator.set_margin_end(16)
        panel.append(separator)

        ai_row = self._row(
            panel,
            "Học gợi ý bằng AI",
            "Gửi nền khi đủ 20 lượt cặp lặp lại/đã nhận; có phí API",
        )
        self.ai_learning_switch = Gtk.Switch()
        self.ai_learning_switch.set_valign(Gtk.Align.CENTER)
        self.ai_learning_switch.set_active(
            self.settings.get("ai_learning_enabled", False)
        )
        self.ai_learning_switch.set_sensitive(bool(load_api_key()))
        self.ai_learning_switch.set_tooltip_text(
            "Cần cấu hình khóa bằng lệnh goviet-ai configure. Nội dung được gửi lên OpenAI API."
        )
        self.ai_learning_switch.connect(
            "notify::active", self._on_ai_learning_changed
        )
        ai_row.append(self.ai_learning_switch)

        if not load_api_key():
            ai_help = Gtk.Label(label="Tạo kho 1.000 cặp và nhập khóa: goviet-ai configure")
            ai_help.set_xalign(0)
            ai_help.set_margin_start(16)
            ai_help.set_margin_end(16)
            ai_help.set_margin_bottom(10)
            ai_help.add_css_class("dim-label")
            panel.append(ai_help)

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_start(16)
        separator.set_margin_end(16)
        panel.append(separator)

        learning_row = self._row(
            panel,
            "Dữ liệu đã học",
            "Lưu cục bộ trong tài khoản người dùng",
        )
        self.clear_learning_button = Gtk.Button(label="Xóa dữ liệu học")
        self.clear_learning_button.add_css_class("danger-button")
        self.clear_learning_button.set_valign(Gtk.Align.CENTER)
        self.clear_learning_button.set_tooltip_text(
            "Xóa dữ liệu cá nhân đã học; giữ lại kho gợi ý chung."
        )
        self.clear_learning_button.connect(
            "clicked", self._on_clear_learning_clicked
        )
        self.view_pairs_button = Gtk.Button(label="Xem cặp từ")
        self.view_pairs_button.add_css_class("action-button")
        self.view_pairs_button.set_valign(Gtk.Align.CENTER)
        self.view_pairs_button.connect("clicked", self._on_view_pairs_clicked)
        learning_row.append(self.view_pairs_button)
        learning_row.append(self.clear_learning_button)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.set_margin_top(18)
        footer.set_margin_start(28)
        footer.set_margin_end(28)
        footer.append(Gtk.Label(label=f"Phiên bản {__version__}"))
        footer.get_first_child().add_css_class("dim-label")
        outer.append(footer)

        css = Gtk.CssProvider()
        css.load_from_data(b"""
            .window-content { background: #f4f6fb; color: #172033; }
            .window-content label { color: #172033; }
            .window-content label.dim-label { color: #64748b; }
            .hero { background: linear-gradient(135deg, #172554, #1d4ed8); border-radius: 18px; padding: 22px; }
            .hero label { color: white; }
            .hero label.dim-label { color: #cbd5e1; }
            .hero label.brand-mark { color: #1d4ed8; }
            .brand-mark { background: #ffffff; color: #1d4ed8; border-radius: 14px; min-width: 52px; min-height: 52px; font-size: 25px; font-weight: 800; }
            .title-1 { font-size: 25px; font-weight: 750; }
            .status-card, .settings-card { background: white; border: 1px solid #e2e8f0; border-radius: 14px; padding: 16px; }
            .status-card label.status-dot { color: #16a34a; font-size: 16px; }
            .heading { font-weight: 700; }
            .settings-card { padding: 0; }
            .setting-row { padding: 14px 16px; }
            .setting-title { font-weight: 650; }
            .dim-label { font-size: 12px; }
            .method-pill { color: #1e293b; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 9px; padding: 8px 14px; font-weight: 650; }
            .settings-card button { border-radius: 9px; padding: 8px 12px; font-weight: 650; }
            .settings-card button label { color: #ffffff; }
            .settings-card button.action-button { color: #ffffff; background-color: #1d4ed8; border: 1px solid #1e40af; }
            .settings-card button.action-button:hover { background-color: #1e40af; }
            .settings-card button.danger-button { color: #ffffff; background-color: #b42318; border: 1px solid #912018; }
            .settings-card button.danger-button:hover { background-color: #912018; }
            .pair-window { background-color: #f4f6fb; color: #172033; }
            .pair-window label { color: #172033; }
            .pair-window label.pair-title { color: #172033; font-size: 22px; font-weight: 750; }
            .pair-window label.pair-main { color: #172033; font-weight: 650; }
            .pair-window label.pair-meta { color: #64748b; font-size: 12px; }
            .pair-window label.pair-summary { color: #334155; font-weight: 600; }
            .pair-window notebook, .pair-window scrolledwindow, .pair-window list { background-color: #ffffff; }
            .pair-window notebook > header { background-color: #e9eef8; border-bottom: 1px solid #cbd5e1; }
            .pair-window notebook > header > tabs > tab { background-color: #e9eef8; padding: 7px 12px; }
            .pair-window notebook > header > tabs > tab label { color: #334155; }
            .pair-window notebook > header > tabs > tab:checked { background-color: #ffffff; border-bottom: 2px solid #1d4ed8; }
            .pair-window notebook > header > tabs > tab:checked label { color: #1d4ed8; }
            .pair-window list row { background-color: #ffffff; color: #172033; }
            .pair-row { background-color: #ffffff; border-bottom: 1px solid #e2e8f0; padding: 10px 12px; }
            .pair-window button.action-button { color: #ffffff; background-color: #1d4ed8; border: 1px solid #1e40af; border-radius: 9px; padding: 8px 12px; font-weight: 650; }
            .pair-window button.action-button label { color: #ffffff; }
            .pair-window button.action-button:hover { background-color: #1e40af; }
        """)
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    @staticmethod
    def _row(parent: Gtk.Box, title: str, description: str) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        row.add_css_class("setting-row")
        parent.append(row)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        labels.set_hexpand(True)
        row.append(labels)
        title_label = Gtk.Label(label=title)
        title_label.set_xalign(0)
        title_label.add_css_class("setting-title")
        labels.append(title_label)
        detail = Gtk.Label(label=description)
        detail.set_xalign(0)
        detail.add_css_class("dim-label")
        labels.append(detail)
        return row

    def _on_enabled_changed(self, switch: Gtk.Switch, _param: object) -> None:
        self.settings["enabled"] = switch.get_active()
        save_settings(self.settings)

    def _on_suggestions_changed(self, switch: Gtk.Switch, _param: object) -> None:
        self.settings["suggestions_enabled"] = switch.get_active()
        save_settings(self.settings)

    def _on_ai_learning_changed(self, switch: Gtk.Switch, _param: object) -> None:
        self.settings["ai_learning_enabled"] = switch.get_active()
        save_settings(self.settings)

    def _on_clear_learning_clicked(self, _button: Gtk.Button) -> None:
        LearnedWords().clear()
        if self._pairs_window is not None:
            self._pairs_window.refresh()

    def _on_view_pairs_clicked(self, _button: Gtk.Button) -> None:
        if self._pairs_window is None:
            self._pairs_window = LearnedPairsWindow(self)
        self._pairs_window.refresh()
        self._pairs_window.present()


class LearnedPairsWindow(Gtk.Window):
    def __init__(self, parent: GoVietWindow) -> None:
        super().__init__(application=parent.get_application(), title="Cặp từ Gõ Việt")
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_default_size(560, 560)
        self.add_css_class("pair-window")
        self.store = LearnedWords()
        self.list_boxes: dict[str, Gtk.ListBox] = {}

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_top(18)
        outer.set_margin_bottom(18)
        outer.set_margin_start(18)
        outer.set_margin_end(18)
        self.set_child(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        outer.append(header)
        title = Gtk.Label(label="Các cặp từ Gõ Việt")
        title.set_xalign(0)
        title.set_hexpand(True)
        title.add_css_class("pair-title")
        header.append(title)
        refresh_button = Gtk.Button(label="Làm mới")
        refresh_button.add_css_class("action-button")
        refresh_button.connect("clicked", lambda _button: self.refresh())
        header.append(refresh_button)

        self.summary = Gtk.Label()
        self.summary.set_xalign(0)
        self.summary.add_css_class("pair-summary")
        outer.append(self.summary)

        notebook = Gtk.Notebook()
        notebook.set_vexpand(True)
        outer.append(notebook)
        for key, tab_name in (
            ("pending", "Chờ gửi"),
            ("profile", "AI cá nhân"),
            ("seed", "Kho chung"),
            ("cost", "Chi phí"),
        ):
            list_box = Gtk.ListBox()
            list_box.set_selection_mode(Gtk.SelectionMode.NONE)
            self.list_boxes[key] = list_box
            scrolled = Gtk.ScrolledWindow()
            scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scrolled.set_child(list_box)
            notebook.append_page(scrolled, Gtk.Label(label=tab_name))
        self.refresh()

    def _clear_list(self, key: str) -> None:
        list_box = self.list_boxes[key]
        child = list_box.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            list_box.remove(child)
            child = next_child

    def _append_pair(self, key: str, pair: str, details: str) -> None:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("pair-row")
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        labels.set_hexpand(True)
        row.append(labels)
        main = Gtk.Label(label=pair)
        main.set_xalign(0)
        main.set_wrap(True)
        main.add_css_class("pair-main")
        labels.append(main)
        meta = Gtk.Label(label=details)
        meta.set_xalign(0)
        meta.add_css_class("pair-meta")
        labels.append(meta)
        self.list_boxes[key].append(row)

    def _append_empty(self, key: str, message: str) -> None:
        row = Gtk.Label(label=message)
        row.set_xalign(0)
        row.set_margin_top(18)
        row.set_margin_start(12)
        row.add_css_class("pair-meta")
        self.list_boxes[key].append(row)

    def refresh(self) -> None:
        pending = self.store.pending_pairs()
        profile = self.store.suggestion_rows("profile")
        seed = self.store.suggestion_rows("seed")
        eligible = self.store.eligible_pending_count()
        totals = self.store.api_usage_totals()
        calls = sum(row[0] for row in totals.values())
        estimated_cost = sum(row[4] for row in totals.values())
        self.summary.set_text(
            f"Đủ ngưỡng chờ gửi: {eligible}/20 lượt · "
            f"AI cá nhân: {len(profile)} cặp · Kho chung: {len(seed)} cặp\n"
            f"Chi phí API ước tính đã ghi nhận: {format_vnd(estimated_cost)} ({calls} lượt)"
        )

        for key in self.list_boxes:
            self._clear_list(key)
        for previous, following, count, accepted, is_eligible in pending:
            status = "Đủ điều kiện gửi" if is_eligible else "Chờ lặp lại hoặc nhận bằng Tab"
            self._append_pair(
                "pending",
                f"{previous} → {following}",
                f"{count} lượt · nhận bằng Tab: {accepted} · {status}",
            )
        for previous, following, score in profile:
            self._append_pair(
                "profile", f"{previous} → {following}", f"Điểm cá nhân: {score:.0%}"
            )
        for previous, following, score in seed:
            self._append_pair(
                "seed", f"{previous} → {following}", f"Điểm kho chung: {score:.0%}"
            )
        self._refresh_costs(totals)
        if not pending:
            self._append_empty("pending", "Chưa có cặp từ nào đang chờ gửi.")
        if not profile:
            self._append_empty("profile", "AI chưa tạo hồ sơ gợi ý cá nhân nào.")
        if not seed:
            self._append_empty("seed", "Chưa tạo kho gợi ý chung.")

    def _refresh_costs(self, totals: dict[str, tuple[int, int, int, int, float]]) -> None:
        rows = self.store.api_usage_rows(limit=50)
        self._clear_list("cost")
        if self.store.seed_count() and "seed" not in totals:
            self._append_pair(
                "cost",
                "Lần tạo kho ban đầu chưa có usage",
                "Bản trước chưa lưu token nên Gõ Việt không thể tính lại riêng lần đó.",
            )
            self.list_boxes["cost"].append(
                Gtk.LinkButton(
                    uri="https://platform.openai.com/usage",
                    label="Xem chi phí tài khoản trên OpenAI Usage",
                )
            )

        names = {"seed": "Tạo kho chung", "profile": "Hồ sơ cá nhân"}
        for purpose, (calls, input_tokens, cached_tokens, output_tokens, amount) in totals.items():
            self._append_pair(
                "cost",
                f"{names.get(purpose, purpose)} · {calls} lượt",
                f"Input {input_tokens:,} token (cache {cached_tokens:,}) · "
                f"output {output_tokens:,} token · ước tính {format_vnd(amount)}",
            )

        for purpose, model, input_tokens, cached_tokens, output_tokens, amount, created in rows:
            timestamp = datetime.fromtimestamp(int(created)).strftime("%d/%m %H:%M")
            self._append_pair(
                "cost",
                f"{names.get(str(purpose), str(purpose))} · {model}",
                f"{timestamp} · in {int(input_tokens):,} / out {int(output_tokens):,} token · "
                f"{format_vnd(float(amount))}",
            )

        if not totals and not self.store.seed_count():
            self._append_empty("cost", "Chưa có lượt gọi API nào được ghi nhận.")
        rate_display = f"{USD_TO_VND_RATE:,}".replace(",", ".")
        note = Gtk.Label(
            label=(
                f"GPT-6 Luna: input $0.10/1M, cache $0.01/1M, output $0.50/1M token. "
                f"Quy đổi tham khảo {rate_display} ₫/USD ({USD_TO_VND_RATE_DATE})."
            )
        )
        note.set_xalign(0)
        note.set_wrap(True)
        note.add_css_class("pair-meta")
        self.list_boxes["cost"].append(note)
        self.list_boxes["cost"].append(
            Gtk.LinkButton(
                uri="https://platform.openai.com/usage",
                label="OpenAI Usage: số tiền tài khoản đã tính (USD)",
            )
        )
        self.list_boxes["cost"].append(
            Gtk.LinkButton(
                uri="https://www.vietcombank.com.vn/KHCN/Cong-cu-tien-ich/Ty-gia",
                label="Nguồn tỷ giá Vietcombank",
            )
        )

class GoVietApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="vn.goviet.InputMethod")

    def do_activate(self) -> None:
        window = self.props.active_window
        if window is None:
            window = GoVietWindow(self)
        window.present()


def main() -> None:
    app = GoVietApplication()
    raise SystemExit(app.run(sys.argv))


if __name__ == "__main__":
    main()
