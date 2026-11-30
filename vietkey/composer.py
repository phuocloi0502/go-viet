"""Telex-to-Vietnamese composition, independent from desktop integration."""

from __future__ import annotations

import unicodedata


_SHAPE_PAIRS = {
    "aa": "â",
    "aw": "ă",
    "ee": "ê",
    "oo": "ô",
    "ow": "ơ",
    "uw": "ư",
    "dd": "đ",
}
_SHAPE_TRIPLES = {
    "uow": "ươ",
    "uaw": "ưa",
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
        triple = text[index : index + 3]
        initial_qu_glide = index == 1 and text[:2].lower() == "qu"
        replacement = None if initial_qu_glide else _SHAPE_TRIPLES.get(triple.lower())
        if replacement is not None:
            output.append(_case_like(triple, replacement))
            index += 3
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
    """Apply a final Telex w to the last vowel nucleus in the word.

    UniKey-style typing allows the shape key to follow the whole syllable,
    including its final consonant: ``anw`` -> ``ăn`` and ``duongw`` ->
    ``dương``. The ordinary adjacent forms (``aw``, ``ow``, ``uw``, ``uow``
    and ``uaw``) are handled by the pair/triple pass instead.
    """
    lowered_text = text.lower()
    if not lowered_text.endswith("w"):
        return text

    suffix_start = len(text)
    while suffix_start > 0 and text[suffix_start - 1].lower() == "w":
        suffix_start -= 1
    base = text[:suffix_start]
    vowel_end = len(base)
    while vowel_end > 0 and base[vowel_end - 1].lower() not in _VOWELS:
        vowel_end -= 1
    vowel_start = vowel_end
    while vowel_start > 0 and base[vowel_start - 1].lower() in _VOWELS:
        vowel_start -= 1
    if base.lower().startswith("qu") and vowel_start == 1 and vowel_end > 2:
        # The u in initial qu is a glide; w marks the following vowel.
        vowel_start += 1
    if vowel_start == vowel_end:
        return text

    nucleus = base[vowel_start:vowel_end]
    lowered = nucleus.lower()
    replacements = {
        "uoi": "ươi",
        "uo": "ươ",
        "ua": "ưa",
        "a": "ă",
        "o": "ơ",
        "u": "ư",
    }
    replacement = replacements.get(lowered)
    if replacement is None:
        # In a longer nucleus, w modifies its final eligible vowel.
        target = nucleus[-1].lower()
        replacement = {"a": "ă", "o": "ơ", "u": "ư"}.get(target)
        if replacement is None:
            return text
        source = nucleus[-1:]
        return base[: vowel_end - 1] + _case_like(source, replacement) + base[vowel_end:]

    return base[:vowel_start] + _case_like(nucleus, replacement) + base[vowel_end:]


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
    if nucleus in {"oa", "oe", "uy"}:
        return vowels[1]
    if len(vowels) == 3:
        return vowels[1]
    return vowels[0]


def _apply_tone(text: str, tone: str) -> str:
    target = _tone_target(text)
    if target is None:
        return text
    char = text[target]
    toned = unicodedata.normalize("NFC", char + _TONE_MARKS[tone])
    return text[:target] + toned + text[target + 1 :]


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
    remove_marks = raw[-1].lower() == "z" and any(
        char.lower() in _VOWELS for char in raw[:-1]
    )
    source = raw[:-1] if remove_marks else raw
    last_tone_key_index: int | None = None
    for index, char in enumerate(source):
        if char.lower() in _VOWELS:
            has_vowel = True
        elif has_vowel and char.lower() in _TONE_KEYS:
            key = char.lower()
            if (
                last_tone_key_index == index - 1
                and source[index - 1].lower() == key
            ):
                # Repeating the active tone key cancels its mark and leaves
                # one literal copy of that key, matching Telex escape input:
                # ``ass`` -> ``as`` and ``guitarr`` -> ``guitar``.
                tone = None
                last_tone_key_index = None
                body_chars.append(char)
                continue
            tone = _TONE_KEYS[char.lower()]
            last_tone_key_index = index
            continue
        last_tone_key_index = None
        body_chars.append(char)

    body = "".join(body_chars)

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
    rendered = _apply_trailing_w(rendered)
    if _allow_trailing_shape:
        rendered = _apply_trailing_shape_key(rendered)
    if remove_marks:
        rendered = "".join(
            char
            for char in unicodedata.normalize("NFD", rendered)
            if unicodedata.category(char) != "Mn"
        )
        return unicodedata.normalize("NFC", rendered)
    if tone:
        rendered = _apply_tone(rendered, tone)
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

    def backspace(self) -> str:
        self.raw = self.raw[:-1]
        return self.preview

    def clear(self) -> None:
        self.raw = ""

    def take(self, enabled: bool = True) -> str:
        result = compose(self.raw, enabled=enabled)
        self.clear()
        return result
