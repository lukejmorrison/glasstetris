"""Control bar: separate CCW/CW rotate buttons, tooltips, and Z key binding."""

import json
import os
import re
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDGET_QML = os.path.join(REPO_ROOT, "TetrisWidget.qml")
I18N_EN = os.path.join(REPO_ROOT, "i18n", "en.json")

CONTROL_MODEL_BLOCK = re.compile(
    r"Repeater\s*\{\s*model:\s*\[(.*?)\]\s*delegate:\s*Rectangle",
    re.DOTALL,
)

ROTCCW_ENTRY = re.compile(
    r'\{\s*id:\s*"rotccw"\s*,\s*label:\s*"↺"',
)
ROTCW_ENTRY = re.compile(
    r'\{\s*id:\s*"rotcw"\s*,\s*label:\s*"↻"',
)

TIP_CCW = 'case "rotccw": return "Rotate counter-clockwise (Z)"'
TIP_CW = 'case "rotcw": return "Rotate clockwise (↑, W or X)"'

CLICK_CCW = 'else if (modelData.id === "rotccw") win.actionRotate(-1)'
CLICK_CW = 'else if (modelData.id === "rotcw") win.actionRotate(1)'

ROTATE_ICON = re.compile(
    r"RotateArrowIcon\s*\{[\s\S]*?"
    r'clockwise:\s*modelData\.id\s*===\s*"rotcw"',
)

Z_ROTATE = re.compile(
    r"event\.key\s*===\s*Qt\.Key_Z[\s\S]*?win\.actionRotate\(-1\)",
)


class ControlsRotateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(WIDGET_QML, encoding="utf-8") as handle:
            cls.widget_text = handle.read()
        with open(I18N_EN, encoding="utf-8") as handle:
            cls.keys_hint = json.load(handle)["keysHint"]

    def test_control_model_has_rotccw_and_rotcw_entries(self):
        match = CONTROL_MODEL_BLOCK.search(self.widget_text)
        self.assertIsNotNone(match, "expected control row Repeater model array")
        model_body = match.group(1)
        self.assertRegex(model_body, ROTCCW_ENTRY)
        self.assertRegex(model_body, ROTCW_ENTRY)
        self.assertNotIn('"rot"', model_body)

    def test_rotate_buttons_use_drawn_icons(self):
        self.assertRegex(self.widget_text, ROTATE_ICON)
        path = os.path.join(REPO_ROOT, "RotateArrowIcon.qml")
        self.assertTrue(os.path.isfile(path), "RotateArrowIcon.qml component expected")

    def test_rotate_tooltips_and_clicks(self):
        self.assertIn(TIP_CCW, self.widget_text)
        self.assertIn(TIP_CW, self.widget_text)
        self.assertIn(CLICK_CCW, self.widget_text)
        self.assertIn(CLICK_CW, self.widget_text)

    def test_z_key_rotates_counter_clockwise(self):
        self.assertRegex(self.widget_text, Z_ROTATE)

    def test_keys_hint_mentions_rotate_and_z(self):
        self.assertIn("Z", self.keys_hint)
        self.assertIn("Rotate", self.keys_hint)


if __name__ == "__main__":
    unittest.main()