"""Release defaults, responsive overlay rendering and interactive theme checks."""
from dataclasses import asdict, fields
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QImage, QPainter, QWheelEvent
from PyQt6.QtWidgets import QApplication, QDialog, QSpinBox, QDoubleSpinBox, QComboBox
from core.config import AppConfig, ConfigManager, factory_config, default_profile, profile_values
from core.mouse_tracker import MouseSpeedTracker
from ui.display_metrics import overlay_scale
from ui.overlay_painter import OverlayPainter
from ui.settings_window import SettingsWindow
from core.win_utils import client_geometry

APP = QApplication.instance() or QApplication([])


def render(config, width, height, dpr=1):
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(dpr)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer = OverlayPainter()
    renderer.current_vignette_alpha = config.vignette_idle_alpha
    renderer.paint_layers(painter, width/dpr, height/dpr, config)
    painter.end()
    return image


class ReleaseDefaultsTests(unittest.TestCase):
    def test_fresh_install_and_reset_use_captured_preferences(self):
        expected = factory_config()
        with tempfile.TemporaryDirectory() as tmp:
            manager = ConfigManager(tmp)
            self.assertEqual(asdict(manager.config), asdict(expected))
            self.assertEqual(manager.config.active_profile, "custom")
            self.assertEqual(manager.config.edge_triangles_size, 64)
            self.assertEqual(manager.config.corner_markers_size, 70)
            self.assertEqual(manager.config.reference_columns_width, 9)
            self.assertTrue(manager.config.overlay_visible)
            self.assertEqual(manager.config.vignette_threshold, 243)
            self.assertEqual(manager.config.center_dot_radius, 6)
            self.assertEqual(set(asdict(manager.config)), {f.name for f in fields(AppConfig)})
            manager.config.edge_triangles_size = 12
            manager.save()
            self.assertEqual(ConfigManager(tmp).config.edge_triangles_size, 12)
            manager.reset_current_profile()
            self.assertEqual(profile_values(manager.config), default_profile("custom"))
            manager.config.mouse_gain = 2
            self.assertTrue(manager.reset_to_defaults())
            self.assertEqual(asdict(manager.config), asdict(expected))

    def test_existing_settings_take_precedence_and_load_does_not_rewrite_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"config.json"
            original = asdict(AppConfig(edge_triangles_size=23, active_profile="light"))
            path.write_text(json.dumps(original), encoding="utf-8")
            before = path.read_bytes()
            manager = ConfigManager(tmp)
            self.assertEqual(manager.config.active_profile, "light")
            self.assertEqual(manager.config.edge_triangles_size, 23)
            self.assertEqual(path.read_bytes(), before)


class ResponsiveOverlayTests(unittest.TestCase):
    def test_target_window_matches_edid_monitor_name_with_mixed_dpi(self):
        screen = Mock()
        screen.name.return_value = "Monitor model"
        screen.geometry.return_value = QRect(-2560,0,1707,1067)
        screen.devicePixelRatio.return_value = 1.5
        with patch("core.win_utils.win32gui.GetClientRect", return_value=(0,0,1920,1080)), \
             patch("core.win_utils.win32gui.ClientToScreen", return_value=(-2410,150)), \
             patch("core.win_utils.win32api.MonitorFromWindow", return_value=1), \
             patch("core.win_utils.win32api.GetMonitorInfo", return_value={"Device":"DISPLAY2","Monitor":(-2560,0,0,1600)}):
            self.assertEqual(client_geometry(123,[screen]),QRect(-2460,100,1280,720))

    def test_shapes_scale_uniformly_at_common_resolutions(self):
        cfg = AppConfig(anchors_enabled=False, vignette_enabled=False,
                        edge_triangles_enabled=True, edge_triangles_size=54,
                        reference_columns_enabled=True, reference_columns_width=9,
                        corner_markers_enabled=True, corner_markers_style="filled",
                        corner_markers_size=59, corner_markers_margin=33,
                        center_dot_enabled=True, center_dot_radius=4)
        for width, height in ((1280,720), (1920,1080), (2560,1600), (3840,2160),
                              (3440,1440), (1080,1920)):
            with self.subTest(size=(width,height)):
                image = render(cfg,width,height)
                scale = overlay_scale(width,height)
                margin = round(33*scale)
                size = round(59*scale)
                self.assertGreater(image.pixelColor(margin+size//2,margin+size//2).alpha(),0)
                self.assertEqual(image.pixelColor(margin+size+3,margin+size//2).alpha(),0)
                self.assertGreater(image.pixelColor(width//2,round(20*scale)).alpha(),0)
                self.assertGreater(image.pixelColor(width//8,height//2).alpha(),0)
                self.assertEqual(image.pixelColor(width//8+round(9*scale)+2,height//2).alpha(),0)
                self.assertGreater(image.pixelColor(width//2,height//2).alpha(),0)

    def test_windows_scaling_does_not_double_scale_the_markers(self):
        cfg = factory_config()
        cfg.safe_zones_enabled = False
        reference = render(cfg,1920,1080)
        for dpr in (1.25,1.5,2):
            image = render(cfg,1920,1080,dpr)
            # Same physical output after logical geometry and Qt DPR cancel out.
            before = reference.constBits().asstring(reference.sizeInBytes())
            after = image.constBits().asstring(image.sizeInBytes())
            mean_difference = sum(abs(a-b) for a,b in zip(before, after)) / len(before)
            self.assertLess(mean_difference, 0.1)
            for x,y in ((960,20),(15,15),(50,50),(240,540),(960,540),(1880,1040)):
                self.assertLessEqual(abs(reference.pixelColor(x,y).alpha()-image.pixelColor(x,y).alpha()),2)

    def test_safe_zones_remain_normalized_after_resolution_and_dpi_changes(self):
        cfg = factory_config()
        cfg.safe_zones_enabled = True
        cfg.safe_zones = [dict(x=0,y=0,w=.25,h=.25,label="HUD")]
        for width,height,dpr in ((1280,720,1),(2560,1600,1.5),(3840,2160,2)):
            image=render(cfg,width,height,dpr)
            self.assertEqual(image.pixelColor(round(width*.03),round(height*.03)).alpha(),0)
            self.assertGreater(image.pixelColor(round(width*.875),height//2).alpha(),0)


class ThemeInteractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.manager=ConfigManager(self.tmp.name)
        self.window=SettingsWindow(self.manager,MouseSpeedTracker())
        self.window.show()
        APP.processEvents()

    def tearDown(self):
        self.window.hide()
        self.window.save_timer.stop()
        self.window.deleteLater()
        APP.processEvents()
        self.tmp.cleanup()

    def wheel(self, widget, delta):
        point=QPointF(widget.rect().center())
        global_point=QPointF(widget.mapToGlobal(point.toPoint()))
        event=QWheelEvent(point,global_point,QPoint(),QPoint(0,delta),Qt.MouseButton.NoButton,
                          Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
        QApplication.sendEvent(widget,event)

    def test_badge_and_slider_wheels_never_change_parameters(self):
        slider=self.window.slider_vig_alpha
        start=slider.value()
        before=asdict(self.manager.config)
        for widget in (slider,self.window.badge_vig_alpha):
            for delta in (120,-120,60,60,-240):
                self.wheel(widget,delta)
                self.assertEqual(slider.value(),start)
        self.assertEqual(asdict(self.manager.config),before)
        self.assertFalse(self.window.save_timer.isActive())

    def test_wheel_scrolls_the_page_without_editing_a_slider(self):
        self.window.resize(680,520)
        APP.processEvents()
        scroll=self.window.tabs.widget(0)
        bar=scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(),0)
        bar.setValue(0)
        before=asdict(self.manager.config)
        self.wheel(self.window.slider_vig_alpha,-120)
        APP.processEvents()
        self.assertGreater(bar.value(),0)
        self.assertEqual(asdict(self.manager.config),before)

    def test_optional_and_native_dialog_inputs_ignore_wheel(self):
        dialog=QDialog(self.window)
        for parent in (self.window,dialog):
            for control in (QSpinBox(parent),QDoubleSpinBox(parent)):
                control.setRange(0,100)
                control.setValue(50)
                self.wheel(control,120)
                self.assertEqual(control.value(),50)
            combo=QComboBox(parent)
            combo.addItems(["first","second"])
            combo.setCurrentIndex(1)
            self.wheel(combo,120)
            self.assertEqual(combo.currentIndex(),1)
        dialog.deleteLater()

    def test_wheel_filter_detaches_before_window_or_application_destruction(self):
        control=QSpinBox(self.window)
        control.setRange(0,100)
        control.setValue(50)
        guard=self.window._liquid_theme._wheel_guard
        self.wheel(control,120)
        self.assertEqual(control.value(),50)
        guard.detach()
        guard.detach()
        self.wheel(control,120)
        self.assertEqual(control.value(),51)

    def test_header_and_numeric_badges_fit_at_compact_and_large_font_sizes(self):
        for width,height,scale in ((680,520,100),(840,750,100),(840,750,150),(1100,900,150)):
            self.window.resize(width,height)
            self.manager.config.accessibility_enabled=scale!=100
            self.manager.config.font_scale=scale
            self.window._apply_accessibility()
            APP.processEvents()
            button=self.window.btn_main_power
            self.assertGreater(button.contentsRect().width()-38,button.fontMetrics().horizontalAdvance(button.text()))
            badge=self.window.badge_vig_sens
            self.assertGreater(badge.width()-10,badge.fontMetrics().horizontalAdvance(badge.text()))
            self.assertEqual(self.window.tabs.count(),6)

    def test_visual_state_animation_stops_when_hidden(self):
        self.window.update_power_button_state(True)
        self.assertEqual(self.window.btn_main_power._pulse.state().name,"Running")
        self.window.hide()
        self.assertEqual(self.window.btn_main_power._pulse.state().name,"Stopped")
