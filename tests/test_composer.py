import unittest

from vietkey.composer import TelexComposer, compose


class TelexComposerTests(unittest.TestCase):
    def test_standard_and_flexible_telex(self):
        cases = {
            "ddooij": "đội",
            "dduowcj": "được",
            "dduocwj": "được",
            "laij": "lại",
            "laji": "lại",
            "ana": "ân",
            "toio": "tôi",
            "khonog": "không",
            "luoiwf": "lười",
            "buwowng": "bương",
            "duowng": "dương",
            "duongw": "dương",
            "hoaf": "hòa",
            "hoanf": "hoàn",
            "thuys": "thúy",
            "thuyns": "thuýn",
            "uowngw": "uongw",
            "uwowngw": "uongw",
            "aawngw": "angw",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_incremental_composition_updates_like_ibus_key_events(self):
        composer = TelexComposer()
        previews = [composer.insert(char) for char in "ddooij"]
        self.assertEqual(previews, ["d", "đ", "đo", "đô", "đôi", "đội"])

    def test_backspace_matches_unikey_for_tone_repositioning(self):
        cases = {
            "thaays": ["thấy", "thấ", "th", "t", ""],
            "ddooij": ["đội", "độ", "đ", ""],
            "dduocwj": ["được", "đượ", "đư", "đ", ""],
            "luoiwf": ["lười", "lườ", "lư", "l", ""],
            "aw": ["ă", ""],
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                composer = TelexComposer()
                for char in raw:
                    composer.insert(char)

                actual = [composer.preview]
                while composer.raw:
                    actual.append(composer.backspace())

                self.assertEqual(actual, expected)

    def test_backspace_removes_last_raw_key_when_vietnamese_is_disabled(self):
        composer = TelexComposer()
        for char in "thaays":
            composer.insert(char)

        self.assertEqual(composer.backspace(enabled=False), "thaay")
        self.assertEqual(composer.raw, "thaay")

    def test_invalid_syllable_restore_does_not_use_english_word_list(self):
        self.assertEqual(compose("internet"), "internet")
        self.assertEqual(compose("readme"), "readme")
        self.assertEqual(compose("verrsion"), "version")
        self.assertEqual(compose("verrs"), "vers")

    def test_repeating_shape_key_escapes(self):
        cases = {
            "aaa": "aa",
            "aaaa": "aaa",
            "eee": "ee",
            "ooo": "oo",
            "ddd": "dd",
            "aw": "ă",
            "aww": "aw",
            "awww": "aww",
            "aaw": "ă",
            "aaww": "aw",
            "aaaw": "aaw",
            "uuw": "ưu",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_repeating_tone_key_escapes(self):
        cases = {
            "coss": "cos",
            "cosss": "coss",
            "cossss": "cosss",
            "toansz": "toan",
            "toanz": "toanz",
            "aaz": "âz",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_invalid_tone_on_closed_stop_coda_stays_literal(self):
        self.assertEqual(compose("toatf"), "toatf")


if __name__ == "__main__":
    unittest.main()
