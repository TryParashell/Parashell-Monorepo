import sys
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QTimer, QPointF
from PyQt6.QtGui import QPainter, QColor, QPainterPath, QTransform
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtCore import QByteArray
import math

LOGO_SVG = b"""<svg width="500" height="500" viewBox="0 0 500 500" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M230.37 64.2671C242.517 57.2443 257.483 57.2442 269.63 64.2671L400.37 139.859C412.517 146.882 420 159.864 420 173.91V325.091C420 339.137 412.517 352.118 400.37 359.141L269.63 434.733C257.483 441.756 242.517 441.756 230.37 434.733L173.443 401.816V341.193L230.37 374.108C242.517 381.131 257.483 381.131 269.63 374.108L346.186 329.843C358.333 322.82 365.816 309.841 365.816 295.795V207.267C365.816 193.221 358.333 180.242 346.186 173.219L269.63 128.955C257.483 121.932 242.517 121.932 230.37 128.955L153.813 173.219C141.666 180.242 134.183 193.221 134.183 207.267V379.117L99.63 359.141C87.4834 352.118 80.0002 339.137 80 325.091V173.91C80 159.864 87.4831 146.882 99.63 139.859L230.37 64.2671Z" fill="white"/>
<path d="M230.37 173.596C242.517 166.573 257.483 166.573 269.63 173.596L307.58 195.539C319.727 202.562 327.21 215.542 327.21 229.588V273.473C327.21 287.52 319.727 300.5 307.58 307.523L269.63 329.465C257.483 336.488 242.517 336.488 230.37 329.465L192.417 307.523C180.271 300.5 172.787 287.519 172.787 273.473V229.588C172.787 215.542 180.271 202.562 192.417 195.539L230.37 173.596Z" fill="white"/>
</svg>
"""

def ease_in_out_cubic(t):
    if t < 0.5:
        return 4 * t * t * t
    return 1 - math.pow(-2 * t + 2, 3) / 2

class SpinnerWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Logo")
        self.resize(400, 400)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        self.renderer = QSvgRenderer(QByteArray(LOGO_SVG))

        self.angle = 0.0
        self.spin_progress = 0.0
        self.spinning = False
        self.pause_timer = 0

        self.tick_interval = 16
        self.spin_duration = 1000
        self.pause_duration = 400
        self.spin_ticks = self.spin_duration // self.tick_interval
        self.pause_ticks = self.pause_duration // self.tick_interval
        self.current_tick = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(self.tick_interval)

        self.start_spin()

    def start_spin(self):
        self.spinning = True
        self.current_tick = 0
        self.start_angle = self.angle

    def tick(self):
        if self.spinning:
            self.current_tick += 1
            t = min(self.current_tick / self.spin_ticks, 1.0)
            eased = ease_in_out_cubic(t)
            self.angle = eased * 360.0
            self.update()
            if t >= 1.0:
                self.angle = 0.0
                self.spinning = False
                self.current_tick = 0
        else:
            self.current_tick += 1
            if self.current_tick >= self.pause_ticks:
                self.start_spin()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#191919"))

        size = 200
        x = (self.width() - size) / 2
        y = (self.height() - size) / 2
        cx = self.width() / 2
        cy = self.height() / 2

        painter.setOpacity(0.10)
        painter.translate(cx, cy)
        painter.rotate(self.angle)
        painter.translate(-size / 2, -size / 2)

        from PyQt6.QtCore import QRectF
        self.renderer.render(painter, QRectF(0, 0, size, size))

        painter.end()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = SpinnerWidget()
    w.show()
    sys.exit(app.exec())