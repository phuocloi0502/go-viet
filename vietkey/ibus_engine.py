"""IBus adapter. The Vietnamese composition rules live in composer.py."""

from __future__ import annotations

import sys
import re
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gi

gi.require_version("IBus", "1.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, IBus

from vietkey.ai import load_api_key, refine_profile
from vietkey.composer import TelexComposer
from vietkey.learning import LearnedWords, match_case, normalize_word
from vietkey.settings import load_settings, save_settings


ENGINE_NAME = "goviet-telex"
COMPONENT_NAME = "vn.goviet.InputMethod"
AI_BATCH_MIN_PAIRS = 20
DEBUG_LOG = Path.home() / ".cache" / "goviet" / "engine-debug.log"
TERMINAL_CLIENTS = {
    "alacritty",
    "foot",
    "gnome-terminal",
    "gnome-terminal-server",
    "ghostty",
    "kgx",
    "kitty",
    "konsole",
    "ptyxis",
    "rxvt",
    "terminator",
    "tilix",
    "urxvt",
    "wezterm",
    "xfce4-terminal",
    "xterm",
}


def _debug(message: str) -> None:
    """Record engine flow without recording typed text or key values."""
    if message.startswith(("key-event-", "keyval-decoded", "key-skipped", "text-event")):
        if os.environ.get("GOVIET_DEBUG_KEYS") != "1":
            return
    DEBUG_LOG.parent.mkdir(parents=True, exist_ok=True)
    with DEBUG_LOG.open("a", encoding="utf-8") as log:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        log.write(f"{stamp} {message}\n")


class GoVietEngine(IBus.Engine):
    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("has_focus_id", True)
        super().__init__(**kwargs)
        self.composer = TelexComposer()
        self.learned_words = LearnedWords()
        self.settings = load_settings()
        self._input_purpose = IBus.InputPurpose.FREE_FORM
        self._client = ""
        self._terminal_input = False
        self._use_live_replacement = False
        self._supports_preedit = True
        self._supports_lookup_table = False
        self._lookup_visible = False
        self._live_preview = ""
        self._last_committed_word: str | None = None
        self._dismissed_suggestion_word: str | None = None
        self._key_event_count = 0
        self._ai_sync_running = False
        _debug("engine-created")

    def _maybe_schedule_ai_sync(self) -> None:
        self.settings = load_settings()
        if (
            self.settings.get("ai_learning_enabled", False)
            and load_api_key()
            and not self._ai_sync_running
            and self.learned_words.eligible_pending_count() >= AI_BATCH_MIN_PAIRS
        ):
            self._ai_sync_running = True
            worker = threading.Thread(
                target=self._sync_ai_profile, name="goviet-ai-learning", daemon=True
            )
            worker.start()

    def _sync_ai_profile(self) -> None:
        try:
            while True:
                batch = self.learned_words.take_pending_batch()
                if not batch:
                    break
                try:
                    added = refine_profile(batch)
                    _debug(f"ai-profile-updated pairs={len(batch)} suggestions={added}")
                except Exception as error:
                    self.learned_words.restore_pending_batch(batch)
                    _debug(f"ai-profile-sync-failed error={type(error).__name__}")
                    break
                if self.learned_words.eligible_pending_count() < AI_BATCH_MIN_PAIRS:
                    break
        finally:
            self._ai_sync_running = False

    def _update_terminal_mode(self) -> None:
        client_parts = self._client.lower().split(":")
        app_name = client_parts[1] if len(client_parts) > 1 else client_parts[0]
        app_name = re.sub(r"\.desktop$", "", app_name.rsplit("/", 1)[-1])
        is_terminal_app = app_name in TERMINAL_CLIENTS
        terminal_input = self._input_purpose == IBus.InputPurpose.TERMINAL or is_terminal_app
        if terminal_input != self._terminal_input:
            self._terminal_input = terminal_input
            if terminal_input:
                self.composer.clear()
                self._live_preview = ""
                self._last_committed_word = None
                self._dismissed_suggestion_word = None
                self._hide_lookup_table()
                self.update_preedit_text(IBus.Text.new_from_string(""), 0, False)
        _debug(f"terminal-detection app={app_name or 'unknown'} terminal={terminal_input}")

    def do_focus_in_id(self, object_path: str, client: str) -> None:
        if client != self._client:
            self._last_committed_word = None
        self._client = client
        self.settings = load_settings()
        self._update_terminal_mode()

    def do_set_content_type(self, purpose: int, hints: int) -> None:
        self._input_purpose = purpose
        self.settings = load_settings()
        if purpose in {
            IBus.InputPurpose.PASSWORD,
            IBus.InputPurpose.PIN,
            IBus.InputPurpose.TERMINAL,
            IBus.InputPurpose.URL,
            IBus.InputPurpose.EMAIL,
            IBus.InputPurpose.PHONE,
            IBus.InputPurpose.DIGITS,
            IBus.InputPurpose.NUMBER,
            IBus.InputPurpose.DATE,
            IBus.InputPurpose.TIME,
            IBus.InputPurpose.DATETIME,
        }:
            self._last_committed_word = None
            self._dismissed_suggestion_word = None
        self._update_terminal_mode()

    def do_set_capabilities(self, capabilities: int) -> None:
        has_surrounding_text = bool(
            capabilities & IBus.Capabilite.SURROUNDING_TEXT
        )
        self._supports_preedit = bool(capabilities & IBus.Capabilite.PREEDIT_TEXT)
        self._supports_lookup_table = bool(capabilities & IBus.Capabilite.LOOKUP_TABLE)
        # Prefer live replacement for clients with surrounding-text support.
        # This keeps committed input free of Wayland's preedit underline.
        use_live_replacement = has_surrounding_text
        if use_live_replacement != self._use_live_replacement:
            # A client changing its capabilities mid-word must not leave a
            # stale composer buffer that gets inserted a second time.
            self._commit_buffer()
            self._use_live_replacement = use_live_replacement
        self._render()
        _debug(f"capabilities={capabilities}")

    def _preview(self) -> str:
        return self.composer.preview if self.settings.get("enabled", True) else self.composer.raw

    def _render(self) -> None:
        preview = self._preview()
        suggestion = self._current_suggestion()
        if self._use_live_replacement:
            preedit = f" {suggestion}" if suggestion and self._supports_preedit else ""
            cursor = 0
        else:
            preedit = preview
            cursor = len(preview)
            if suggestion:
                preedit += f" {suggestion}"

        if preedit and (self._supports_preedit or not self._use_live_replacement):
            text = IBus.Text.new_from_string(preedit)
            if suggestion or (preview and not self._use_live_replacement):
                attrs = IBus.AttrList.new()
                if preview and not self._use_live_replacement:
                    attrs.append(
                        IBus.Attribute.new(
                            IBus.AttrType.UNDERLINE,
                            IBus.AttrUnderline.NONE,
                            0,
                            len(preview),
                        )
                    )
                if suggestion:
                    start = len(preedit) - len(suggestion)
                    attrs.append(
                        IBus.Attribute.new(
                            IBus.AttrType.FOREGROUND,
                            0x888888,
                            start,
                            len(preedit),
                        )
                    )
                    attrs.append(
                        IBus.Attribute.new(
                            IBus.AttrType.UNDERLINE,
                            IBus.AttrUnderline.NONE,
                            start,
                            len(preedit),
                        )
                    )
                text.set_attributes(attrs)
            self.update_preedit_text(text, cursor, True)
        else:
            self.update_preedit_text(IBus.Text.new_from_string(""), 0, False)

        if suggestion and not self._supports_preedit and self._supports_lookup_table:
            table = IBus.LookupTable.new(5, 0, False, False)
            table.append_candidate(IBus.Text.new_from_string(suggestion))
            self.update_lookup_table(table, True)
            self._lookup_visible = True
        else:
            self._hide_lookup_table()

    def _hide_lookup_table(self) -> None:
        if self._lookup_visible:
            self.hide_lookup_table()
            self._lookup_visible = False

    def _learning_allowed(self) -> bool:
        excluded_purposes = {
            IBus.InputPurpose.PASSWORD,
            IBus.InputPurpose.PIN,
            IBus.InputPurpose.TERMINAL,
            IBus.InputPurpose.URL,
            IBus.InputPurpose.EMAIL,
            IBus.InputPurpose.PHONE,
            IBus.InputPurpose.DIGITS,
            IBus.InputPurpose.NUMBER,
            IBus.InputPurpose.DATE,
            IBus.InputPurpose.TIME,
            IBus.InputPurpose.DATETIME,
        }
        return (
            self.settings.get("enabled", True)
            and self.settings.get("suggestions_enabled", True)
            and not self._terminal_input
            and self._input_purpose not in excluded_purposes
        )

    def _current_suggestion(self) -> str | None:
        if not self.composer.raw or not self._learning_allowed():
            return None
        word = self._preview().strip()
        if not word or word == self._dismissed_suggestion_word:
            return None
        suggestion = self.learned_words.suggest(
            word, ai_refined=self.settings.get("ai_learning_enabled", False)
        )
        return match_case(word, suggestion) if suggestion else None

    def _learn_committed_word(self, word: str) -> None:
        if not self._learning_allowed():
            self._last_committed_word = None
            return
        normalized = normalize_word(word)
        if not normalized or not normalized.isalpha():
            return
        if self._last_committed_word:
            self.learned_words.record(self._last_committed_word, normalized)
            self._maybe_schedule_ai_sync()
        self._last_committed_word = normalized

    def _accept_suggestion(self, suggestion: str) -> bool:
        word = self._preview().strip()
        if not word:
            return False

        if self._live_preview:
            accepted_text = f" {suggestion} "
        else:
            accepted_text = f"{word} {suggestion} "
        self.commit_text(IBus.Text.new_from_string(accepted_text))
        self._learn_committed_word(word)
        if self._learning_allowed():
            self.learned_words.record(word, suggestion, accepted=True)
            self._maybe_schedule_ai_sync()
        self._last_committed_word = normalize_word(suggestion)
        self.composer.clear()
        self._live_preview = ""
        self._dismissed_suggestion_word = None
        self._render()
        return True

    def _commit_buffer(self, *, learn: bool = False) -> None:
        word = self._preview().strip()
        if learn and self.composer.raw:
            self._learn_committed_word(word)
        if self.composer.raw and not self._live_preview:
            self.commit_text(IBus.Text.new_from_string(self._preview()))
        self.composer.clear()
        self._live_preview = ""
        self._dismissed_suggestion_word = None
        self._render()

    def _replace_live_text(self) -> None:
        """Apply only the changed suffix of the live composition."""
        preview = self._preview()
        common = 0
        limit = min(len(self._live_preview), len(preview))
        while common < limit and self._live_preview[common] == preview[common]:
            common += 1
        remove_length = len(self._live_preview) - common
        if remove_length:
            self.delete_surrounding_text(-remove_length, remove_length)
        replacement = preview[common:]
        if replacement:
            self.commit_text(IBus.Text.new_from_string(replacement))
        self._live_preview = preview
        self._render()

    def do_process_key_event(self, keyval: int, keycode: int, state: int) -> bool:
        if state & IBus.ModifierType.RELEASE_MASK:
            return False
        if self._terminal_input:
            return False
        self._key_event_count += 1
        _debug(f"key-event-count={self._key_event_count}")

        if (
            (state & IBus.ModifierType.CONTROL_MASK)
            and (state & IBus.ModifierType.ALT_MASK)
            and keyval in (Gdk.KEY_v, Gdk.KEY_V)
        ):
            _debug("toggle-shortcut")
            self._commit_buffer()
            self.settings["enabled"] = not self.settings.get("enabled", True)
            save_settings(self.settings)
            return True
        if state & (
            Gdk.ModifierType.CONTROL_MASK
            | Gdk.ModifierType.ALT_MASK
            | Gdk.ModifierType.SUPER_MASK
        ):
            self._hide_lookup_table()
            _debug("key-skipped modifier")
            return False
        _debug("key-event-unmodified")

        if keyval == Gdk.KEY_Tab:
            suggestion = self._current_suggestion()
            if suggestion and self._accept_suggestion(suggestion):
                return True
            self._last_committed_word = None
            self._commit_buffer()
            return False

        if keyval == Gdk.KEY_BackSpace:
            if self.composer.raw:
                self.composer.backspace(enabled=self.settings.get("enabled", True))
                if self._use_live_replacement:
                    self._replace_live_text()
                else:
                    self._render()
                return True
            return False
        if keyval == Gdk.KEY_Escape:
            suggestion = self._current_suggestion()
            if suggestion:
                self._dismissed_suggestion_word = self._preview().strip()
                self._render()
                return True
            if self.composer.raw:
                if self._live_preview:
                    self.delete_surrounding_text(
                        -len(self._live_preview), len(self._live_preview)
                    )
                    self._live_preview = ""
                self.composer.clear()
                self._render()
                return True
            return False
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab, Gdk.KEY_space):
            self._commit_buffer(learn=True)
            return False

        try:
            codepoint = Gdk.keyval_to_unicode(keyval)
        except Exception as error:
            _debug(f"keyval-decode-error={type(error).__name__}")
            raise
        _debug(f"keyval-decoded has-unicode={bool(codepoint)}")
        if not codepoint:
            self._last_committed_word = None
            _debug("key-skipped no-unicode")
            self._commit_buffer()
            return False
        char = chr(codepoint)
        if not char.isprintable() or char.isspace() or not char.isalpha():
            _debug("key-skipped non-letter")
            self._commit_buffer(learn=True)
            if char in ".!?\n\r":
                self._last_committed_word = None
            return False

        self.composer.insert(char)
        self._dismissed_suggestion_word = None
        if self._use_live_replacement:
            _debug("text-event handled as-live-replacement")
            self._replace_live_text()
        else:
            _debug("text-event handled as-preedit")
            self._render()
        return True

    def do_focus_out(self) -> None:
        self._commit_buffer()
        self._last_committed_word = None

    def do_reset(self) -> None:
        self.composer.clear()
        self._live_preview = ""
        self._last_committed_word = None
        self._dismissed_suggestion_word = None
        self._render()


def main() -> None:
    IBus.init()
    bus = IBus.Bus.new()
    factory = IBus.Factory.new(bus.get_connection())
    factory.add_engine(ENGINE_NAME, GoVietEngine.__gtype__)
    bus.request_name(COMPONENT_NAME, 0)
    IBus.main()


if __name__ == "__main__":
    main()
