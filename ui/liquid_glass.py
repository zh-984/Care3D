"""Presentation-only liquid glass materials and native Qt interaction primitives.

Backdrop blur is cached separately from foreground controls. Press feedback only
transforms the painter, so hit targets, widget geometry and business signals stay
unchanged. All moving highlights stop or settle when their owner is hidden.
"""
from PyQt6.QtCore import (Qt, QObject, QEvent, QPoint, QPointF, QRectF, QSize,
                         QTimer, QEasingCurve, QPropertyAnimation, pyqtProperty)
from PyQt6.QtGui import (QColor, QPainter, QPainterPath, QPen, QLinearGradient,
                        QRadialGradient, QPixmap, QPalette, QRegion, QWheelEvent)
from PyQt6.QtWidgets import (QWidget, QFrame, QPushButton, QTabBar, QTabWidget, QToolButton, QSlider,
                            QAbstractSpinBox, QComboBox, QAbstractScrollArea, QApplication,
                            QStyle, QStyleOptionButton, QStyleOptionTab,
                            QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene)

BACKGROUND = "#0D1018"
SURFACE = "#1E2330"
CONTROL = "#2A3140"
ACCENT = "#32E4F4"
ACCENT_BLUE = "#718BFF"
TEXT, BODY, MUTED = "#F3F6FC", "#D8DEEA", "#929DAF"

# Color follows the type of control, not the current parameter value.
TONES = {
    "cyan": ("#32E4F4", "#718BFF"),
    "violet": ("#B48AFF", "#809AFF"),
    "gold": ("#FFC266", "#F58F95"),
    "jade": ("#42E4B7", "#46D4E8"),
    "rose": ("#FF8DBA", "#B195FF"),
}
TAB_TONES = ("cyan", "violet", "jade", "gold", "cyan", "rose")


def widget_accents(widget):
    return TONES.get(widget.property("visualTone"), TONES["cyan"])

MATERIALS = {
    "panel": ((33,39,53,204), (24,29,41,225)),
    "rail": ((17,23,35,180), (17,21,31,195)),
    "control": ((45,53,69,185), (32,40,55,195)),
    "field": ((13,18,28,175), (20,26,39,175)),
    "selection": ((57,71,96,205), (35,46,69,205)),
    "navigation": ((29,44,62,190), (24,35,52,185)),
}


def accent_gradient(rect, alpha=255, colors=None):
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    left, right = (QColor(color) for color in (colors or TONES["cyan"]))
    left.setAlpha(alpha)
    right.setAlpha(alpha)
    gradient.setColorAt(0, left)
    gradient.setColorAt(1, right)
    return gradient


def paint_canvas(painter, rect):
    """Broad, off-canvas light fields instead of discrete decorative objects."""
    painter.fillRect(rect, QColor(BACKGROUND))
    for x, y, radius, rgb, opacity in ((-.16, -.18, 1.10, (58,171,208), 20),
                                      (1.06, .20, 1.10, (135,94,212), 18),
                                      (.74, 1.24, 1.05, (179,127,86), 10)):
        gradient = QRadialGradient(QPointF(rect.width()*x, rect.height()*y),
                                   max(rect.width(), rect.height())*radius)
        gradient.setColorAt(0, QColor(*rgb, opacity))
        gradient.setColorAt(.65, QColor(*rgb, opacity//3))
        gradient.setColorAt(1, QColor(*rgb, 0))
        painter.fillRect(rect, gradient)


def paint_glass(painter, rect, radius=14, hover=0.0, press=0.0, selected=False,
                strong=False, frosted=False, material="control", accents=None):
    """Separate soft panels, recessed fields and silver selection surfaces."""
    if rect.isEmpty():
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    shape = QPainterPath()
    shape.addRoundedRect(rect, radius, radius)
    fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    lift = int(8*hover + 4*max(0,press))
    top, bottom = MATERIALS[material]
    fill.setColorAt(0, QColor(*(value+lift for value in top[:3]), top[3]))
    fill.setColorAt(1, QColor(*(value+lift for value in bottom[:3]), bottom[3]))
    painter.fillPath(shape, fill)
    colors = accents or TONES["cyan"]
    if selected:
        painter.fillPath(shape, accent_gradient(rect, int(30+hover*12), colors))
    painter.save()
    painter.setClipPath(shape,Qt.ClipOperation.IntersectClip)
    # Diffuse reflections stay broad; no repeated bevel or tiled surface noise.
    gloss = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gloss.setColorAt(0, QColor(241,248,255,(5 if frosted else 3)+int(4*hover)))
    gloss.setColorAt(.55, QColor(255,255,255,0))
    gloss.setColorAt(1, QColor(255,255,255,0))
    painter.fillRect(rect, gloss)
    if material in ("panel", "selection", "navigation"):
        # Broad colored reflections retain dark values and a clear reading area.
        reflection = QLinearGradient(rect.topLeft(),rect.bottomRight())
        left, right = QColor(colors[0]), QColor(colors[1])
        left.setAlpha(22 if material == "panel" else 12)
        right.setAlpha(18 if material == "panel" else 10)
        reflection.setColorAt(0,left)
        reflection.setColorAt(.55,QColor(0,0,0,0))
        reflection.setColorAt(1,right)
        painter.fillRect(rect,reflection)
    painter.restore()
    edge = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    edge.setColorAt(0, QColor(236,244,248,int((30 if strong else 23)+20*hover+28*max(0,press))))
    edge.setColorAt(.35, QColor(215,228,236,int(15+10*hover)))
    edge.setColorAt(1, QColor(255,255,255,8))
    painter.setPen(QPen(edge, 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(rect, radius, radius)
    if selected:
        painter.setPen(QPen(accent_gradient(rect,65,colors),1))
        painter.drawRoundedRect(rect,radius,radius)
    if press > .01:
        painter.setPen(QPen(accent_gradient(rect, int(min(1,press)*150),colors),1))
        painter.drawRoundedRect(rect,radius,radius)
    painter.restore()


class GlassCanvas(QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._glass_backdrop = None
        self._glass_backdrop_size = QSize()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_canvas(painter,QRectF(self.rect()))

    def glass_backdrop(self):
        size = self.size()
        if self._glass_backdrop is None or self._glass_backdrop_size != size:
            # Blur only a low-frequency backing image, never labels or controls.
            source = QPixmap(size)
            source.fill(QColor(BACKGROUND))
            painter = QPainter(source)
            paint_canvas(painter,QRectF(source.rect()))
            painter.end()
            scene = QGraphicsScene()
            item = QGraphicsPixmapItem(source)
            effect = QGraphicsBlurEffect()
            effect.setBlurRadius(22)
            effect.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
            item.setGraphicsEffect(effect)
            scene.addItem(item)
            blurred = QPixmap(size)
            blurred.fill(QColor(BACKGROUND))
            painter = QPainter(blurred)
            scene.render(painter,QRectF(blurred.rect()),QRectF(source.rect()))
            painter.end()
            self._glass_backdrop = blurred
            self._glass_backdrop_size = size
        return self._glass_backdrop


class GlassFrame(QFrame):
    def paintEvent(self, event):
        is_glass = (self.objectName() in ("headerPanel","footerPanel") or
                    self.property("class") == "compact_card")
        if not is_glass:
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        path = QPainterPath()
        path.addRoundedRect(rect,14,14)
        painter.save()
        painter.setClipPath(path)
        window = self.window()
        if isinstance(window, GlassCanvas):
            offset = self.mapTo(window,QPoint(0,0))
            painter.drawPixmap(-offset,window.glass_backdrop())
        painter.restore()
        colors=widget_accents(self)
        paint_glass(painter,rect,14,frosted=True,material="panel",accents=colors)
        # Only the upper arc catches the stronger refraction color.
        painter.save()
        painter.setClipRect(QRectF(rect.left(),rect.top(),rect.width(),14))
        painter.setPen(QPen(accent_gradient(rect,72,colors),1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect,14,14)
        painter.restore()


class GlassButton(QPushButton):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setProperty("liquidPainted",True)
        self._light_position=QPointF(.5,.5)
        self.setMouseTracking(True)
        self._press = self._hover = 0.0
        self._press_animation = QPropertyAnimation(self,b"glassPress",self)
        self._hover_animation = QPropertyAnimation(self,b"glassHover",self)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pressed.connect(lambda: self._animate(self._press_animation,1.0,85))
        self.released.connect(lambda: self._animate(self._press_animation,0.0,320,True))

    @pyqtProperty(float)
    def glassPress(self):
        return self._press

    @glassPress.setter
    def glassPress(self,value):
        self._press = value
        self.update()

    @pyqtProperty(float)
    def glassHover(self):
        return self._hover

    @glassHover.setter
    def glassHover(self,value):
        self._hover = value
        self.update()

    def _animate(self,animation,value,duration,spring=False):
        animation.stop()
        animation.setDuration(duration)
        animation.setStartValue(self.property(bytes(animation.propertyName()).decode()))
        animation.setEndValue(value)
        animation.setEasingCurve(QEasingCurve.Type.OutBack if spring else QEasingCurve.Type.OutCubic)
        animation.start()

    def enterEvent(self,event):
        self._animate(self._hover_animation,1.0,170)
        super().enterEvent(event)

    def leaveEvent(self,event):
        self._animate(self._hover_animation,0.0,200)
        super().leaveEvent(event)

    def mouseMoveEvent(self,event):
        self._light_position=QPointF(event.position().x()/max(1,self.width()),
                                    event.position().y()/max(1,self.height()))
        self.update()
        super().mouseMoveEvent(event)

    def hideEvent(self,event):
        self._press_animation.stop()
        self._hover_animation.stop()
        self._press = self._hover = 0.0
        super().hideEvent(event)

    def paintEvent(self,event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QRectF(self.rect()).center()
        painter.translate(center.x(),center.y()+max(0,self._press))
        scale = 1.0-.035*self._press
        painter.scale(scale,scale)
        painter.translate(-center.x(),-center.y())
        rect = QRectF(self.rect()).adjusted(1.0,1.0,-1.0,-1.0)
        is_profile = self.property("role") == "profile"
        is_power = self.objectName() == "powerButton"
        running = is_power and self.property("state") == "running"
        colors=widget_accents(self)
        if not is_profile or self._hover > .001 or self._press > .001:
            paint_glass(painter,rect,rect.height()/2 if is_power else 8,
                        self._hover,self._press,selected=running,strong=is_power,accents=colors)
        if is_power:
            path = QPainterPath()
            path.addRoundedRect(rect,rect.height()/2,rect.height()/2)
            painter.fillPath(path,accent_gradient(rect,(27 if running else 17)+int(12*self._hover),colors))
            painter.setPen(QPen(accent_gradient(rect,75,colors),1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect,rect.height()/2,rect.height()/2)
        if self._hover > .01:
            painter.save()
            clip=QPainterPath()
            clip.addRoundedRect(rect,rect.height()/2 if is_power else 8,rect.height()/2 if is_power else 8)
            painter.setClipPath(clip,Qt.ClipOperation.IntersectClip)
            light=QRadialGradient(QPointF(self.width()*self._light_position.x(),
                                         self.height()*self._light_position.y()),self.width()*.7)
            shine=QColor(colors[0])
            shine.setAlpha(int(24*self._hover))
            light.setColorAt(0,shine)
            light.setColorAt(1,QColor(0,0,0,0))
            painter.fillRect(rect,light)
            painter.restore()
        if is_profile:
            marker=QRectF(rect.left()+8,rect.center().y()-4,2,8)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(accent_gradient(marker,190 if self.isChecked() else 80,colors))
            painter.drawRoundedRect(marker,1,1)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        label_color = TEXT if self.isEnabled() else MUTED
        if self.objectName() == "btn_danger" and self.isEnabled():
            label_color = "#FDA4AF"
        if is_profile and not self.isChecked() and self._hover < .1:
            label_color = "#A3ABB6"
        option.palette.setColor(QPalette.ColorRole.ButtonText,QColor(label_color))
        self.style().drawControl(QStyle.ControlElement.CE_PushButtonLabel,option,painter,self)
        if self.hasFocus() and self.isEnabled():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(160,216,204,105),1))
            radius = rect.height()/2-2 if is_power else (10 if is_profile else 7)
            painter.drawRoundedRect(rect.adjusted(2,2,-2,-2),radius,radius)


class LiquidIndicator(QObject):
    def __init__(self,owner,material="selection"):
        super().__init__(owner)
        self.owner = owner
        self.material = material
        self.accents = TONES["cyan"]
        self._rect = QRectF()
        self.target_rect = QRectF()
        self.animation = QPropertyAnimation(self,b"liquidRect",self)
        self.animation.setDuration(380)
        self.animation.setEasingCurve(QEasingCurve.Type.OutBack)

    @pyqtProperty(QRectF)
    def liquidRect(self):
        return QRectF(self._rect)

    @liquidRect.setter
    def liquidRect(self,value):
        self._rect = QRectF(value)
        self.owner.update()

    def move_to(self,rect,animated=True):
        rect = QRectF(rect)
        if rect == self.target_rect and not self._rect.isEmpty():
            return
        self.target_rect = rect
        self.animation.stop()
        if not animated or self._rect.isEmpty() or not self.owner.isVisible():
            self.liquidRect = rect
            return
        self.animation.setStartValue(self._rect)
        self.animation.setEndValue(rect)
        self.animation.start()

    def settle(self):
        self.animation.stop()
        self.liquidRect = self.target_rect

    def paint(self,painter):
        rect = self.liquidRect
        if not rect.isEmpty():
            paint_glass(painter,rect,9,selected=True,strong=True,material=self.material,accents=self.accents)
            if self.material == "navigation":
                line = QRectF(rect.left()+14,rect.bottom()-1.5,max(0,rect.width()-28),1)
                painter.fillRect(line,accent_gradient(line,190,self.accents))


class LiquidTabBar(QTabBar):
    def __init__(self,*args):
        super().__init__(*args)
        self.indicator = LiquidIndicator(self,"navigation")
        self._hover_index = self._pressed_index = -1
        self._hover_amount = 0.0
        self._press_amount = 0.0
        self._hover_animation = QPropertyAnimation(self,b"tabHover",self)
        self._press_animation = QPropertyAnimation(self,b"tabPress",self)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.currentChanged.connect(lambda: self._align(True))

    @pyqtProperty(float)
    def tabHover(self):
        return self._hover_amount

    @tabHover.setter
    def tabHover(self,value):
        self._hover_amount=value
        self.update()

    @pyqtProperty(float)
    def tabPress(self):
        return self._press_amount

    @tabPress.setter
    def tabPress(self,value):
        self._press_amount=value
        self.update()

    def _animate(self,animation,value,spring=False):
        animation.stop()
        animation.setStartValue(self.property(bytes(animation.propertyName()).decode()))
        animation.setEndValue(value)
        animation.setDuration(300 if spring else 130)
        animation.setEasingCurve(QEasingCurve.Type.OutBack if spring else QEasingCurve.Type.OutCubic)
        animation.start()

    def _align(self,animated=False):
        if self.currentIndex() >= 0:
            self.indicator.accents=TONES[TAB_TONES[self.currentIndex()%len(TAB_TONES)]]
            self.indicator.move_to(QRectF(self.tabRect(self.currentIndex())).adjusted(.5,4,-3.5,-6),animated)

    def tabInserted(self,index):
        super().tabInserted(index)
        self._align()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self._align()

    def tabLayoutChange(self):
        super().tabLayoutChange()
        if hasattr(self,"indicator"):
            self._align(self.indicator.animation.state() == QPropertyAnimation.State.Running)

    def showEvent(self,event):
        super().showEvent(event)
        self._align()

    def hideEvent(self,event):
        self.indicator.settle()
        self._hover_animation.stop()
        self._press_animation.stop()
        self._hover_amount = self._press_amount = 0
        super().hideEvent(event)

    def mouseMoveEvent(self,event):
        index=self.tabAt(event.position().toPoint())
        if index != self._hover_index:
            self._hover_index=index
            self._hover_amount=0
            self._animate(self._hover_animation,1.0)
        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        self._animate(self._hover_animation,0.0)
        super().leaveEvent(event)

    def enterEvent(self,event):
        self._hover_index=-1
        super().enterEvent(event)

    def mousePressEvent(self,event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed_index=self.tabAt(event.position().toPoint())
            self._animate(self._press_animation,1.0)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        self._animate(self._press_animation,0.0,True)

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        visible_region=QRegion(self.rect())
        for button in self.findChildren(QToolButton):
            if button.isVisible():
                visible_region=visible_region.subtracted(QRegion(button.geometry()))
        painter.setClipRegion(visible_region)
        self.indicator.paint(painter)
        for index in range(self.count()):
            colors=TONES[TAB_TONES[index%len(TAB_TONES)]]
            option=QStyleOptionTab()
            self.initStyleOption(option,index)
            painter.save()
            amount=self._press_amount if index == self._pressed_index else 0
            center=QRectF(option.rect).center()
            painter.translate(center.x(),center.y()+max(0,amount))
            painter.scale(1-.025*amount,1-.025*amount)
            painter.translate(-center.x(),-center.y())
            if index == self._hover_index and index != self.currentIndex():
                paint_glass(painter,QRectF(option.rect).adjusted(.5,4,-3.5,-6),10,
                            self._hover_amount,amount,accents=colors)
            elif amount > .01:
                paint_glass(painter,QRectF(option.rect).adjusted(.5,4,-3.5,-6),10,press=amount,selected=True,accents=colors)
            option.palette.setColor(QPalette.ColorRole.WindowText,QColor(TEXT if index == self.currentIndex() else "#A3ABB6"))
            self.style().drawControl(QStyle.ControlElement.CE_TabBarTabLabel,option,painter,self)
            painter.restore()


class LiquidTabWidget(QTabWidget):
    def __init__(self,*args):
        super().__init__(*args)
        self.setTabBar(LiquidTabBar(self))


class _SegmentSurface(QWidget):
    def __init__(self,parent,indicator):
        super().__init__(parent)
        self.indicator=indicator
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lower()

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_glass(painter,QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),11,material="rail")
        self.indicator.paint(painter)


class ParameterWheelFilter(QObject):
    """Keep wheel gestures for page scrolling, including native numeric dialogs."""
    def __init__(self, window):
        super().__init__(window)
        self.window=window
        self._active=True

    def detach(self, *unused):
        if self._active:
            self._active=False
            app=QApplication.instance()
            if app is not None:
                app.removeEventFilter(self)

    def eventFilter(self, obj, event):
        if not self._active or event.type() != QEvent.Type.Wheel or not isinstance(obj,QWidget):
            return False
        if not isinstance(obj,(QSlider,QAbstractSpinBox,QComboBox)) and obj.objectName() != "valueBadge":
            return False
        current=obj
        scroll=None
        # Dialogs are separate windows, but still belong to this settings panel.
        while current is not None and current is not self.window:
            if scroll is None and isinstance(current,QAbstractScrollArea):
                scroll=current
            current=current.parentWidget()
        if current is not self.window:
            return False
        if scroll is not None:
            viewport=scroll.viewport()
            position=QPointF(viewport.mapFromGlobal(event.globalPosition().toPoint()))
            forwarded=QWheelEvent(position,event.globalPosition(),event.pixelDelta(),
                                  event.angleDelta(),event.buttons(),event.modifiers(),
                                  event.phase(),event.inverted())
            QApplication.sendEvent(viewport,forwarded)
        event.accept()
        return True


class LiquidTheme(QObject):
    """Attach the segmented highlight without changing the existing layout tree."""
    def __init__(self,window):
        super().__init__(window)
        self.window=window
        self._wheel_guard=ParameterWheelFilter(window)
        app=QApplication.instance()
        app.installEventFilter(self._wheel_guard)
        app.aboutToQuit.connect(self._wheel_guard.detach)
        window.destroyed.connect(self._wheel_guard.detach)
        self.buttons=(window.btn_pre_custom,window.btn_pre_pubg,window.btn_pre_light,window.btn_pre_heavy)
        self._apply_tones()
        self.base=self.buttons[0].parentWidget()
        self.segment=LiquidIndicator(self.base)
        self.surface=_SegmentSurface(self.base,self.segment)
        self.segment.owner=self.surface
        self.base.installEventFilter(self)
        for button in self.buttons:
            button.toggled.connect(lambda checked: self._align_segment(True))
            button.installEventFilter(self)
        self._align_segment(False)

    def _apply_tones(self):
        from ui.product_icons import icon
        names=("vignette","anchors","columns","reticle","settings","extensions")
        for index,tone in enumerate(TAB_TONES):
            page=self.window.tabs.widget(index)
            self.window.tabs.setTabIcon(index,icon(names[index],TONES[tone][0]))
            for widget in page.findChildren(QWidget):
                if isinstance(widget,QSlider) or widget.property("class") == "compact_card":
                    widget.setProperty("visualTone",tone)
                if isinstance(widget,QSlider) and getattr(widget,"badge",None) is not None:
                    widget.badge.setProperty("visualTone",tone)
        for name,tone in (("slider_vig_sens","violet"),("slider_vig_thresh","gold"),
                          ("slider_vig_decay","violet"),("slider_mouse_gain","violet")):
            slider=getattr(self.window,name)
            slider.setProperty("visualTone",tone)
            slider.badge.setProperty("visualTone",tone)
        for button,tone in zip(self.buttons,("cyan","violet","jade","gold")):
            button.setProperty("visualTone",tone)
        for widget in self.window.findChildren(QWidget):
            if widget.property("visualTone"):
                widget.style().unpolish(widget)
                widget.style().polish(widget)

    def _align_segment(self,animated=False):
        self.surface.setGeometry(self.base.rect())
        self.surface.lower()
        button=next((button for button in self.buttons if button.isChecked()),None)
        if button is not None:
            self.segment.accents=widget_accents(button)
            self.segment.move_to(QRectF(button.geometry()).adjusted(.5,.5,-.5,-.5),animated)

    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Move,QEvent.Type.Show):
            self._align_segment(False)
        elif event.type() == QEvent.Type.Hide and obj is self.base:
            self.segment.settle()
        return False
