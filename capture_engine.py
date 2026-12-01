import sys
import time
import base64
import cv2
import numpy as np
import mss
import win32gui
import win32api
import win32con
import uiautomation as auto
from PyQt6.QtWidgets import QWidget, QApplication, QPushButton, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QRect, QPoint, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QImage, QPixmap, QFont
import ctypes
from ctypes import wintypes


def visible_window_bounds(hwnd):
    """Physical screen bounds of the visible top-level frame, excluding resize margins."""
    hwnd = win32gui.GetAncestor(hwnd, 2) or hwnd  # GA_ROOT, not the owner window
    try:
        get_attribute = ctypes.windll.dwmapi.DwmGetWindowAttribute
        get_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        get_attribute.restype = ctypes.c_long
        rect = wintypes.RECT()
        result = get_attribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
        if result == 0 and rect.right > rect.left and rect.bottom > rect.top:
            return rect.left, rect.top, rect.right, rect.bottom
    except (AttributeError, OSError):
        pass
    return win32gui.GetWindowRect(hwnd)


def bgra_array_to_qimage(img_arr):
    """Convert a BGRA/BGR numpy image array directly to an owned QImage without codec plugins."""
    if img_arr is None or getattr(img_arr, 'size', 0) == 0:
        return None
    if img_arr.ndim != 3 or img_arr.shape[2] not in (3, 4):
        return None
    if img_arr.shape[2] == 3:
        img_arr = cv2.cvtColor(img_arr, cv2.COLOR_BGR2BGRA)
    contig = np.ascontiguousarray(img_arr)
    h, w, c = contig.shape
    return QImage(contig.data, w, h, w * c, QImage.Format.Format_ARGB32).copy()


class CaptureOverlay(QWidget):
    def __init__(self, mode, quality_mode='normal', toolbar_widget=None, preloaded_screen_data=None):
        super().__init__()
        self.mode = mode
        self.quality_mode = quality_mode
        self.result_img = None
        self.result_qimage = None
        self.toolbar_widget = toolbar_widget
        self.switch_request = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)

        if self.mode in ('window', 'unit', 'scroll'):
            self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, True)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        # ── 스크린 데이터 수집 ──────────────────────────────────────────────
        if preloaded_screen_data is not None:
            self.v_left, self.v_top, self.v_width, self.v_height, self.screen_data = preloaded_screen_data
            self.setGeometry(self.v_left, self.v_top, self.v_width, self.v_height)
        else:

            app = QApplication.instance()
            screens = app.screens()

            # 전체 가상 데스크톱 (논리 픽셀)
            v_left   = min(s.geometry().left()   for s in screens)
            v_top    = min(s.geometry().top()    for s in screens)
            v_right  = max(s.geometry().right()  for s in screens)
            v_bottom = max(s.geometry().bottom() for s in screens)

            self.v_left   = v_left
            self.v_top    = v_top
            self.v_width  = v_right  - v_left + 1
            self.v_height = v_bottom - v_top + 1

            self.setGeometry(v_left, v_top, self.v_width, self.v_height)

            self.screen_data = []

            native_monitors = {}
            for handle, _, _ in win32api.EnumDisplayMonitors():
                info = win32api.GetMonitorInfo(handle)
                native_monitors[info['Device']] = info['Monitor']

            with mss.mss() as sct:
                for screen in screens:
                    lr  = screen.geometry()   # Qt 논리 좌표: 물리 픽셀과는 dpr만큼 차이가 남
                    dpr = screen.devicePixelRatio()

                    bounds = native_monitors.get(screen.name())
                    if bounds:
                        left, top, right, bottom = bounds
                        p_mon = dict(left=left, top=top, width=right-left, height=bottom-top)
                    else:
                        p_mon = dict(left=lr.x(), top=lr.y(),
                                     width=round(lr.width()*dpr), height=round(lr.height()*dpr))

                    try:
                        sct_img = sct.grab(p_mon)
                        img_arr = np.array(sct_img)  # BGRA
                    
                        h, w, c = img_arr.shape
                        img_arr_copy = img_arr.copy()
                        qimg = QImage(img_arr_copy.data, w, h, w * c, QImage.Format.Format_ARGB32)
                        display_pixmap = QPixmap.fromImage(qimg)
                        display_pixmap.setDevicePixelRatio(dpr)
                    except Exception:
                        p_mon   = None
                        img_arr = None
                        display_pixmap = QPixmap(int(lr.width() * dpr), int(lr.height() * dpr))
                        display_pixmap.fill(Qt.GlobalColor.black)
                        display_pixmap.setDevicePixelRatio(dpr)

                    self.screen_data.append({
                        'logical_rect':  lr,
                        'dpr':           dpr,
                        'physical_rect': p_mon,
                        'pixmap':        display_pixmap,
                        'img_arr':       img_arr,
                    })


        self.start_pos            = None
        try:
            px0, py0 = win32api.GetCursorPos()
            lx0, ly0 = self.physical_to_logical(px0, py0)
            self.current_pos = QPoint(int(lx0), int(ly0))
        except Exception:
            self.current_pos = None
        self.drag_start_pos       = None
        self.is_dragging          = False
        self.poly_points          = []
        self.target_rect_physical = None
        self.target_rect_logical  = None
        self.setMouseTracking(True)

        # 크기지정 모드
        if self.mode.startswith('size_'):
            parts = self.mode.split('_')
            self.size_w = int(parts[1]) if len(parts) > 1 else 800
            self.size_h = int(parts[2]) if len(parts) > 2 else 600
            self.mode   = 'size'
        else:
            self.size_w, self.size_h = 800, 600

        # window / unit / scroll 폴링
        if self.mode in ('window', 'unit', 'scroll'):
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.poll_mouse)
            self.timer.start(20)
            self.lbutton_down = False

    # ─── 좌표 변환 ──────────────────────────────────────────────────────────
    def logical_to_physical(self, lx, ly):
        """위젯 로컬 논리 좌표 → 물리 픽셀 좌표"""
        glx = lx + self.v_left
        gly = ly + self.v_top
        for sd in self.screen_data:
            lr = sd['logical_rect']
            if sd['physical_rect'] is not None and lr.contains(int(glx), int(gly)):
                rel_lx = glx - lr.x()
                rel_ly = gly - lr.y()
                px = sd['physical_rect']['left'] + int(rel_lx * sd['dpr'])
                py = sd['physical_rect']['top']  + int(rel_ly * sd['dpr'])
                return px, py
        return int(glx), int(gly)

    def physical_to_logical(self, px, py):
        """물리 픽셀 좌표 → 위젯 로컬 논리 좌표"""
        for sd in self.screen_data:
            if sd['physical_rect'] is None:
                continue
            p = sd['physical_rect']
            if p['left'] <= px < p['left'] + p['width'] and \
               p['top']  <= py < p['top']  + p['height']:
                rel_px = px - p['left']
                rel_py = py - p['top']
                glx = sd['logical_rect'].x() + rel_px / sd['dpr']
                gly = sd['logical_rect'].y() + rel_py / sd['dpr']
                return glx - self.v_left, gly - self.v_top
        return px - self.v_left, py - self.v_top

    def _cursor_over_toolbar(self, px, py):
        tb = self.toolbar_widget
        if tb is None or not tb.isVisible():
            return False
        try:
            l, t, r, b = win32gui.GetWindowRect(int(tb.winId()))
            return l <= px <= r and t <= py <= b
        except Exception:
            return False

    # ─── 폴링 ───────────────────────────────────────────────────────────────
    def poll_mouse(self):
        if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) < 0:
            self.close()
            return
        try:
            px, py = win32api.GetCursorPos()
        except:
            return

        if self._cursor_over_toolbar(px, py):
            self.lbutton_down = False
            return
        lx, ly = self.physical_to_logical(px, py)
        self.current_pos = QPoint(int(lx), int(ly))

        lbutton = win32api.GetAsyncKeyState(win32con.VK_LBUTTON)
        if lbutton < 0:
            if not self.lbutton_down:
                self.lbutton_down = True
                if self.mode == 'scroll':
                    self.timer.stop()
                    self.result_img = QPoint(px, py)
                    self.close()
                elif self.target_rect_physical:
                    self.timer.stop()
                    self.perform_capture(self.target_rect_physical)
        else:
            self.lbutton_down = False

        if not self.lbutton_down:
            if self.mode in ('window', 'scroll'):
                hwnd = win32gui.WindowFromPoint((px, py))
                if hwnd:
                    try:
                        l, t, r, b = (visible_window_bounds(hwnd) if self.mode == 'window'
                                      else win32gui.GetWindowRect(hwnd))
                        self.target_rect_physical = (l, t, r - l, b - t)
                        llx, lly = self.physical_to_logical(l, t)
                        lrx, lry = self.physical_to_logical(r, b)
                        self.target_rect_logical = QRect(
                            int(llx), int(lly),
                            int(lrx - llx), int(lry - lly)
                        )
                    except:
                        pass
            elif self.mode == 'unit':
                try:
                    control = auto.ControlFromPoint(px, py)
                    if control:
                        rect = control.BoundingRectangle
                        self.target_rect_physical = (rect.left, rect.top, rect.width(), rect.height())
                        llx, lly = self.physical_to_logical(rect.left, rect.top)
                        lrx, lry = self.physical_to_logical(rect.right, rect.bottom)
                        self.target_rect_logical = QRect(
                            int(llx), int(lly),
                            int(lrx - llx), int(lry - lly)
                        )
                except:
                    pass
            self.update()

    # ─── 그리기 ─────────────────────────────────────────────────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        # 1. 각 스크린 스냅샷 (논리 좌표에 맞게 배치)
        for sd in self.screen_data:
            lr    = sd['logical_rect']
            off_x = lr.x() - self.v_left
            off_y = lr.y() - self.v_top
            # display_pixmap의 DPR은 Qt가 자동으로 처리 → 논리 크기로 렌더
            painter.drawPixmap(off_x, off_y, sd['pixmap'])

        # 2. 반투명 어두운 오버레이
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))

        # 3. 모드별 선택 표시
        if self.mode == 'manual':
            if self.current_pos:
                painter.setPen(QPen(QColor(255, 255, 255, 180), 1))
                painter.drawLine(0, self.current_pos.y(), self.width(), self.current_pos.y())
                painter.drawLine(self.current_pos.x(), 0, self.current_pos.x(), self.height())

            if self.is_dragging and self.start_pos and self.current_pos:
                rect = QRect(self.start_pos, self.current_pos).normalized()
                self._draw_bright(painter, rect)
                painter.setPen(QPen(QColor(59, 130, 246), 2))
                painter.drawRect(rect)
                self._draw_label(painter, rect, f"{rect.width()} × {rect.height()} px")
            elif self.poly_points:
                from PyQt6.QtGui import QPainterPath
                path = QPainterPath()
                path.moveTo(float(self.poly_points[0].x()), float(self.poly_points[0].y()))
                for p in self.poly_points[1:]:
                    path.lineTo(float(p.x()), float(p.y()))
                if self.current_pos:
                    path.lineTo(float(self.current_pos.x()), float(self.current_pos.y()))
                
                painter.save()
                painter.setClipPath(path)
                self._draw_bright(painter, path.boundingRect().toRect())
                painter.restore()
                
                painter.setPen(QPen(QColor(59, 130, 246), 2))
                painter.drawPath(path)
                
                if self.current_pos and len(self.poly_points) >= 1:
                    if (self.current_pos - self.poly_points[0]).manhattanLength() < 20:
                        painter.setBrush(QColor(255, 80, 80))
                        painter.drawEllipse(self.poly_points[0], 6, 6)

        elif self.mode in ('window', 'unit', 'scroll') and self.target_rect_logical:
            rect = self.target_rect_logical
            self._draw_bright(painter, rect)
            painter.setPen(QPen(QColor(255, 80, 80), 3))
            painter.drawRect(rect)

        elif self.mode == 'size' and self.current_pos:
            w, h = self.size_w, self.size_h
            cx   = self.current_pos.x()
            cy   = self.current_pos.y()
            rect = QRect(cx - w // 2, cy - h // 2, w, h)
            self._draw_bright(painter, rect)
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            painter.drawRect(rect)
            self._draw_label(painter, rect, f"{w} × {h} px  (휠로 조절)")

        elif self.mode == 'full':
            for i, sd in enumerate(self.screen_data, 1):
                lr   = sd['logical_rect']
                rect = QRect(lr.x() - self.v_left, lr.y() - self.v_top, lr.width(), lr.height())
                hover = self.current_pos and rect.contains(self.current_pos)
                if hover:
                    painter.fillRect(rect, QColor(255, 255, 255, 40))
                    painter.setPen(QPen(QColor(59, 130, 246), 4))
                else:
                    painter.setPen(QPen(QColor(200, 200, 200), 2))
                painter.drawRect(rect)
                f = QFont(); f.setPointSize(24); f.setBold(True); painter.setFont(f)
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"화면 {i}")

            if len(self.screen_data) > 1:
                for sd in self.screen_data[1:]:
                    bx = sd['logical_rect'].x() - self.v_left
                    cy = sd['logical_rect'].y() - self.v_top + sd['logical_rect'].height() // 2
                    for btn in (QRect(bx-130, cy-25, 120, 50), QRect(bx+10, cy-25, 120, 50)):
                        hover = self.current_pos and btn.contains(self.current_pos)
                        painter.fillRect(btn, QColor(59,130,246,220) if hover else QColor(0,0,0,180))
                        painter.setPen(QPen(QColor(255,255,255), 2))
                        painter.drawRect(btn)
                        f2 = QFont(); f2.setPointSize(14); f2.setBold(True); painter.setFont(f2)
                        painter.drawText(btn, Qt.AlignmentFlag.AlignCenter, "모두")

        painter.end()

    def _draw_bright(self, painter, rect):
        """선택 영역을 원본 스냅샷으로 밝게 표시"""
        for sd in self.screen_data:
            lr = sd['logical_rect']
            screen_local = QRect(lr.x()-self.v_left, lr.y()-self.v_top, lr.width(), lr.height())
            inter = rect.intersected(screen_local)
            if not inter.isEmpty():
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
                painter.setClipRect(inter)
                painter.drawPixmap(screen_local.topLeft(), sd['pixmap'])
                painter.restore()

    def _draw_label(self, painter, rect, text):
        f = QFont(); f.setPointSize(11); f.setBold(True); painter.setFont(f)
        lr = QRect(rect.x(), rect.bottom()+6, max(rect.width(), 200), 26)
        painter.fillRect(lr, QColor(0, 0, 0, 160))
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(lr, Qt.AlignmentFlag.AlignCenter, text)

    # ─── 마우스 이벤트 ──────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.drag_start_pos = event.pos()
        cp = self.current_pos or event.pos()

        if self.mode == 'size':
            w, h = self.size_w, self.size_h
            rect = QRect(cp.x()-w//2, cp.y()-h//2, w, h)
            px1, py1 = self.logical_to_physical(rect.left(), rect.top())
            px2, py2 = self.logical_to_physical(rect.x() + rect.width(), rect.y() + rect.height())
            self.perform_capture((px1, py1, px2-px1, py2-py1))

        elif self.mode == 'full':
            if len(self.screen_data) > 1:
                for sd in self.screen_data[1:]:
                    bx = sd['logical_rect'].x() - self.v_left
                    cy = sd['logical_rect'].y()-self.v_top + sd['logical_rect'].height()//2
                    for btn in (QRect(bx-130,cy-25,120,50), QRect(bx+10,cy-25,120,50)):
                        if btn.contains(cp):
                            mn_x = min(s['physical_rect']['left'] for s in self.screen_data if s['physical_rect'])
                            mn_y = min(s['physical_rect']['top']  for s in self.screen_data if s['physical_rect'])
                            mx_x = max(s['physical_rect']['left']+s['physical_rect']['width']  for s in self.screen_data if s['physical_rect'])
                            mx_y = max(s['physical_rect']['top'] +s['physical_rect']['height'] for s in self.screen_data if s['physical_rect'])
                            self.perform_capture((mn_x, mn_y, mx_x-mn_x, mx_y-mn_y))
                            return
            for sd in self.screen_data:
                lr   = sd['logical_rect']
                rect = QRect(lr.x()-self.v_left, lr.y()-self.v_top, lr.width(), lr.height())
                if rect.contains(cp) and sd['physical_rect']:
                    p = sd['physical_rect']
                    self.perform_capture((p['left'], p['top'], p['width'], p['height']))
                    return

    def mouseMoveEvent(self, event):
        self.current_pos = event.pos()
        if self.mode == 'manual' and self.drag_start_pos and not self.is_dragging:
            if (event.pos() - self.drag_start_pos).manhattanLength() > 5:
                self.is_dragging = True
                self.start_pos = self.drag_start_pos
                if self.toolbar_widget is not None and self.toolbar_widget.isVisible():
                    self.toolbar_widget.hide()
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def wheelEvent(self, event):
        if self.mode == 'size':
            delta = event.angleDelta().y()
            step  = 20
            self.size_w = max(50, min(3840, self.size_w + (step if delta > 0 else -step)))
            self.size_h = max(50, min(2160, self.size_h + (step if delta > 0 else -step)))
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.mode == 'manual':
            if self.is_dragging and self.start_pos:
                rect = QRect(self.start_pos, event.pos()).normalized()
                if rect.width() > 5 and rect.height() > 5:
                    px1, py1 = self.logical_to_physical(rect.left(),  rect.top())
                    px2, py2 = self.logical_to_physical(rect.right(), rect.bottom())
                    self.perform_capture((px1, py1, px2-px1, py2-py1))
                else:
                    self.close()
            else:
                self.drag_start_pos = None
                self.is_dragging = False
                self.start_pos = None
                
                pos = event.pos()
                if not self.poly_points:
                    self.poly_points.append(pos)
                else:
                    if (pos - self.poly_points[0]).manhattanLength() < 20:
                        self.perform_poly_capture(self.poly_points)
                    else:
                        self.poly_points.append(pos)
                self.update()

    # ─── 캡처 실행 ──────────────────────────────────────────────────────────
    def perform_poly_capture(self, logical_points):
        phys_points = [self.logical_to_physical(p.x(), p.y()) for p in logical_points]
        pxs = [p[0] for p in phys_points]
        pys = [p[1] for p in phys_points]
        min_x, max_x = min(pxs), max(pxs)
        min_y, max_y = min(pys), max(pys)
        w, h = max_x - min_x, max_y - min_y
        
        if w <= 0 or h <= 0:
            self.close()
            return
            
        cropped = self.get_physical_crop(min_x, min_y, w, h)
        
        mask = np.zeros((h, w), dtype=np.uint8)
        poly_arr = np.array([[(x - min_x, y - min_y) for x, y in phys_points]], dtype=np.int32)
        cv2.fillPoly(mask, poly_arr, 255)
        
        cropped[:, :, 3] = np.where(mask == 255, cropped[:, :, 3], 0)
        self.result_qimage = bgra_array_to_qimage(cropped)
        
        if self.quality_mode == 'high':
            _, buffer = cv2.imencode('.png', cropped)
        else:
            _, buffer = cv2.imencode('.webp', cropped, [cv2.IMWRITE_WEBP_QUALITY, 95])
        self.result_img = base64.b64encode(buffer).decode('utf-8')
        self.close()

    def get_physical_crop(self, x, y, w, h):
        result = np.zeros((h, w, 4), dtype=np.uint8)
        for sd in self.screen_data:
            if sd['img_arr'] is None or sd['physical_rect'] is None:
                continue
            p  = sd['physical_rect']
            ix = max(x, p['left']);         iy = max(y, p['top'])
            ir = min(x+w, p['left']+p['width'])
            ib = min(y+h, p['top'] +p['height'])
            if ix < ir and iy < ib:
                sx = ix-p['left']; sy = iy-p['top']
                dx = ix-x;         dy = iy-y
                cw = ir-ix;        ch = ib-iy
                result[dy:dy+ch, dx:dx+cw] = sd['img_arr'][sy:sy+ch, sx:sx+cw]
        return result

    def perform_capture(self, rect):
        x, y, w, h = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
        if w <= 0 or h <= 0:
            self.close()
            return
        cropped = self.get_physical_crop(x, y, w, h)
        self.result_qimage = bgra_array_to_qimage(cropped)
        if self.quality_mode == 'high':
            _, buffer = cv2.imencode('.png', cropped)
        else:
            _, buffer = cv2.imencode('.webp', cropped, [cv2.IMWRITE_WEBP_QUALITY, 95])
        self.result_img = base64.b64encode(buffer).decode('utf-8')
        self.close()


class ScrollCaptureOverlay(QWidget):
    def __init__(self, rect):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(rect[0], rect[1], rect[2], rect[3])
        
        try:
            ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x00000011)
        except:
            pass

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(255, 255, 255, 30))
        painter.setPen(QPen(QColor(59, 130, 246), 4))
        painter.drawRect(self.rect())
        painter.end()


class ScrollButtonOverlay(QWidget):
    def __init__(self, rect, stop_callback):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        btn_w, btn_h = 280, 100
        x = rect[0] + (rect[2] - btn_w) // 2
        y = rect[1] + rect[3] - btn_h - 40
        self.setGeometry(x, y, btn_w, btn_h)
        
        try:
            ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x00000011)
        except:
            pass

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.btn = QPushButton("여기까지만 캡처")
        self.btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6; color: white; border: 2px solid white; 
                border-radius: 20px; font-weight: bold; font-size: 16px; padding: 12px 24px;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        self.btn.clicked.connect(stop_callback)
        layout.addWidget(self.btn)
        
        lbl = QLabel("ESC 키를 누르거나 이 버튼을 누르세요.")
        lbl.setStyleSheet("color: white; font-size: 13px; font-weight: bold; background-color: rgba(0,0,0,0.5); padding: 5px 10px; border-radius: 10px; margin-top: 5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)


# ─────────────────────────────────────────────────────────────────────────────
class CaptureEngine:
    def __init__(self):
        pass

    def run_capture(self, mode, quality_mode='normal', toolbar_widget=None, preloaded_screen_data=None):
        self.last_captured_qimage = None
        self.last_switch_request = None
        overlay = CaptureOverlay(mode, quality_mode, toolbar_widget=toolbar_widget, preloaded_screen_data=preloaded_screen_data)
        self.active_overlay = overlay
        self.last_screen_snapshot = (
            overlay.v_left,
            overlay.v_top,
            overlay.v_width,
            overlay.v_height,
            overlay.screen_data,
        )
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()
        if toolbar_widget is not None:
            QApplication.processEvents()
            try:
                toolbar_widget.show_positioned(reposition_to_cursor=(preloaded_screen_data is None))
            except TypeError:
                toolbar_widget.show_positioned()
            def _re_raise_toolbar():
                if toolbar_widget.isVisible():
                    toolbar_widget.raise_()
                    if hasattr(toolbar_widget, '_ensure_topmost'):
                        toolbar_widget._ensure_topmost()
            QTimer.singleShot(30, _re_raise_toolbar)

        try:
            while overlay.isVisible():
                if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) < 0:
                    overlay.close()
                    break
                QApplication.processEvents()
                time.sleep(0.01)
            result = overlay.result_img
            self.last_captured_qimage = getattr(overlay, 'result_qimage', None)
            switch_req = getattr(overlay, 'switch_request', None)
            self.last_switch_request = switch_req if isinstance(switch_req, tuple) else None
        finally:
            self.active_overlay = None
            if hasattr(overlay, 'timer'):
                overlay.timer.stop()
            overlay.close()
            overlay.deleteLater()

        if self.last_switch_request is not None:
            return None

        if mode == 'scroll' and isinstance(result, QPoint):
            if toolbar_widget is not None and toolbar_widget.isVisible():
                toolbar_widget.hide()
            time.sleep(0.3) # 오버레이가 완전히 닫힐 때까지 대기
            return self.run_scroll_capture(result, quality_mode)

        return result

    def run_scroll_capture(self, pos, quality_mode='normal'):
        hwnd = win32gui.WindowFromPoint((pos.x(), pos.y()))
        if not hwnd:
            return None
        try:
            l, t, r, b = win32gui.GetWindowRect(hwnd)
            monitor = {"top": t, "left": l, "width": r-l, "height": b-t}
        except:
            return None

        win32api.SetCursorPos((pos.x(), pos.y()))

        stop_flag = [False]
        def do_stop():
            stop_flag[0] = True

        scroll_overlay = ScrollCaptureOverlay((monitor['left'], monitor['top'], monitor['width'], monitor['height']))
        scroll_overlay.show()
        QApplication.processEvents()

        scroll_btn_overlay = ScrollButtonOverlay((monitor['left'], monitor['top'], monitor['width'], monitor['height']), do_stop)
        scroll_btn_overlay.show()
        QApplication.processEvents()

        br = scroll_btn_overlay.geometry()
        btn_ry = max(0, br.y() - monitor['top'])

        with mss.mss() as sct:
            def grab():
                try: return np.array(sct.grab(monitor))
                except: return np.array(sct.grab(sct.monitors[0]))

            def wait_stable(timeout=1.5):
                t0 = time.time()
                prev = grab()
                cur = prev
                while time.time() - t0 < timeout:
                    if stop_flag[0]: break
                    QApplication.processEvents()
                    time.sleep(0.15)
                    cur = grab()
                    if np.abs(cur.astype(np.int16) - prev.astype(np.int16)).mean() < 1.5:
                        return cur
                    prev = cur
                return cur

            raw = wait_stable(0.8)
            first_frame = raw.copy()
            last_clean = raw.copy()
            img_h, img_w = raw.shape[:2]
            
            # 버튼 영역을 고정 footer로 간주하여 캡처 및 매칭에서 완전히 제외
            button_fixed_bot = max(0, img_h - btn_ry + 10) if btn_ry > 0 else 0
            
            def get_fixed_bounds(prev, cur, h, w):
                lc, rc = int(w*0.1), int(w*0.9)
                fixed_top = 0
                for y in range(min(h//3, 300)):
                    if np.array_equal(prev[y, lc:rc], cur[y, lc:rc]): fixed_top = y + 1
                    else: break
                fixed_bot = 0
                for y in range(h-1, max(h - h//3, h - 300), -1):
                    if np.array_equal(prev[y, lc:rc], cur[y, lc:rc]): fixed_bot = h - y
                    else: break
                return fixed_top, max(fixed_bot, button_fixed_bot)

            def get_exact_offset(prev, cur, h, w, f_top, f_bot):
                lc, rc = int(w * 0.15), int(w * 0.85)
                u_top = f_top + 5
                u_bot = h - f_bot - 5
                if u_bot - u_top < 100: return 0

                offsets = []
                for frac in (0.3, 0.5, 0.7):
                    sy = u_top + int((u_bot - u_top) * frac)
                    sh = min(150, u_bot - sy - 5)
                    if sh < 20: continue
                    t_strip = prev[sy:sy+sh, lc:rc]
                    gt = cv2.cvtColor(t_strip, cv2.COLOR_BGRA2GRAY)
                    gn = cv2.cvtColor(cur[u_top:u_bot, lc:rc], cv2.COLOR_BGRA2GRAY)
                    if gn.shape[0] < gt.shape[0]: continue
                    res = cv2.matchTemplate(gn, gt, cv2.TM_CCOEFF_NORMED)
                    _, mv, _, ml = cv2.minMaxLoc(res)
                    if mv > 0.90:
                        match_y = u_top + ml[1]
                        off = sy - match_y
                        if 5 <= off <= h * 0.9: offsets.append(off)
                
                if not offsets: return 0
                offsets.sort()
                median = offsets[len(offsets)//2]
                filtered = [o for o in offsets if abs(o - median) < 10]
                approx = int(np.median(filtered)) if filtered else median
                return approx

            max_scrolls, no_change_cnt = 40, 0
            full_image = None
            fixed_top, fixed_bot = 0, 0

            for i in range(max_scrolls):
                if stop_flag[0] or win32api.GetAsyncKeyState(win32con.VK_ESCAPE): break
                QApplication.processEvents()
                px, py = win32api.GetCursorPos()
                is_over_btn = scroll_btn_overlay.geometry().contains(px, py)
                if is_over_btn: win32api.SetCursorPos((monitor['left'] + 20, monitor['top'] + 20))
                win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, -300, 0)
                if is_over_btn: win32api.SetCursorPos((px, py))
                
                new_clean = wait_stable(1.0)
                if stop_flag[0] or win32api.GetAsyncKeyState(win32con.VK_ESCAPE): break
                
                if np.array_equal(last_clean, new_clean):
                    no_change_cnt += 1
                    if no_change_cnt >= 2: break
                    continue
                no_change_cnt = 0

                if full_image is None:
                    fixed_top, fixed_bot = get_fixed_bounds(last_clean, new_clean, img_h, img_w)
                    full_image = last_clean[:img_h - fixed_bot, :]

                offset = get_exact_offset(last_clean, new_clean, img_h, img_w, fixed_top, fixed_bot)
                if offset > 0:
                    content_bottom = img_h - fixed_bot
                    content_start = content_bottom - offset
                    if content_start < content_bottom:
                        full_image = np.vstack([full_image, new_clean[content_start:content_bottom, :]])

                last_clean = new_clean

        scroll_overlay.close()
        scroll_btn_overlay.close()

        if full_image is None:
            full_image = first_frame
        elif fixed_bot > 0:
            full_image = np.vstack([full_image, last_clean[img_h - fixed_bot:, :]])
        self.last_captured_qimage = bgra_array_to_qimage(full_image)

        if quality_mode == 'high':
            _, buffer = cv2.imencode('.png', full_image)
        else:
            _, buffer = cv2.imencode('.webp', full_image, [cv2.IMWRITE_WEBP_QUALITY, 95])
        return base64.b64encode(buffer).decode('utf-8')
