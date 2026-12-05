"""GTK4 control window for Gõ Việt."""

from __future__ import annotations

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vietkey import __version__
from vietkey.learning import LearnedWords
from vietkey.settings import load_settings, save_settings


class GoVietWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Gõ Việt")
        self.set_default_size(520, 640)
        self.set_resizable(False)
        self.settings = load_settings()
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

        learning_row = self._row(
            panel,
            "Dữ liệu đã học",
            "Lưu cục bộ trong tài khoản người dùng",
        )
        self.clear_learning_button = Gtk.Button(label="Xóa dữ liệu học")
        self.clear_learning_button.set_valign(Gtk.Align.CENTER)
        self.clear_learning_button.set_tooltip_text(
            "Xóa các cặp từ đã học trên máy này."
        )
        self.clear_learning_button.connect(
            "clicked", self._on_clear_learning_clicked
        )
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

    def _on_clear_learning_clicked(self, _button: Gtk.Button) -> None:
        LearnedWords().clear()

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
