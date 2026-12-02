import sys
from PyQt6.QtCore import QByteArray, QEvent, QPoint, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QMenu,
    QSizePolicy,
    QToolButton,
    QWidget,
)

try:
    from PyQt6.QtSvg import QSvgRenderer
    _HAS_SVG = True
except ImportError:
    _HAS_SVG = False


CAPTURE_MODES = (
    ("manual", "직접지정"),
    ("window", "창"),
    ("unit", "단위영역"),
    ("full", "전체화면"),
    ("scroll", "스크롤"),
    ("size", "크기지정"),
)

_ICON_SVGS = {
    "cancel": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/>'
        '<line x1="15" y1="9" x2="9" y2="15"/>'
        '<line x1="9" y1="9" x2="15" y2="15"/>'
        '</svg>'
    ),
    "manual": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 17V5a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v7"/>'
        '<path d="M4 17a1 1 0 0 0 1 1h7"/>'
        '<line x1="18" y1="14" x2="18" y2="21"/>'
        '<line x1="14.5" y1="17.5" x2="21.5" y2="17.5"/>'
        '</svg>'
    ),
    "window": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="16" rx="2"/>'
        '<line x1="3" y1="9" x2="21" y2="9"/>'
        '<circle cx="6.5" cy="6.5" r="0.6" fill="{color}" stroke="none"/>'
        '<circle cx="9.2" cy="6.5" r="0.6" fill="{color}" stroke="none"/>'
        '</svg>'
    ),
    "unit": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="7" height="16" rx="1"/>'
        '<rect x="14" y="4" width="7" height="7" rx="1"/>'
        '<rect x="14" y="14" width="7" height="6" rx="1"/>'
        '</svg>'
    ),
    "full": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="16" rx="2"/>'
        '<path d="M8 9H7v1"/>'
        '<path d="M16 9h1v1"/>'
        '<path d="M8 15H7v-1"/>'
        '<path d="M16 15h1v-1"/>'
        '</svg>'
    ),
    "scroll": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="4" y="3" width="16" height="18" rx="2"/>'
        '<polyline points="9.5 9.5 12 7 14.5 9.5"/>'
        '<polyline points="9.5 14.5 12 17 14.5 14.5"/>'
        '</svg>'
    ),
    "size": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8V5a1 1 0 0 1 1-1h3"/>'
        '<path d="M16 4h3a1 1 0 0 1 1 1v3"/>'
        '<path d="M20 16v3a1 1 0 0 1-1 1h-3"/>'
        '<path d="M8 20H5a1 1 0 0 1-1-1v-3"/>'
        '<line x1="10" y1="4" x2="14" y2="4"/>'
        '<line x1="10" y1="20" x2="14" y2="20"/>'
        '<line x1="4" y1="10" x2="4" y2="14"/>'
        '<line x1="20" y1="10" x2="20" y2="14"/>'
        '</svg>'
    ),
    "list": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="4" y="3" width="16" height="18" rx="2"/>'
        '<line x1="8" y1="3" x2="8" y2="21"/>'
        '<line x1="16" y1="3" x2="16" y2="21"/>'
        '<line x1="4" y1="9" x2="20" y2="9"/>'
        '<line x1="4" y1="15" x2="20" y2="15"/>'
        '</svg>'
    ),
    "menu": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
        ' stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="4" y1="6" x2="20" y2="6"/>'
        '<line x1="4" y1="12" x2="20" y2="12"/>'
        '<line x1="4" y1="18" x2="20" y2="18"/>'
        '</svg>'
    ),
}


def _is_system_dark_mode() -> bool:
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return value == 0
        except OSError:
            pass
    try:
        hints = QApplication.styleHints()
        if hasattr(hints, "colorScheme") and hints.colorScheme() == Qt.ColorScheme.Dark:
            return True
    except Exception:
        pass
    return False


def _get_screen_dpi_scale(screen) -> float:
    """Return Windows effective DPI scale (e.g. 1.0, 1.25, 1.5, 1.75) for the given QScreen."""
    scale = 1.0
    if sys.platform == "win32" and screen is not None:
        try:
            import ctypes
            from ctypes import byref, c_uint, c_void_p

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            geo = screen.geometry()
            pt = POINT(geo.x() + geo.width() // 2, geo.y() + geo.height() // 2)
            MONITOR_DEFAULTTONEAREST = 2
            user32 = ctypes.windll.user32
            user32.MonitorFromPoint.argtypes = [POINT, ctypes.c_ulong]
            user32.MonitorFromPoint.restype = c_void_p
            hmon = user32.MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST)
            if hmon:
                dpi_x = c_uint(96)
                dpi_y = c_uint(96)
                shcore = ctypes.windll.shcore
                shcore.GetDpiForMonitor.argtypes = [c_void_p, ctypes.c_int, ctypes.POINTER(c_uint), ctypes.POINTER(c_uint)]
                if shcore.GetDpiForMonitor(hmon, 0, byref(dpi_x), byref(dpi_y)) == 0 and dpi_x.value > 0:
                    scale = dpi_x.value / 96.0
        except Exception:
            pass
    if screen is not None:
        sw = screen.availableGeometry().width()
        if sw > 0:
            # Keep total bar width comfortable relative to monitor width (~27-35%).
            max_scale_for_width = max(0.9, (sw * 0.36) / 565.0)
            scale = min(scale, max_scale_for_width)
    return max(0.85, min(2.25, scale))


def _render_svg_icon(svg_key: str, color: str, size: int = 28) -> QIcon:
    svg_template = _ICON_SVGS.get(svg_key)
    if not svg_template or not _HAS_SVG:
        return QIcon()
    svg_bytes = QByteArray(svg_template.format(color=color).encode("utf-8"))
    renderer = QSvgRenderer(svg_bytes)
    px_size = size * 2
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2.0)
    return QIcon(pixmap)


class MiniLauncherWindow(QMainWindow):
    """Compact ALCapture-style launcher bar for quick one-click capture."""

    capture_requested = pyqtSignal(str)
    editor_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    guide_requested = pyqtSignal()
    update_check_requested = pyqtSignal()
    cancel_capture_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, icon: QIcon | None = None, theme_mode: str = "system", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Capcraft 실행창")
        if icon is not None:
            self.setWindowIcon(icon)

        # Use standard QMainWindow chrome (guaranteed taskbar/Alt+Tab visibility on Windows)
        # with maximize disabled and always-on-top enabled like ALCapture.
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        self._selected_mode = "manual"
        self._theme_mode = theme_mode or "system"
        self._is_dark = False
        self._positioned = False
        self._allow_close = False
        self._mode_buttons: dict[str, QToolButton] = {}
        self._icon_buttons: list[tuple[QToolButton, str]] = []
        self._separators: list[QFrame] = []
        self._dpi_scale = _get_screen_dpi_scale(self._target_screen())
        self._icon_size = max(24, round(28 * self._dpi_scale))

        self._build_ui()
        self._apply_dpi_scale(self._target_screen(), force=True)
        self.apply_theme(self._theme_mode)
        self.set_selected_mode(self._selected_mode)
        self.adjustSize()
        self.setFixedSize(self.sizeHint())

    @property
    def selected_mode(self) -> str:
        return self._selected_mode

    def _create_action_button(self, svg_key: str, label: str, min_width: int = 74) -> QToolButton:
        btn = QToolButton(self)
        btn.setText(label)
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        btn.setIconSize(QSize(50, 50))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setMinimumSize(min_width, 88)
        btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        font = QFont("Malgun Gothic", 9)
        btn.setFont(font)
        self._icon_buttons.append((btn, svg_key))
        return btn

    def _create_separator(self) -> QFrame:
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFrameShadow(QFrame.Shadow.Plain)
        line.setFixedWidth(1)
        line.setFixedHeight(60)
        self._separators.append(line)
        return line

    def _build_ui(self):
        container = QWidget(self)
        self.setCentralWidget(container)
        layout = QHBoxLayout(container)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        self._cancel_hovered = False
        self.btn_cancel = self._create_action_button("cancel", "취소", min_width=72)
        self.btn_cancel.setObjectName("btn_cancel")
        self.btn_cancel.setToolTip("캡처 대기 상태 해제 (ESC)")
        self.btn_cancel.clicked.connect(self.cancel_capture_requested.emit)
        self.btn_cancel.installEventFilter(self)
        layout.addWidget(self.btn_cancel)

        layout.addWidget(self._create_separator())

        for mode_key, label in CAPTURE_MODES:
            btn = self._create_action_button(mode_key, label, min_width=74)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked=False, m=mode_key: self._on_mode_clicked(m))
            self._mode_buttons[mode_key] = btn
            layout.addWidget(btn)

        layout.addWidget(self._create_separator())

        self.btn_list = self._create_action_button("list", "캡처목록", min_width=76)
        self.btn_list.setToolTip("Capcraft 편집창 및 최근 캡처 목록 열기")
        self.btn_list.clicked.connect(self.editor_requested.emit)
        layout.addWidget(self.btn_list)

        self.btn_menu = self._create_action_button("menu", "메뉴", min_width=68)
        self.btn_menu.setToolTip("설정 및 기타 메뉴")
        self.btn_menu.clicked.connect(self._show_popup_menu)
        layout.addWidget(self.btn_menu)

        self.popup_menu = QMenu(self)
        self.action_settings = self.popup_menu.addAction("환경설정")
        self.action_settings.triggered.connect(self.settings_requested.emit)
        self.action_guide = self.popup_menu.addAction("사용 안내")
        self.action_guide.triggered.connect(self.guide_requested.emit)
        self.action_update = self.popup_menu.addAction("지금 업데이트")
        self.action_update.triggered.connect(self.update_check_requested.emit)
        self.popup_menu.addSeparator()
        self.action_quit = self.popup_menu.addAction("종료")
        self.action_quit.triggered.connect(self.quit_requested.emit)

    def _on_mode_clicked(self, mode_key: str):
        self.set_selected_mode(mode_key)
        self.capture_requested.emit(mode_key)

    def set_selected_mode(self, mode_key: str):
        if mode_key not in self._mode_buttons:
            mode_key = "manual"
        self._selected_mode = mode_key
        for key, btn in self._mode_buttons.items():
            btn.setChecked(key == mode_key)

    def set_capturing(self, capturing: bool):
        self.btn_cancel.setEnabled(bool(capturing))
        if not capturing:
            self._cancel_hovered = False
        self._update_cancel_button_icon()
        if capturing:
            self.set_selected_mode(self._selected_mode)
        else:
            for btn in self._mode_buttons.values():
                btn.setChecked(False)

    def _apply_dpi_scale(self, screen, force: bool = False):
        new_scale = _get_screen_dpi_scale(screen)
        if not force and abs(new_scale - self._dpi_scale) < 0.05:
            return
        self._dpi_scale = new_scale
        self._icon_size = max(24, round(28 * new_scale))
        btn_h = max(58, round(50 * new_scale))
        btn_w = max(60, round(42 * new_scale) + 18)
        sep_h = max(36, round(34 * new_scale))
        for btn, _svg_key in self._icon_buttons:
            btn.setIconSize(QSize(self._icon_size, self._icon_size))
            btn.setMinimumSize(btn_w, btn_h)
        for sep in self._separators:
            sep.setFixedHeight(sep_h)
        if not force:
            self._refresh_all_icons()
            self.adjustSize()
            self.setFixedSize(self.sizeHint())

    def _refresh_all_icons(self):
        icon_color = "#e2e8f0" if self._is_dark else "#334155"
        for btn, svg_key in self._icon_buttons:
            if svg_key == "cancel":
                continue
            btn.setIcon(_render_svg_icon(svg_key, icon_color, size=self._icon_size))
        self._update_cancel_button_icon()

    def _update_cancel_button_icon(self):
        if not self.btn_cancel.isEnabled():
            color = "#475569" if self._is_dark else "#cbd5e1"
        elif self._cancel_hovered:
            color = "#f87171" if self._is_dark else "#ef4444"
        else:
            color = "#e2e8f0" if self._is_dark else "#334155"
        self.btn_cancel.setIcon(_render_svg_icon("cancel", color, size=self._icon_size))

    def eventFilter(self, obj, event):
        if obj is getattr(self, "btn_cancel", None):
            if event.type() == QEvent.Type.Enter:
                self._cancel_hovered = True
                self._update_cancel_button_icon()
            elif event.type() == QEvent.Type.Leave:
                self._cancel_hovered = False
                self._update_cancel_button_icon()
        return super().eventFilter(obj, event)

    def _show_popup_menu(self):
        pos = self.btn_menu.mapToGlobal(QPoint(0, self.btn_menu.height() + 4))
        self.popup_menu.exec(pos)

    def apply_theme(self, theme_mode: str = "system"):
        self._theme_mode = theme_mode or "system"
        if self._theme_mode == "dark":
            is_dark = True
        elif self._theme_mode == "light":
            is_dark = False
        else:
            is_dark = _is_system_dark_mode()
        self._is_dark = is_dark

        if is_dark:
            bg = "#1e293b"
            fg = "#e2e8f0"
            hover = "#334155"
            checked_bg = "#1e3a5f"
            checked_fg = "#93c5fd"
            sep_color = "#334155"
            icon_color = "#e2e8f0"
            menu_bg = "#1e293b"
            menu_border = "#334155"
        else:
            bg = "#ffffff"
            fg = "#334155"
            hover = "#f1f5f9"
            checked_bg = "#e0f2fe"
            checked_fg = "#1d4ed8"
            sep_color = "#e2e8f0"
            icon_color = "#334155"
            menu_bg = "#ffffff"
            menu_border = "#cbd5e1"

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bg};
                color: {fg};
            }}
            QToolButton {{
                background-color: transparent;
                color: {fg};
                border: none;
                border-radius: 8px;
                padding: 8px 6px 6px 6px;
            }}
            QToolButton:hover {{
                background-color: {hover};
            }}
            QToolButton:checked {{
                background-color: {checked_bg};
                color: {checked_fg};
                font-weight: bold;
            }}
            QToolButton:disabled {{
                color: {sep_color};
            }}
            QToolButton#btn_cancel {{
                color: {fg};
            }}
            QToolButton#btn_cancel:hover {{
                background-color: {"#3f1d24" if is_dark else "#fef2f2"};
                color: {"#f87171" if is_dark else "#ef4444"};
            }}
            QToolButton#btn_cancel:disabled {{
                color: {"#475569" if is_dark else "#cbd5e1"};
            }}
            QMenu {{
                background-color: {menu_bg};
                color: {fg};
                border: 1px solid {menu_border};
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 18px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {hover};
            }}
            """
        )
        for sep in self._separators:
            sep.setStyleSheet(f"background-color: {sep_color}; border: none;")
        self._refresh_all_icons()

    def _target_screen(self):
        # Prefer Win32 physical cursor coordinates so multi-monitor + disabled HiDPI picks the active screen.
        if sys.platform == "win32":
            try:
                import win32api
                px, py = win32api.GetCursorPos()
                for s in QApplication.screens():
                    if s.geometry().contains(px, py):
                        return s
            except Exception:
                pass
        return QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()

    def _ensure_topmost(self):
        if sys.platform == "win32":
            try:
                import ctypes
                HWND_TOPMOST = -1
                SWP_NOMOVE = 0x0002
                SWP_NOSIZE = 0x0001
                SWP_SHOWWINDOW = 0x0040
                ctypes.windll.user32.SetWindowPos(
                    int(self.winId()), HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
                )
            except Exception:
                pass

    def show_positioned(self, reposition_to_cursor: bool = False):
        if not self._positioned or reposition_to_cursor:
            screen = self._target_screen()
            if screen is not None:
                self._apply_dpi_scale(screen)
                avail = screen.availableGeometry()
                x = avail.x() + (avail.width() - self.width()) // 2
                y = avail.top() + 36
                self.move(max(avail.left(), x), max(avail.top(), y))
            self._positioned = True
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._ensure_topmost()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancel_capture_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        if not self._allow_close:
            self.quit_requested.emit()
        event.accept()
