"""Telex-to-Vietnamese composition, independent from desktop integration."""

from __future__ import annotations

import unicodedata
from itertools import combinations


_SHAPE_PAIRS = {
    "aa": "â",
    "ee": "ê",
    "oo": "ô",
    "dd": "đ",
}
_TONE_KEYS = {"s": "acute", "f": "grave", "r": "hook", "x": "tilde", "j": "dot"}
_TONE_MARKS = {
    "acute": "\u0301",
    "grave": "\u0300",
    "hook": "\u0309",
    "tilde": "\u0303",
    "dot": "\u0323",
}
_VOWELS = set("aeiouyăâêôơư")
_ONSETS = {
    "", "b", "c", "ch", "d", "đ", "g", "gh", "gi", "h", "k", "kh",
    "l", "m", "n", "ng", "ngh", "nh", "p", "ph", "q", "qu", "r", "s",
    "t", "th", "tr", "v", "x",
}
_CODAS = {"", "c", "ch", "m", "n", "ng", "nh", "p", "t"}
# Root spellings of Vietnamese vowel nuclei. Shape variants (â/ă, ê, ô/ơ, ư)
# share their unmarked root here; this validates syllable structure, not words.
_VOWEL_NUCLEI = {
    "a", "e", "i", "o", "u", "y",
    "ai", "ao", "au", "ay", "eo", "eu", "ia", "ie", "iu", "oa", "oe",
    "oi", "ua", "ue", "ui", "uo", "uu", "uy", "ye",
    "ieu", "oai", "oay", "oeo", "uay", "uoi", "uou", "uya", "uye",
    "uyu", "yeu",
}


def _case_like(source: str, replacement: str) -> str:
    if source.isupper():
        return replacement.upper()
    if source[:1].isupper():
        return replacement.upper()
    return replacement


def _apply_shape_pairs(text: str) -> str:
    output: list[str] = []
    index = 0
    while index < len(text):
        if text[index].lower() in "aeod":
            run_end = index + 1
            while run_end < len(text) and text[run_end].lower() == text[index].lower():
                run_end += 1
            if run_end - index >= 3:
                # UniKey uses the third identical shape key to undo the shape
                # and keep the remaining keys literal: aaa -> aa, ddd -> dd.
                output.append(text[index : run_end - 1])
                index = run_end
                continue

        pair = text[index : index + 2]
        replacement = _SHAPE_PAIRS.get(pair.lower())
        if replacement is not None:
            output.append(_case_like(pair, replacement))
            index += 2
        else:
            output.append(text[index])
            index += 1
    return "".join(output)


def _apply_trailing_w(text: str) -> str:
    """Apply each Telex w to its vowel, including split forms such as uwow."""
    chars = list(text)
    w_changes: list[tuple[int, str, str]] = []
    replacements = {
        "uoi": "ươi", "uo": "ươ", "uô": "ươ", "ua": "ưa", "uu": "ưu",
        "ưo": "ươ",
        "a": "ă", "â": "ă", "o": "ơ", "ô": "ơ", "u": "ư",
    }
    undo_replacements = {
        "uoi": "uoi", "uo": "uo", "uô": "uo", "ua": "ua", "uu": "uu",
        "ưo": "uo",
        "a": "a", "â": "a", "o": "o", "ô": "o", "u": "u",
    }
    index = 0
    while index < len(chars):
        if chars[index].lower() != "w":
            index += 1
            continue

        marker_index = index
        run_end = index + 1
        while run_end < len(chars) and chars[run_end].lower() == "w":
            run_end += 1

        vowel_end = index
        while vowel_end > 0 and chars[vowel_end - 1].lower() not in _VOWELS:
            vowel_end -= 1
        vowel_start = vowel_end
        while vowel_start > 0 and chars[vowel_start - 1].lower() in _VOWELS:
            vowel_start -= 1
        active_changes = [
            change for change in w_changes
            if vowel_start <= change[0] < vowel_end
        ]
        if vowel_start == vowel_end:
            index += 1
            continue
        if "".join(chars[:2]).lower() == "qu" and vowel_start == 1 and vowel_end > 2:
            vowel_start += 1

        nucleus = "".join(chars[vowel_start:vowel_end])
        replacement = replacements.get(nucleus.lower())
        if active_changes and replacement is None:
            # UniKey treats a later w in the same syllable as undoing prior
            # w-shapes, even when a coda separates the two keys. Keep the new
            # w key(s) literal after restoring the unshaped vowel sequence.
            for start, shaped, unshaped in reversed(active_changes):
                chars[start : start + len(shaped)] = list(unshaped)
                w_changes.remove((start, shaped, unshaped))
            index = run_end
            continue

        if run_end - index > 1 and not active_changes:
            # Repeating w cancels a shape typed by another Telex key and leaves
            # one copy literal (e.g. aaww -> aw).
            if index > 0 and chars[index - 1].lower() in {"â", "ă"}:
                chars[index - 1] = _case_like(chars[index - 1], "a")
            elif index > 0 and chars[index - 1].lower() in {"ô", "ơ"}:
                chars[index - 1] = _case_like(chars[index - 1], "o")
            elif index > 0 and chars[index - 1].lower() == "ư":
                chars[index - 1] = _case_like(chars[index - 1], "u")
            del chars[index]
            index += run_end - index - 1
            continue

        if replacement is not None:
            shaped = list(_case_like(nucleus, replacement))
            unshaped = _case_like(nucleus, undo_replacements[nucleus.lower()])
            if active_changes:
                # A later w can extend a shape across a newly entered vowel,
                # as in uwow -> ươ. Replace the earlier per-key undo records
                # with one record for the full nucleus.
                for change in active_changes:
                    w_changes.remove(change)
            w_changes.append((vowel_start, "".join(shaped), unshaped))
            chars[vowel_start:vowel_end] = shaped
            del chars[marker_index]
            index = marker_index
            continue

        target = next(
            (pos for pos in range(vowel_end - 1, vowel_start - 1, -1)
             if chars[pos].lower() in {"a", "â", "o", "ô", "u"}),
            None,
        )
        if target is None:
            index += 1
            continue
        marked = {"a": "ă", "â": "ă", "o": "ơ", "ô": "ơ", "u": "ư"}[
            chars[target].lower()
        ]
        unmarked = {"a": "a", "â": "a", "o": "o", "ô": "o", "u": "u"}[
            chars[target].lower()
        ]
        w_changes.append(
            (target, _case_like(chars[target], marked), _case_like(chars[target], unmarked))
        )
        chars[target] = _case_like(chars[target], marked)
        del chars[marker_index]
        index = marker_index

    return "".join(chars)


def _apply_trailing_shape_key(text: str) -> str:
    """Allow a repeated-vowel key after the syllable coda to mark its vowel.

    This supports placements such as ``ana`` -> ``ân``, ``toio`` -> ``tôi``,
    ``ddongo`` -> ``đông`` and ``khonog`` -> ``không``. The trigger may be
    followed by final consonants, but not by another vowel. Adjacent pairs
    remain the job of ``_apply_shape_pairs``.
    """
    if not text:
        return text
    trigger_index = len(text) - 1
    while trigger_index >= 0 and text[trigger_index].lower() not in _VOWELS:
        trigger_index -= 1
    if trigger_index < 0:
        return text

    key = text[trigger_index].lower()
    marked = {"a": "â", "e": "ê", "o": "ô"}.get(key)
    if marked is None:
        return text

    base = text[:trigger_index] + text[trigger_index + 1 :]
    target = next(
        (index for index in range(trigger_index - 1, -1, -1) if base[index].lower() == key),
        None,
    )
    # Delayed shape keys are useful when the repeated vowel is close to its
    # target (``ana`` -> ``ân``, ``toio`` -> ``tôi``). Searching across a long
    # stretch of letters makes ordinary text such as ``readme`` turn into
    # ``rêadm``. Keep distant matches literal; adjacent Telex pairs are still
    # handled by _apply_shape_pairs above.
    if target is None or trigger_index - target > 2:
        return text
    return base[:target] + _case_like(base[target], marked) + base[target + 1 :]


def _plain_vowel(char: str) -> str:
    decomposed = unicodedata.normalize("NFD", char.lower())
    return decomposed[0] if decomposed else char.lower()


def _root_text(text: str) -> str:
    """Remove Vietnamese shape and tone marks for syllable validation."""
    output: list[str] = []
    for char in text.lower():
        if char == "đ":
            output.append("d")
            continue
        decomposed = unicodedata.normalize("NFD", char)
        if not decomposed:
            continue
        root = decomposed[0]
        if root.isalpha() and root.isascii():
            output.append(root)
    return "".join(output)


def _is_valid_syllable(text: str, tone: str | None = None) -> bool:
    """Check Vietnamese onset + vowel nucleus + coda, without a word list."""
    root = _root_text(text)
    if not root or not root.isascii() or not root.isalpha():
        return False
    for onset in _ONSETS:
        if not root.startswith(onset):
            continue
        remainder = root[len(onset) :]
        if onset and not remainder:
            # Keep doubled d visible as đ while the syllable is still being
            # entered; the vowel may arrive on the next key event.
            return True
        for coda in _CODAS:
            nucleus = remainder[: len(remainder) - len(coda)] if coda else remainder
            if coda and not remainder.endswith(coda):
                continue
            if nucleus in _VOWEL_NUCLEI:
                if tone in {"grave", "hook", "tilde"} and coda in {"c", "ch", "p", "t"}:
                    return False
                return True
    return False


def _has_shape_escape(text: str) -> bool:
    index = 0
    while index < len(text):
        char = text[index].lower()
        end = index + 1
        while end < len(text) and text[end].lower() == char:
            end += 1
        if char in "aeod" and end - index >= 3:
            return True
        index = end
    return False


def _syllable_vowel_indices(text: str) -> list[int]:
    vowels = [i for i, char in enumerate(text) if char.lower() in _VOWELS]
    lowered = text.lower()
    # In Vietnamese, u after q and i after g form the initial glide when
    # another vowel follows; they do not receive the tone in words like
    # "quá" and "già".
    if len(vowels) > 1 and lowered.startswith("qu") and vowels[0] == 1:
        vowels = vowels[1:]
    elif len(vowels) > 1 and lowered.startswith("gi") and vowels[0] == 1:
        vowels = vowels[1:]
    return vowels


def _tone_target(text: str) -> int | None:
    vowels = _syllable_vowel_indices(text)
    if not vowels:
        return None
    if len(vowels) == 1:
        return vowels[0]

    # Vietnamese orthography places the tone on the marked vowel when one is
    # present; otherwise use the central/primary vowel of common nuclei.
    marked = [i for i in vowels if text[i].lower() in "ăâêôơư"]
    if marked:
        return marked[-1] if len(marked) > 1 else marked[0]

    nucleus = "".join(_plain_vowel(text[i]) for i in vowels)
    if len(vowels) == 3:
        return vowels[1]
    if nucleus in {"oa", "oe", "uy"}:
        # UniKey's default placement uses the first vowel while the syllable
        # is open, then moves the tone to the second vowel when a coda is
        # added. The modern-style option always uses the second vowel.
        return vowels[1] if vowels[-1] < len(text) - 1 else vowels[0]
    return vowels[0]


def _apply_tone(text: str, tone: str) -> str:
    target = _tone_target(text)
    if target is None:
        return text
    char = text[target]
    toned = unicodedata.normalize("NFC", char + _TONE_MARKS[tone])
    return text[:target] + toned + text[target + 1 :]


def _tone_can_apply_to_prefix(text: str, allow_trailing_shape: bool) -> bool:
    """Only interpret a tone key while the buffered prefix is a VN syllable."""
    shape_escape = _has_shape_escape(text)
    rendered = _apply_shape_pairs(text)
    if not shape_escape:
        rendered = _apply_trailing_w(rendered)
        if allow_trailing_shape:
            rendered = _apply_trailing_shape_key(rendered)
    return _is_valid_syllable(rendered)


def compose(
    raw: str,
    enabled: bool = True,
    *,
    _allow_trailing_shape: bool = True,
    _check_shape_escape: bool = True,
) -> str:
    """Return a Telex-rendered preview for the current uncommitted word."""
    if not enabled or not raw:
        return raw

    # If a delayed a/e/o was interpreted as a shape key, typing that key once
    # more restores the literal word: ``readmee`` -> ``readme``.
    if (
        _check_shape_escape
        and len(raw) >= 3
        and raw[-1].lower() in "aeo"
        and raw[-2].lower() == raw[-1].lower()
    ):
        key = raw[-1].lower()
        prefix = raw[:-2]
        previous = prefix.lower().rfind(key)
        if previous >= 0 and previous < len(prefix) - 1:
            return compose(
                raw[:-1],
                enabled,
                _allow_trailing_shape=False,
                _check_shape_escape=False,
            )

    tone = None
    body_chars: list[str] = []
    has_vowel = False
    escaped_marker = False
    source = raw
    index = 0
    while index < len(source):
        char = source[index]
        if char.lower() in _VOWELS:
            has_vowel = True
        elif has_vowel and char.lower() in _TONE_KEYS:
            current_body = "".join(body_chars)
            if not _tone_can_apply_to_prefix(current_body, _allow_trailing_shape):
                # A Telex tone key after a non-Vietnamese coda is ordinary
                # text. For example, `verr` escapes the r tone key as a
                # literal r, so the following s in `verrsion` stays literal.
                body_chars.append(char)
                escaped_marker = True
                index += 1
                continue
            run_end = index + 1
            while run_end < len(source) and source[run_end].lower() == char.lower():
                run_end += 1
            if run_end - index > 1:
                # The first key set the tone, the second cancels it; further
                # copies remain literal: cosss -> coss.
                tone = None
                body_chars.extend(source[index + 1 : run_end])
                escaped_marker = True
                index = run_end
                continue
            tone = _TONE_KEYS[char.lower()]
            index += 1
            continue
        elif has_vowel and char.lower() == "z":
            # Telex z removes the active tone only. If there is no tone to
            # remove, keep the key literal; shape marks such as â and ơ stay.
            if tone is not None:
                tone = None
            else:
                body_chars.append(char)
                escaped_marker = True
            index += 1
            continue
        body_chars.append(char)
        index += 1

    body = "".join(body_chars)
    shape_escape = _has_shape_escape(body)
    # A second w can undo an earlier shape even when a coda was typed between
    # the two keys, so look across the whole word rather than only for ``ww``.
    repeated_w_escape = body.lower().count("w") > 1

    # End-of-word mark mode accepts a delayed second d alongside other marks,
    # e.g. ``duongwwfd``. A plain word such as ``did`` stays literal.
    has_other_mark = tone is not None or any(char.lower() == "w" for char in body)
    if (
        has_other_mark
        and len(body) > 1
        and body[0].lower() == "d"
        and body[-1].lower() == "d"
    ):
        body = body[0] + body[-1] + body[1:-1]

    rendered = _apply_shape_pairs(body)
    if not shape_escape:
        rendered = _apply_trailing_w(rendered)
    if _allow_trailing_shape and not shape_escape:
        rendered = _apply_trailing_shape_key(rendered)
    if tone:
        rendered = _apply_tone(rendered, tone)
    needs_validation = tone is not None or (
        rendered != raw and not (escaped_marker or shape_escape or repeated_w_escape)
    )
    if needs_validation and not _is_valid_syllable(rendered, tone):
        # UniKey's auto-restore is based on Vietnamese syllable structure, not
        # an English dictionary. Restore the user's exact keystrokes when a
        # proposed Telex conversion cannot form a Vietnamese syllable.
        return raw
    return rendered


class TelexComposer:
    """Stateful word buffer used by the input-method adapter."""

    def __init__(self) -> None:
        self.raw = ""

    @property
    def preview(self) -> str:
        return compose(self.raw)

    def insert(self, char: str) -> str:
        self.raw += char
        return self.preview

    def backspace(self, enabled: bool = True) -> str:
        preview = compose(self.raw, enabled=enabled)
        if not preview:
            self.raw = self.raw[:-1]
            return compose(self.raw, enabled=enabled)

        # UniKey deletes the last displayed character, not necessarily the
        # last Telex key. A tone key can follow the character it marks, so
        # deleting only the final raw key would remove the tone instead of
        # the visible coda (e.g. `thaays`: `thấy` -> `thấ`). Find the smallest
        # set of raw keys whose removal produces that displayed prefix.
        target = preview[:-1]
        raw_length = len(self.raw)
        attempts = 0
        for count in range(1, raw_length + 1):
            for removed_indices in combinations(range(raw_length - 1, -1, -1), count):
                removed = set(removed_indices)
                candidate = "".join(
                    char for index, char in enumerate(self.raw) if index not in removed
                )
                if compose(candidate, enabled=enabled) == target:
                    self.raw = candidate
                    return compose(self.raw, enabled=enabled)
                attempts += 1
                if attempts >= 25_000:
                    self.raw = self.raw[:-1]
                    return compose(self.raw, enabled=enabled)

        self.raw = self.raw[:-1]
        return compose(self.raw, enabled=enabled)

    def clear(self) -> None:
        self.raw = ""

    def take(self, enabled: bool = True) -> str:
        result = compose(self.raw, enabled=enabled)
        self.clear()
        return result
