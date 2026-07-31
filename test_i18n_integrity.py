import ast
from pathlib import Path
import re
import unittest

import i18n


ROOT = Path(__file__).resolve().parent


class I18nIntegrityTests(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        i18n.set_bundled_dir(str(ROOT / "i18n-bundled"))

    def test_every_offered_language_is_complete_offline(self):
        failures = {}
        for code, _name in i18n.LANGUAGE_CHOICES:
            if code == "en":
                continue
            self.assertTrue(i18n.has_language(code), f"missing offline bundle for {code}")
            missing = i18n.missing_ui_keys(code)
            if missing:
                failures[code] = missing[:8]
            for key, english in i18n.base_strings().items():
                translated = i18n.STRINGS.get(key, {}).get(code) or i18n._extra.get(code, {}).get(key, "")
                self.assertEqual(
                    sorted(re.findall(r"\{[A-Za-z_][A-Za-z0-9_]*\}", english)),
                    sorted(re.findall(r"\{[A-Za-z_][A-Za-z0-9_]*\}", translated)),
                    f"{code}: placeholders changed for {key}",
                )
        self.assertEqual({}, failures)

    def test_main_languages_match_the_web_app(self):
        self.assertEqual(
            {"en", "pt", "es", "fr", "de", "it", "ja", "zh", "ko", "ru", "ar", "nl", "fa"},
            set(i18n.SUPPORTED),
        )

    def test_qt_visible_copy_uses_translation_keys(self):
        tree = ast.parse((ROOT / "lexio_player.py").read_text(encoding="utf-8"))
        ui_calls = {
            "QLabel", "QPushButton", "setText", "setWindowTitle",
            "setPlaceholderText", "setToolTip", "question", "information",
            "warning", "critical", "QCheckBox", "QRadioButton", "QGroupBox",
            "QAction", "addItem", "addItems", "addTab", "setTitle",
            "setHeaderLabel", "setStatusTip", "about",
        }
        allowed_controls = {"X", "x", "v", "1.0x", "A", "B", "CC", "VLC", "Lexio Coach", "Lexio Player"}
        def visible_fragments(argument):
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                return [argument.value]
            if isinstance(argument, ast.JoinedStr):
                return [part.value for part in argument.values
                        if isinstance(part, ast.Constant) and isinstance(part.value, str)]
            if isinstance(argument, ast.BinOp):
                return visible_fragments(argument.left) + visible_fragments(argument.right)
            if isinstance(argument, (ast.List, ast.Tuple)):
                return [item for child in argument.elts for item in visible_fragments(child)]
            if isinstance(argument, ast.Call):
                called = argument.func.id if isinstance(argument.func, ast.Name) else ""
                if called == "T":
                    return []
            return []

        literals = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else ""
            )
            if name not in ui_calls:
                continue
            for argument in node.args:
                for fragment in visible_fragments(argument):
                    value = fragment.strip()
                    markup_fragment = "<" in value or "style=" in value or value.startswith(";")
                    if any(char.isalpha() for char in value) and value not in allowed_controls and not markup_fragment:
                        literals.append((node.lineno, value))
        self.assertEqual([], literals)


if __name__ == "__main__":
    unittest.main()
