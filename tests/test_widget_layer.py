"""Regression: On Top must use WlrLayer.Overlay so fullscreen video cannot cover the widget."""

import os
import re
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDGET_QML = os.path.join(REPO_ROOT, "TetrisWidget.qml")

_LAYER_BINDING = re.compile(
    r"WlrLayershell\.layer:\s*alwaysOnTop\s*\?\s*WlrLayer\.(\w+)\s*:\s*WlrLayer\.(\w+)",
)


class WidgetLayerBindingTest(unittest.TestCase):
    def test_always_on_top_uses_overlay_not_top(self):
        with open(WIDGET_QML, encoding="utf-8") as handle:
            text = handle.read()
        match = _LAYER_BINDING.search(text)
        self.assertIsNotNone(match, "expected WlrLayershell.layer ternary bound to alwaysOnTop")
        on_top, on_bottom = match.group(1), match.group(2)
        self.assertEqual(
            on_top,
            "Overlay",
            "Hyprland draws fullscreen clients above WlrLayer.Top; On Top needs Overlay",
        )
        self.assertEqual(on_bottom, "Bottom")


if __name__ == "__main__":
    unittest.main()