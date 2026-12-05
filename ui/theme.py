"""Visual tokens, native widget painting and interaction-only animations.

Settings and business signals stay in the control panel. All dimensions are
logical pixels: Qt performs monitor DPI scaling exactly once.
"""
from PyQt6.QtCore import (Qt, QRect, QRectF, QPointF, QEasingCurve, QVariantAnimation,
                          QPropertyAnimation, pyqtProperty)
from PyQt6.QtGui import QColor, QPainter, QPalette, QPen, QRadialGradient, QPainterPath
from PyQt6.QtWidgets import (QCheckBox, QLabel, QPushButton, QSlider, QComboBox,
                            QStyle, QStyleOptionButton, QStyleOptionSlider, QGraphicsDropShadowEffect)

from ui.liquid_glass import (BACKGROUND, SURFACE, CONTROL, ACCENT, ACCENT_BLUE, TEXT, MUTED, BODY,
                             GlassCanvas, GlassFrame, GlassButton, LiquidTabWidget, LiquidTheme,
                             paint_glass, accent_gradient, widget_accents)


def apply_dark_palette(widget):
    palette = widget.palette()
    colors = {"Window": BACKGROUND, "WindowText": BODY, "Base": SURFACE,
              "AlternateBase": CONTROL, "Text": BODY, "Button": CONTROL,
              "ButtonText": BODY, "Highlight": ACCENT, "HighlightedText": TEXT,
              "Light": "#3C4653", "Midlight": "#303844", "Mid": "#262B36",
              "Dark": BACKGROUND, "Shadow": "#090B0F", "PlaceholderText": MUTED}
    for role, color in colors.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    for role in ("WindowText", "Text", "ButtonText", "PlaceholderText"):
        palette.setColor(QPalette.ColorGroup.Disabled, getattr(QPalette.ColorRole, role), QColor(MUTED))
    widget.setPalette(palette)


def set_role(widget, role):
    widget.setProperty("role", role)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def swatch_style(color):
    return f"background-color: {color}; border-radius: 4px; border: 1px solid rgba(255,255,255,0.24);"


def paint_preview_background(painter, rect):
    painter.fillRect(rect, QColor(BACKGROUND))
    painter.setPen(QPen(QColor("#252A35"), 1))
    for x in range(0, rect.width(), 40):
        painter.drawLine(x, 0, x, rect.height())
    for y in range(0, rect.height(), 40):
        painter.drawLine(0, y, rect.width(), y)


class MarkedCheckBox(QCheckBox):
    """Preserve native checkbox semantics with a smoothly animated toggle."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._position = float(self.isChecked())
        self._motion = QVariantAnimation(self)
        self._motion.setDuration(150)
        self._motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._motion.valueChanged.connect(self._move_thumb)
        self.toggled.connect(self._animate)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _move_thumb(self, value):
        self._position = value
        self.update()

    def _animate(self, checked):
        self._motion.stop()
        if not self.isVisible():
            self._move_thumb(float(checked))
            return
        self._motion.setStartValue(self._position)
        self._motion.setEndValue(float(checked))
        self._motion.start()

    def hideEvent(self, event):
        self._motion.stop()
        self._position = float(self.isChecked())
        super().hideEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        rect = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors=widget_accents(self)
        painter.setPen(QPen(QColor(colors[0] if self.isChecked() and self.isEnabled() else "#4C5660"), 1))
        painter.setBrush(accent_gradient(QRectF(rect), 190, colors) if self.isChecked() and self.isEnabled()
                         else QColor("#343B42"))
        painter.drawRoundedRect(QRectF(rect).adjusted(.5, .5, -.5, -.5), rect.height()/2, rect.height()/2)
        diameter = rect.height() - 6
        x = rect.x() + 3 + self._position * (rect.width() - diameter - 6)
        painter.setPen(Qt.PenStyle.NoPen)
        pearl = QRadialGradient(QPointF(x+diameter*.35, rect.y()+diameter*.35), diameter)
        pearl.setColorAt(0, QColor("#FFFFFF"))
        pearl.setColorAt(1, QColor("#D2D9DC" if self.isEnabled() else MUTED))
        painter.setBrush(pearl)
        painter.drawEllipse(QRectF(x, rect.y()+3, diameter, diameter))


class NoWheelSlider(QSlider):
    """Native slider input with a glass tube and an illuminated pearl thumb."""
    def __init__(self, *args):
        super().__init__(*args)
        self._hover_glow = self._interaction_amount = 0.0
        self.badge = None
        self._hover_motion = QPropertyAnimation(self, b"interactionAmount", self)
        self._hover_motion.setDuration(180)
        self._hover_motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.sliderPressed.connect(self._drag_started)
        self.sliderReleased.connect(self._drag_finished)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    @pyqtProperty(float)
    def interactionAmount(self):
        return self._interaction_amount

    @interactionAmount.setter
    def interactionAmount(self, value):
        self._interaction_amount = value
        self._hover_glow = value
        self.update()

    def _animate_glow(self, target):
        self._hover_motion.stop()
        self._hover_motion.setStartValue(self._interaction_amount)
        self._hover_motion.setEndValue(target)
        self._hover_motion.start()

    def _drag_started(self):
        self._animate_glow(1.0)
        if self.badge is not None:
            self.badge.set_slider_active(True)

    def _drag_finished(self):
        self._animate_glow(.55 if self.underMouse() else 0.0)
        if self.badge is not None:
            self.badge.set_slider_active(False)

    def enterEvent(self, event):
        super().enterEvent(event)
        self._animate_glow(.65)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if not self.isSliderDown():
            self._animate_glow(0.0)

    def hideEvent(self, event):
        self._hover_motion.stop()
        self._interaction_amount = self._hover_glow = 0.0
        if self.badge is not None:
            self.badge.set_slider_active(False)
        super().hideEvent(event)

    def paintEvent(self, event):
        if self.orientation() != Qt.Orientation.Horizontal:
            super().paintEvent(event)
            return
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option,
                                             QStyle.SubControl.SC_SliderHandle, self)
        groove = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option,
                                             QStyle.SubControl.SC_SliderGroove, self)
        center = QPointF(handle.center())
        colors=widget_accents(self)
        track = QRectF(groove.left()+6, center.y()-1.5, max(0, groove.width()-12), 3)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(214,224,232,28))
        painter.drawRoundedRect(track,2,2)
        fill = QRectF(track.left(),track.top(),max(0,center.x()-track.left()),track.height())
        if option.upsideDown:
            fill = QRectF(center.x(),track.top(),max(0,track.right()-center.x()),track.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent_gradient(track,244,colors) if self.isEnabled() else QColor("#505962"))
        painter.drawRoundedRect(fill,2,2)
        if self._interaction_amount > .01 and self.isEnabled():
            halo = QRadialGradient(center,13)
            glow=QColor(colors[0])
            glow.setAlpha(int(48*self._interaction_amount))
            halo.setColorAt(0,QColor(0,0,0,0))
            halo.setColorAt(.55,glow)
            halo.setColorAt(1,QColor(0,0,0,0))
            painter.setBrush(halo)
            painter.drawEllipse(center,13,13)
            glow.setAlpha(int(90*self._interaction_amount))
            painter.setPen(QPen(glow,1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            radius=9+2*self._interaction_amount
            painter.drawEllipse(center,radius,radius)
        radius=6.0+.8*self._interaction_amount
        pearl = QRadialGradient(center-QPointF(2,2),radius*2)
        pearl.setColorAt(0,QColor("#FFFFFF" if self.isEnabled() else "#8996A6"))
        pearl.setColorAt(.48,QColor("#F1F4F5" if self.isEnabled() else "#64748B"))
        pearl.setColorAt(1,QColor("#C5CDD2" if self.isEnabled() else "#505962"))
        painter.setPen(QPen(QColor(235,242,244,190),1))
        painter.setBrush(pearl)
        painter.drawEllipse(center,radius,radius)
        painter.setPen(QPen(QColor(255,255,255,120),1))
        painter.drawArc(QRectF(center.x()-4,center.y()-4,8,8),35*16,110*16)

    def wheelEvent(self, event):
        event.ignore()


class NoWheelComboBox(QComboBox):
    def wheelEvent(self, event):
        event.ignore()


class EditableValueLabel(QLabel):
    def __init__(self, text, editor, slider=None):
        super().__init__(text)
        self.editor, self.slider = editor, slider
        self._interaction_amount = 0.0
        self._glow_animation = QPropertyAnimation(self, b"interactionAmount", self)
        self._glow_animation.setDuration(190)
        self._glow_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        if slider is not None:
            slider.badge = self
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    @pyqtProperty(float)
    def interactionAmount(self):
        return self._interaction_amount

    @interactionAmount.setter
    def interactionAmount(self, value):
        self._interaction_amount = value
        self.update()

    def set_slider_active(self, active):
        self.setProperty("sliderActive", active)
        self._animate_glow(1.0 if active else (.25 if self.underMouse() else 0.0))

    def _animate_glow(self, amount):
        self._glow_animation.stop()
        self._glow_animation.setStartValue(self._interaction_amount)
        self._glow_animation.setEndValue(amount)
        self._glow_animation.start()

    def enterEvent(self, event):
        self._animate_glow(1.0 if self.property("sliderActive") else .25)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_glow(1.0 if self.property("sliderActive") else 0.0)
        super().leaveEvent(event)

    def hideEvent(self, event):
        self._glow_animation.stop()
        self._interaction_amount = 0.0
        self.setProperty("sliderActive", False)
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        colors=widget_accents(self)
        paint_glass(painter,rect,7,hover=.25 if self.underMouse() else 0,
                    selected=self._interaction_amount > .01,material="field",accents=colors)
        outline=QColor(colors[0])
        outline.setAlpha(25+int(125*self._interaction_amount))
        painter.setPen(QPen(outline,1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect,7,7)
        if self._interaction_amount > .01:
            painter.setPen(QPen(accent_gradient(rect,int(180*self._interaction_amount),colors),1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect,7,7)
        painter.end()
        super().paintEvent(event)

    def wheelEvent(self, event):
        event.ignore()

    def mouseDoubleClickEvent(self, event):
        self.editor()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.editor()
        else:
            super().keyPressEvent(event)


class BrandLabel(QLabel):
    def __init__(self):
        super().__init__("Care3D")
        from ui.product_icons import app_icon
        self.setContentsMargins(35, 0, 0, 0)
        self.setFixedWidth(145)
        self.setAccessibleName("Care3D")
        self._mark = app_icon().pixmap(128, 128)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        size = min(26, self.height()-2)
        painter.drawPixmap(QRect(2, (self.height()-size)//2, size, size), self._mark)


class PowerButton(GlassButton):
    """Animate the status light only while this panel is visible and running."""
    def __init__(self, *args):
        super().__init__(*args)
        self._pulse = QVariantAnimation(self)
        self._pulse.setDuration(2400)
        self._pulse.setStartValue(0.0)
        self._pulse.setKeyValueAt(.5, 1.0)
        self._pulse.setEndValue(0.0)
        self._pulse.setLoopCount(-1)
        self._pulse.valueChanged.connect(self._breathe)
        self._glow = QGraphicsDropShadowEffect(self)
        self._glow.setOffset(0, 0)
        self._glow.setBlurRadius(14)
        self.setGraphicsEffect(self._glow)
        self._phase = 0.0

    def _breathe(self, value):
        self._phase = value
        color = QColor(widget_accents(self)[0])
        color.setAlpha(int(9+15*value))
        self._glow.setColor(color)
        self.update()

    def sync_state(self):
        running = self.property("state") == "running"
        self.setProperty("visualTone","jade" if running else "gold")
        self._glow.setEnabled(running)
        if self.isVisible():
            if self._pulse.state() != QVariantAnimation.State.Running:
                self._pulse.start()
        else:
            self._pulse.stop()
            self._phase = 0

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_state()

    def hideEvent(self, event):
        self._pulse.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        running = self.property("state") == "running"
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QRectF(self.rect()).center()
        painter.translate(center.x(), center.y()+max(0,self.glassPress))
        painter.scale(1-.035*self.glassPress,1-.035*self.glassPress)
        painter.translate(-center.x(),-center.y())
        color = QColor(widget_accents(self)[0])
        painter.setPen(Qt.PenStyle.NoPen)
        if self.isVisible():
            halo = QColor(color)
            halo.setAlpha(int(15+12*self._phase))
            painter.setBrush(halo)
            painter.drawEllipse(QRectF(11,self.height()/2-7,14,14))
        painter.setBrush(color)
        painter.drawEllipse(QRectF(15,self.height()/2-3,6,6))


# QSS establishes geometry and native text rendering; glass surfaces are painted.
STYLESHEET = """
QWidget { background: transparent; color: #D8DEEA; font-family: 'Segoe UI', 'Microsoft YaHei UI', sans-serif; font-size: 12px; }
QWidget#care3dSettings { background: transparent; }
QDialog { background: #15181D; }
QLabel { background: transparent; border: none; }
QLabel#brandWordmark { color: #F3F6FC; font-size: 22px; font-weight: 700; }
QLabel#productBadge { color: #AEBBD0; font-size: 11px; }
QLabel#headerDescription { color: #929DAF; font-size: 11px; }
QFrame#headerPanel, QFrame#footerPanel, QFrame.compact_card { background: transparent; border: 1px solid transparent; border-radius: 14px; }
QWidget#presetBase { background: transparent; border: 1px solid transparent; border-radius: 14px; }
QFrame#noticePanel { background: transparent; border: none; }
QLabel#noticeText, QLabel[role="description"] { color: #9DACC3; font-size: 11px; }
QLabel[role="parameter"] { color: #D8DEEA; font-size: 13px; font-weight: 500; }
QFrame[role="separator"] { background: rgba(225,235,240,0.08); }
QFrame[role="swatch"] { border-radius: 4px; border: 1px solid #465471; }
QLabel#valueBadge { background: transparent; border: 1px solid transparent; border-radius: 8px; font-family: 'Consolas', 'JetBrains Mono', monospace; font-size: 12px; padding: 5px 4px; color: #BDEFFF; }
QLabel#valueBadge[visualTone="violet"] { color: #D5BBFF; }
QLabel#valueBadge[visualTone="gold"] { color: #FFCD8B; }
QLabel#valueBadge[visualTone="jade"] { color: #9FF4D6; }
QLabel#valueBadge[visualTone="rose"] { color: #FFC0DA; }
QLabel#valueBadge:disabled { color: #929DAF; }
QLabel#profileStatus { color: #9DACC3; font-size: 11px; }
QLabel#speedValue, QLabel#vignetteStatus { font-family: 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; }
QLabel#runtimeStatus { color: #AEBBD0; font-size: 11px; }
QLabel#statusLight { color: #D2AD75; font-size: 17px; }
QLabel#statusLight[state="running"] { color: #83E1C5; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 3px 0; }
QScrollBar:horizontal { background: transparent; height: 6px; }
QScrollBar::handle { background: rgba(162,191,220,0.35); border-radius: 3px; min-height: 24px; min-width: 24px; }
QScrollBar::handle:hover { background: rgba(181,220,245,0.65); }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QTabWidget::pane { border: none; background: transparent; }
QTabBar::tab { color: #9DACC3; background: transparent; border: 1px solid transparent; border-radius: 10px; padding: 9px 10px; margin: 4px 3px 6px 0; font-size: 13px; font-weight: 500; }
QTabBar::tab:hover { color: #D8DEEA; }
QTabBar::tab:selected { background: transparent; color: #F3F6FC; border: 1px solid transparent; }
QSlider { min-height: 24px; }
QSlider::groove:horizontal { height: 4px; background: transparent; border-radius: 2px; }
QSlider::sub-page:horizontal { background: transparent; }
QSlider::handle:horizontal { background: transparent; border: 2px solid transparent; width: 10px; height: 10px; margin: -5px 0; border-radius: 7px; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:pressed { width: 12px; margin: -6px 0; border-radius: 8px; }
QCheckBox { spacing: 9px; min-height: 26px; font-size: 13px; font-weight: 600; }
QCheckBox::indicator { width: 30px; height: 18px; border: none; background: transparent; }
QCheckBox:disabled { color: #929DAF; }
QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #343F57,stop:1 #252F43); color: #D8DEEA; border: 1px solid rgba(228,236,242,0.11); border-top-color: rgba(239,244,248,0.16); border-radius: 8px; padding: 6px 12px; font-size: 13px; font-weight: 500; }
QToolButton { background: #262F42; color: #D8DEEA; border: 1px solid rgba(223,241,255,0.15); border-radius: 4px; }
QPushButton[liquidPainted="true"] { background: transparent; border-color: transparent; }
QPushButton:hover { color: #F3F6FC; }
QPushButton:focus { border-color: rgba(56,189,248,0.30); }
QPushButton:disabled { color: #929DAF; }
QPushButton[role="profile"] { background: transparent; color: #AEBBD0; border: 1px solid transparent; border-radius: 10px; padding: 8px 6px; }
QPushButton[role="profile"]:checked { background: transparent; color: #F3F6FC; border: 1px solid transparent; border-top: 2px solid transparent; }
QPushButton#powerButton { border-radius: 16px; padding: 7px 12px 7px 32px; font-weight: 600; }
QPushButton#powerButton[state="running"] { color: #D5F2EC; }
QPushButton#powerButton[state="paused"] { color: #D8DEEA; }
QPushButton#btn_danger { color: #FDA4AF; }
QPushButton#retopButton { background: transparent; padding: 4px 8px; font-size: 11px; }
QComboBox, QLineEdit, QKeySequenceEdit, QSpinBox, QDoubleSpinBox, QPlainTextEdit { background: rgba(14,21,34,0.78); color: #D8DEEA; border: 1px solid rgba(223,230,236,0.10); border-top-color: rgba(232,239,244,0.12); border-radius: 6px; padding: 5px 9px; selection-background-color: #365C79; selection-color: #F3F6FC; }
QComboBox:hover, QComboBox:focus, QLineEdit:focus, QKeySequenceEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus { border-color: #718BFF; }
QSpinBox, QDoubleSpinBox { font-family: 'Consolas', monospace; }
QComboBox:disabled, QLineEdit:disabled, QKeySequenceEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QPlainTextEdit:disabled { color: #929DAF; background: rgba(20,27,40,0.55); }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView { background: #20283B; color: #D8DEEA; selection-background-color: #354F69; selection-color: #FFFFFF; border: 1px solid #465471; padding: 4px; }
QListWidget { background: rgba(16,23,37,0.66); border: 1px solid rgba(223,232,240,0.08); border-top-color: rgba(233,241,246,0.12); border-radius: 6px; outline: none; }
QListWidget::item { color: #AEBBD0; padding: 8px 4px; margin: 2px; border-radius: 4px; }
QListWidget::item:selected { color: #D5F2EC; background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(104,220,232,0.13),stop:1 rgba(131,159,255,0.15)); }
QListWidget::item:hover:!selected { background: rgba(216,229,237,0.06); }
QProgressBar { background: rgba(205,219,228,0.12); border: none; border-radius: 2px; text-align: center; font-family: 'Consolas', monospace; color: #D8DEEA; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #32E4F4,stop:1 #718BFF); border-radius: 2px; }
QToolTip { color: #D8DEEA; background: #20283B; border: 1px solid #465471; padding: 6px 9px; }
QMenu { background: #20283B; color: #D8DEEA; border: 1px solid #465471; border-radius: 6px; padding: 4px; }
QMenu::item { padding: 6px 24px; border-radius: 4px; }
QMenu::item:selected { background: #354F69; color: #D5F2EC; }
QMenu::separator { height: 1px; background: #363D46; margin: 4px 8px; }
"""

for _literal, _token in (("#0D1018", BACKGROUND), ("#1E2330", SURFACE),
                         ("#2A3140", CONTROL), ("#32E4F4", ACCENT),
                         ("#718BFF", ACCENT_BLUE), ("#F3F6FC", TEXT),
                         ("#929DAF", MUTED), ("#D8DEEA", BODY)):
    STYLESHEET = STYLESHEET.replace(_literal, _token)
