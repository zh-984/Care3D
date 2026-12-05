"""Liquid-glass visuals must leave existing application contracts untouched.

Source snapshots intentionally cover only original UI text, signal bindings and
business handlers. The rendering module is free to evolve without these hashes.
"""
import ast
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QEvent, QPoint, QPointF, QPropertyAnimation, QRectF, Qt
from PyQt6.QtGui import QEnterEvent, QMouseEvent
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtWidgets import QApplication, QPushButton

from core.config import ConfigManager
from core.mouse_tracker import MouseSpeedTracker
from ui.settings_window import SettingsWindow

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]
BASELINE = {
    "ui/settings_window.py": {
        # The wheel-edit tooltip was removed when wheel editing was disabled.
        "strings": "b83f42e40c2814c1bbcb29276385b0723f22eabba9f12b043fc956f36946f37f",
        "connects": "bf0ad586992fe2985b12200b175ca82722f596b892bbb87d3f0faae56b90ae89",
        "bodies": {
            "_on_setting_changed": "eebecf98ab4b394ffd10c5f053f14297406a1b1c21de5b79b1a058756c294fcb",
            "_apply_preset": "636eb131b3747e2096533de971d06bd1b7992c70cb75a22d4c7d72e63d1e2ec1",
            "_save_config": "8ae7cd1ec24fd018c6436ba45d06b8e2c0ce8d3902ea63b44273df50ea7ac3f8",
            "_on_reset_current_profile": "923e0504d56dbe7a0e2c7edb758a81d61aad9c7d50c38ec7ae4514c6e9349230",
            "_apply_pubg_preset": "7c0f6f2992a22366014a00a50dcaa7a09942b2392907c66506df76e6e9f4db91",
            "_apply_light_preset": "84d7d6a14fdca0486047b98bb9283bf0f10c9d580c5061be82a09848def86fcc",
            "_apply_heavy_preset": "0c8f414bdbabfa3032dfbe43f21a90bb7584fa72eb6321ce762e2b4abdd9b767",
            "_on_target_selected": "aac958ff28f5ceeaf670e38a7f9e79ac6e32d16c0dd897e2b7d3da4806a752a0",
            "_pick_anchor_color": "a0b717524cfcec2f237d0e070d84ae27c981499d5c80f67d889482f776ac544c",
            "_pick_edge_triangles_color": "e168668c949e605149af251971d0990b36bc2b4ea2ef4c19bf1636a4a4aa612f",
            "_pick_reference_columns_color": "e18794448bfbc5777de24bd3dac5374c2e98d65269da8e7663bf32c74720244d",
            "_pick_corner_color": "806be9c8235df31282e249c4c55be3c469f76f19d49048eab54f2eea5f5742e6",
            "_pick_center_color": "917475f5850d08d6eb46043e5b67f13db01b67911217df3859776f7b88aa586b",
            "_on_screen_selected": "e4600e53e68fa08f21d8f0be78da97cfba827eca26834a4dfb52910749e7ae37",
            "_on_retop_clicked": "9c837b5e76d668594c547a8aee1d423878757644591e785dd489190e63b8fb79",
            "_on_toggle_overlay_clicked": "9fd2d5126f92c9cb8548706f127063e29028dc553036f02b02924f2ffd604e55",
            "_on_reset_defaults_clicked": "ac8f41236ed7093f53c58a8d5ec12b8cf9531135911ae38719d6b74cdd135a3f",
            "closeEvent": "db7431831a2e1247edf0c3d12e794b608de7155417a79519b1b87990bbc5f916"
        }
    },
    "ui/optional_panel.py": {
        "strings": "f96ba1785d7ee073bdfaa2d39bdcb79b8076c06ad45d48b3b33c079c9b7771ca",
        "connects": "5c733368020236ce53585bd44ea5c2be9d5a14f62ab0fb30de4d704e07f2e830",
        "bodies": {}
    }
}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True).encode()).hexdigest()


def stable_ast_dump(node):
    """Match compact snapshots without Python-version-specific empty fields."""
    if isinstance(node, ast.AST):
        fields = []
        for name, value in ast.iter_fields(node):
            if value == [] or (value is None and not (isinstance(node, ast.Constant) and name == "value")):
                continue
            fields.append(f"{name}={stable_ast_dump(value)}")
        return f"{type(node).__name__}({', '.join(fields)})"
    if isinstance(node, list):
        return f"[{', '.join(stable_ast_dump(value) for value in node)}]"
    return repr(node)


class UiContractTests(unittest.TestCase):
    def test_snapshot_format_preserves_semantic_changes_without_empty_fields(self):
        simple = ast.parse("def f():\n    return 1").body[0]
        self.assertEqual(stable_ast_dump(simple),
                         "FunctionDef(name='f', args=arguments(), body=[Return(value=Constant(value=1))])")
        self.assertNotEqual(stable_ast_dump(simple), stable_ast_dump(ast.parse("def f():\n    return 2").body[0]))
        self.assertIn("Constant(value=None)", stable_ast_dump(ast.parse("x = None")))

    def test_existing_chinese_text_signal_bindings_and_business_handlers_are_unchanged(self):
        for name, expected in BASELINE.items():
            tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
            strings = sorted(node.value for node in ast.walk(tree)
                             if isinstance(node, ast.Constant) and isinstance(node.value, str)
                             and any("\u4e00" <= char <= "\u9fff" for char in node.value))
            connects = sorted(stable_ast_dump(node)
                              for node in ast.walk(tree) if isinstance(node, ast.Call)
                              and isinstance(node.func, ast.Attribute)
                              and node.func.attr == "connect")
            with self.subTest(file=name):
                self.assertEqual(digest(strings), expected["strings"], "Existing UI text changed")
                self.assertEqual(digest(connects), expected["connects"], "Signal-slot wiring changed")
            methods = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
            for method, expected_digest in expected["bodies"].items():
                with self.subTest(file=name, handler=method):
                    self.assertEqual(digest(stable_ast_dump(methods[method])),
                                     expected_digest, "Business handler changed")


class LiquidInteractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manager = ConfigManager(self.tmp.name)
        self.window = SettingsWindow(self.manager, MouseSpeedTracker())
        self.window.resize(840, 750)
        self.window.show()
        APP.processEvents()

    def tearDown(self):
        self.window.hide()
        self.window.save_timer.stop()
        self.window.deleteLater()
        APP.processEvents()
        self.tmp.cleanup()

    def indicator(self, kind):
        if kind == "profile":
            return self.window._liquid_theme.segment
        return self.window.tabs.tabBar().indicator

    def test_original_panels_text_and_layout_structure_remain(self):
        self.assertEqual([self.window.tabs.tabText(i) for i in range(self.window.tabs.count())],
                         ["动态暗角", "边缘锚点", "固定细柱", "中心准星", "系统与屏幕", "可选扩展"])
        self.assertEqual([button.text() for button in
                          (self.window.btn_pre_custom, self.window.btn_pre_pubg,
                           self.window.btn_pre_light, self.window.btn_pre_heavy)],
                         ["我的设置", "平衡遮挡", "轻度遮挡", "加强遮挡"])
        layout = self.window.layout()
        margins = layout.contentsMargins()
        self.assertEqual((margins.left(), margins.top(), margins.right(), margins.bottom()),
                         (18, 16, 18, 14))
        self.assertEqual(layout.count(), 4)
        self.assertEqual(layout.spacing(), 8)
        self.assertEqual(layout.itemAt(0).widget().height(), 96)

    def test_hover_and_pressed_painting_do_not_change_parameters_or_geometry(self):
        button = self.window.btn_main_power
        state = asdict(self.manager.config)
        geometry = button.geometry()
        before = button.grab().toImage()
        requests = QSignalSpy(self.window.request_toggle_overlay)
        QTest.mouseMove(button, button.rect().center())
        QTest.mousePress(button, Qt.MouseButton.LeftButton, pos=button.rect().center())
        # A busy offscreen renderer may deliver the first animation frame late.
        for _ in range(20):
            if float(button.property("glassPress")) > .5:
                break
            QTest.qWait(20)
        pressed = button.grab().toImage()
        self.assertGreater(float(button.property("glassPress")), .5)
        self.assertNotEqual(before, pressed, "A press must provide visible feedback")
        self.assertEqual(button.geometry(), geometry, "Tactile feedback must not move the layout")
        self.assertEqual(asdict(self.manager.config), state)
        self.assertEqual(len(requests), 0)
        QTest.mouseRelease(button, Qt.MouseButton.LeftButton, pos=button.rect().center())
        self.assertEqual(len(requests), 1)
        self.assertEqual(asdict(self.manager.config), state)

    def test_buttons_keep_pointer_feedback(self):
        for button in self.window.findChildren(QPushButton):
            if button.isVisible() and button.isEnabled():
                with self.subTest(text=button.text()):
                    self.assertEqual(button.cursor().shape(), Qt.CursorShape.PointingHandCursor)

    def test_profile_indicator_moves_continuously_and_matches_selected_button(self):
        indicator = self.indicator("profile")
        initial = QRectF(indicator.property("liquidRect"))
        QTest.mouseClick(self.window.btn_pre_heavy, Qt.MouseButton.LeftButton)
        self.assertEqual(self.manager.config.active_profile, "strong")
        animation = indicator.animation
        self.assertGreater(animation.duration(), 0)
        target = QRectF(indicator.target_rect)
        self.assertNotEqual(initial, target)
        animation.setCurrentTime(max(1, animation.duration() // 3))
        intermediate = QRectF(indicator.property("liquidRect"))
        self.assertNotEqual(intermediate, initial)
        self.assertNotEqual(intermediate, target)
        animation.setCurrentTime(animation.duration())
        final = QRectF(indicator.property("liquidRect"))
        self.assertAlmostEqual(final.x(), target.x(), delta=.1)
        self.assertAlmostEqual(final.width(), target.width(), delta=.1)

    def test_tab_indicator_changes_once_and_realigns_after_resize(self):
        bar = self.window.tabs.tabBar()
        changes = QSignalSpy(self.window.tabs.currentChanged)
        indicator = self.indicator("tab")
        initial = QRectF(indicator.property("liquidRect"))
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.tabRect(3).center())
        self.assertEqual(self.window.tabs.currentIndex(), 3)
        self.assertEqual(len(changes), 1)
        indicator.animation.setCurrentTime(indicator.animation.duration())
        final = QRectF(indicator.property("liquidRect"))
        self.assertNotEqual(initial, final)
        self.assertTrue(final.intersects(QRectF(bar.tabRect(3))))
        self.window.resize(1000, 800)
        APP.processEvents()
        indicator.animation.setCurrentTime(indicator.animation.duration())
        final = QRectF(indicator.property("liquidRect"))
        self.assertAlmostEqual(final.center().x(), bar.tabRect(3).center().x(), delta=2)

    def test_slider_drag_lights_only_its_badge_without_extra_value_changes(self):
        slider = self.window.slider_vig_alpha
        badge = self.window.badge_vig_alpha
        other = self.window.badge_vig_sens
        values = QSignalSpy(slider.valueChanged)
        baseline = slider.value()
        slider.sliderPressed.emit()
        self.assertTrue(badge.property("sliderActive"))
        self.assertFalse(bool(other.property("sliderActive")))
        self.assertEqual(slider.value(), baseline)
        self.assertEqual(len(values), 0)
        slider.setValue(baseline + 1)
        self.assertEqual(len(values), 1)
        self.assertEqual(self.manager.config.vignette_max_alpha, (baseline + 1) / 100)
        slider.sliderReleased.emit()
        self.assertFalse(bool(badge.property("sliderActive")))

    def test_tab_hover_returns_when_reentering_the_same_item(self):
        bar = self.window.tabs.tabBar()
        position = QPointF(bar.tabRect(1).center())
        global_position = QPointF(bar.mapToGlobal(position.toPoint()))
        def enter_and_move():
            QApplication.sendEvent(bar, QEnterEvent(position, position, global_position))
            QApplication.sendEvent(bar, QMouseEvent(QEvent.Type.MouseMove, position,
                                                   global_position, Qt.MouseButton.NoButton,
                                                   Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        animation = next(item for item in bar.findChildren(QPropertyAnimation)
                         if bytes(item.propertyName()) == b"tabHover")
        enter_and_move()
        animation.setCurrentTime(animation.duration())
        self.assertGreater(bar.property("tabHover"), .9)
        QApplication.sendEvent(bar, QEvent(QEvent.Type.Leave))
        animation.setCurrentTime(animation.duration())
        self.assertLess(bar.property("tabHover"), .1)
        enter_and_move()
        animation.setCurrentTime(animation.duration())
        self.assertGreater(bar.property("tabHover"), .9)

    def test_hiding_controls_stops_their_visual_animations(self):
        badge = self.window.badge_vig_alpha
        badge.set_slider_active(True)
        animations = badge.findChildren(QPropertyAnimation)
        self.assertTrue(any(item.state().name == "Running" for item in animations))
        badge.hide()
        self.assertTrue(all(item.state().name == "Stopped" for item in animations))
        self.assertFalse(bool(badge.property("sliderActive")))
        self.window.chk_vignette.setChecked(not self.window.chk_vignette.isChecked())
        self.window.chk_vignette.hide()
        self.assertEqual(self.window.chk_vignette._motion.state().name, "Stopped")


if __name__ == "__main__":
    unittest.main()
