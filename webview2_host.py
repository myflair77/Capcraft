"""Lightweight Windows Edge WebView2 host widget for PyQt6 (replaces 430MB PyQt6-WebEngine)."""
from __future__ import annotations

import ctypes
from ctypes import POINTER, Structure, WINFUNCTYPE, byref, c_double, c_int, c_long, c_uint32, c_ulong, c_void_p, c_wchar_p, cast
import json
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, QUrl, Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget

HRESULT = c_long
ULONG = c_ulong
LPVOID = c_void_p
LPCWSTR = c_wchar_p
LPWSTR = c_wchar_p
BOOL = c_int


class RECT(Structure):
    _fields_ = [("left", c_long), ("top", c_long), ("right", c_long), ("bottom", c_long)]


class GUID(Structure):
    _fields_ = [
        ("Data1", c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class EventRegistrationToken(Structure):
    _fields_ = [("value", ctypes.c_int64)]


_ole32 = ctypes.windll.ole32 if sys.platform == "win32" else None
if _ole32 is not None:
    _ole32.CoTaskMemFree.argtypes = [c_void_p]
    _ole32.CoTaskMemFree.restype = None


def _co_task_mem_free(ptr):
    if _ole32 is not None and ptr:
        _ole32.CoTaskMemFree(ptr)


def _vcall(com_ptr: c_void_p, index: int, restype, *argtypes_and_vals):
    argtypes = argtypes_and_vals[0::2]
    vals = argtypes_and_vals[1::2]
    vtbl = cast(com_ptr, POINTER(POINTER(c_void_p))).contents
    fn_type = WINFUNCTYPE(restype, c_void_p, *argtypes)
    fn = fn_type(vtbl[index])
    return fn(com_ptr, *vals)


def _com_release(com_ptr):
    if com_ptr:
        try:
            _vcall(com_ptr, 2, ULONG)
        except Exception:
            pass


def _make_com_handler(invoke_argtypes, py_callback):
    """Build a minimal COM callback object implementing IUnknown + Invoke."""
    QI_FN = WINFUNCTYPE(HRESULT, c_void_p, POINTER(GUID), POINTER(c_void_p))
    ADDREF_FN = WINFUNCTYPE(ULONG, c_void_p)
    RELEASE_FN = WINFUNCTYPE(ULONG, c_void_p)
    INVOKE_FN = WINFUNCTYPE(HRESULT, c_void_p, *invoke_argtypes)

    class _Vtbl(Structure):
        _fields_ = [
            ("QueryInterface", QI_FN),
            ("AddRef", ADDREF_FN),
            ("Release", RELEASE_FN),
            ("Invoke", INVOKE_FN),
        ]

    class _Obj(Structure):
        _fields_ = [("lpVtbl", POINTER(_Vtbl))]

    refcount = [1]

    def _qi(this, riid, ppv):
        if ppv:
            ppv[0] = this
            refcount[0] += 1
            return 0
        return -2147467261  # E_POINTER

    def _addref(this):
        refcount[0] += 1
        return refcount[0]

    def _release(this):
        refcount[0] = max(0, refcount[0] - 1)
        return refcount[0]

    def _invoke(this, *args):
        try:
            py_callback(*args)
        except Exception as exc:
            print(f"[WebView2] handler error: {exc}")
        return 0

    vtbl = _Vtbl(QI_FN(_qi), ADDREF_FN(_addref), RELEASE_FN(_release), INVOKE_FN(_invoke))
    obj = _Obj(ctypes.pointer(vtbl))
    ptr = ctypes.cast(ctypes.pointer(obj), c_void_p)
    # Return tuple to keep vtbl, obj, and callbacks alive for the lifetime of the host.
    return ptr, (obj, vtbl, _qi, _addref, _release, _invoke)


def find_webview2_loader() -> Path | None:
    candidates = []
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates.append(base / "vendor" / "webview2" / "WebView2Loader.dll")
        candidates.append(base / "WebView2Loader.dll")
    here = Path(__file__).resolve().parent
    candidates.append(here / "vendor" / "webview2" / "WebView2Loader.dll")
    for p in candidates:
        if p.is_file():
            return p
    return None


def is_webview2_available() -> bool:
    if sys.platform != "win32":
        return False
    return find_webview2_loader() is not None


class WebView2Page(QObject):
    """QWebEnginePage-compatible facade."""

    windowCloseRequested = pyqtSignal()

    def __init__(self, widget: "WebView2Widget"):
        super().__init__(widget)
        self._widget = widget

    def runJavaScript(self, script: str, *args):
        callback = None
        if args:
            last = args[-1]
            if callable(last):
                callback = last
        self._widget.execute_script(script, callback)

    def setWebChannel(self, channel):
        if channel is not None and hasattr(channel, "_registered_objects"):
            for name, obj in channel._registered_objects.items():
                self._widget.register_backend(name, obj)


class WebView2Channel(QObject):
    """QWebChannel-compatible shim for WebView2."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._registered_objects = {}

    def registerObject(self, name: str, obj: QObject):
        self._registered_objects[name] = obj


class _DummySettings:
    def setAttribute(self, *_args, **_kwargs):
        pass


class WebView2Widget(QWidget):
    """Embeds Microsoft Edge WebView2 inside a PyQt6 QWidget."""

    loadFinished = pyqtSignal(bool)

    def __init__(self, parent=None, user_data_dir: str | None = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)

        self._page = WebView2Page(self)
        self._settings = _DummySettings()
        self._zoom = 1.0
        self._pending_url: str | None = None
        self._pending_scripts: list[tuple[str, object]] = []
        self._backends: dict[str, QObject] = {}
        self._connected_signals: set[tuple[str, str]] = set()
        self._keepalive: list = []

        self._env_ptr = None
        self._controller_ptr = None
        self._webview_ptr = None
        self._ready = False

        if user_data_dir:
            self._user_data_dir = user_data_dir
        else:
            local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
            self._user_data_dir = str(Path(local_app) / "Capcraft" / "WebView2Data")

        QTimer.singleShot(0, self._init_webview2)

    def page(self) -> WebView2Page:
        return self._page

    def settings(self):
        return self._settings

    def zoomFactor(self) -> float:
        if self._controller_ptr:
            z = c_double(self._zoom)
            if _vcall(self._controller_ptr, 7, HRESULT, POINTER(c_double), byref(z)) == 0:
                self._zoom = z.value
        return self._zoom

    def setZoomFactor(self, factor: float):
        self._zoom = float(factor)
        if self._controller_ptr:
            _vcall(self._controller_ptr, 8, HRESULT, c_double, c_double(self._zoom))

    def setUrl(self, url):
        url_str = url.toString() if isinstance(url, QUrl) else str(url)
        self._pending_url = url_str
        if self._ready and self._webview_ptr:
            _vcall(self._webview_ptr, 5, HRESULT, LPCWSTR, url_str)

    def register_backend(self, name: str, backend_obj: QObject):
        self._backends[name] = backend_obj
        for sig_name in ("ocr_finished", "ocr_retry", "ocr_formatted"):
            key = (name, sig_name)
            if key in self._connected_signals:
                continue
            sig = getattr(backend_obj, sig_name, None)
            if sig is not None and hasattr(sig, "connect"):
                sig.connect(lambda *args, s=sig_name: self._emit_signal_to_js(s, list(args)))
                self._connected_signals.add(key)

    def _emit_signal_to_js(self, signal_name: str, args: list):
        if not self._ready or not self._webview_ptr:
            return
        payload = json.dumps({"type": "signal", "signal": signal_name, "args": args}, ensure_ascii=False)
        _vcall(self._webview_ptr, 32, HRESULT, LPCWSTR, payload)

    def _post_json_to_js(self, obj: dict):
        if not self._ready or not self._webview_ptr:
            return
        payload = json.dumps(obj, ensure_ascii=False)
        _vcall(self._webview_ptr, 32, HRESULT, LPCWSTR, payload)

    def execute_script(self, script: str, callback=None):
        if not self._ready or not self._webview_ptr:
            self._pending_scripts.append((script, callback))
            return
        if callback is None:
            _vcall(self._webview_ptr, 29, HRESULT, LPCWSTR, script, c_void_p, None)
            return

        holder = []

        def _on_script_done(hr, result_ptr):
            try:
                val = None
                if hr == 0 and result_ptr:
                    raw = ctypes.wstring_at(result_ptr)
                    try:
                        val = json.loads(raw)
                    except Exception:
                        val = raw
                callback(val)
            finally:
                if holder and holder[0] in self._keepalive:
                    self._keepalive.remove(holder[0])

        cb_ptr, keep = _make_com_handler([HRESULT, c_void_p], _on_script_done)
        holder.append(keep)
        self._keepalive.append(keep)
        _vcall(self._webview_ptr, 29, HRESULT, LPCWSTR, script, c_void_p, cb_ptr)

    def _sync_bounds(self):
        if not self._controller_ptr:
            return
        w = max(1, int(self.width()))
        h = max(1, int(self.height()))
        rect = RECT(0, 0, w, h)
        _vcall(self._controller_ptr, 6, HRESULT, RECT, rect)
        _vcall(self._controller_ptr, 4, HRESULT, BOOL, 1 if self.isVisible() else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_bounds()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_bounds()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._controller_ptr:
            _vcall(self._controller_ptr, 4, HRESULT, BOOL, 0)

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)

    def dispose(self):
        if self._controller_ptr:
            try:
                _vcall(self._controller_ptr, 24, HRESULT)  # Close
            except Exception:
                pass
            _com_release(self._controller_ptr)
            self._controller_ptr = None
        if self._webview_ptr:
            _com_release(self._webview_ptr)
            self._webview_ptr = None
        if self._env_ptr:
            _com_release(self._env_ptr)
            self._env_ptr = None
        self._ready = False
        self._keepalive.clear()

    def _init_webview2(self):
        loader_path = find_webview2_loader()
        if loader_path is None:
            print("[WebView2] WebView2Loader.dll not found")
            return
        try:
            Path(self._user_data_dir).mkdir(parents=True, exist_ok=True)
            loader = ctypes.WinDLL(str(loader_path))
            create_env = loader.CreateCoreWebView2EnvironmentWithOptions
            create_env.argtypes = [LPCWSTR, LPCWSTR, c_void_p, c_void_p]
            create_env.restype = HRESULT
        except Exception as exc:
            print(f"[WebView2] failed to load WebView2Loader.dll: {exc}")
            return

        hwnd = int(self.winId())

        def _on_controller_created(hr, controller_ptr):
            if hr != 0 or not controller_ptr:
                print(f"[WebView2] controller creation failed: hr={hr:#x}")
                return
            self._controller_ptr = c_void_p(controller_ptr)
            _vcall(self._controller_ptr, 1, ULONG)  # AddRef

            wv_ptr = c_void_p()
            hr2 = _vcall(self._controller_ptr, 25, HRESULT, POINTER(c_void_p), byref(wv_ptr))
            if hr2 != 0 or not wv_ptr.value:
                print(f"[WebView2] get_CoreWebView2 failed: hr={hr2:#x}")
                return
            self._webview_ptr = wv_ptr

            # Enable script & web messages
            settings_ptr = c_void_p()
            if _vcall(self._webview_ptr, 3, HRESULT, POINTER(c_void_p), byref(settings_ptr)) == 0 and settings_ptr.value:
                _vcall(settings_ptr, 4, HRESULT, BOOL, 1)  # put_IsScriptEnabled
                _vcall(settings_ptr, 6, HRESULT, BOOL, 1)  # put_IsWebMessageEnabled
                _com_release(settings_ptr)

            # Register WebMessageReceived handler
            msg_ptr, msg_keep = _make_com_handler([c_void_p, c_void_p], self._on_web_message_received)
            self._keepalive.append(msg_keep)
            tok1 = EventRegistrationToken()
            _vcall(self._webview_ptr, 34, HRESULT, c_void_p, msg_ptr, POINTER(EventRegistrationToken), byref(tok1))

            # Register NavigationCompleted handler
            nav_ptr, nav_keep = _make_com_handler([c_void_p, c_void_p], self._on_navigation_completed)
            self._keepalive.append(nav_keep)
            tok2 = EventRegistrationToken()
            _vcall(self._webview_ptr, 15, HRESULT, c_void_p, nav_ptr, POINTER(EventRegistrationToken), byref(tok2))

            self._ready = True
            self._sync_bounds()
            if abs(self._zoom - 1.0) > 1e-4:
                self.setZoomFactor(self._zoom)
            if self._pending_url:
                _vcall(self._webview_ptr, 5, HRESULT, LPCWSTR, self._pending_url)
            if self._pending_scripts:
                queued = self._pending_scripts
                self._pending_scripts = []
                for js, cb in queued:
                    self.execute_script(js, cb)

        def _on_env_created(hr, env_ptr):
            if hr != 0 or not env_ptr:
                print(f"[WebView2] environment creation failed: hr={hr:#x}")
                return
            self._env_ptr = c_void_p(env_ptr)
            _vcall(self._env_ptr, 1, ULONG)  # AddRef
            ctrl_cb_ptr, ctrl_keep = _make_com_handler([HRESULT, c_void_p], _on_controller_created)
            self._keepalive.append(ctrl_keep)
            _vcall(self._env_ptr, 3, HRESULT, c_void_p, c_void_p(hwnd), c_void_p, ctrl_cb_ptr)

        env_cb_ptr, env_keep = _make_com_handler([HRESULT, c_void_p], _on_env_created)
        self._keepalive.append(env_keep)
        hr = create_env(None, self._user_data_dir, None, env_cb_ptr)
        if hr != 0:
            print(f"[WebView2] CreateCoreWebView2EnvironmentWithOptions failed: hr={hr:#x}")

    def _on_navigation_completed(self, _sender, _args):
        self.loadFinished.emit(True)

    def _on_web_message_received(self, _sender, args_ptr):
        if not args_ptr:
            return
        raw_ptr = c_void_p()
        hr = _vcall(c_void_p(args_ptr), 4, HRESULT, POINTER(c_void_p), byref(raw_ptr))
        if hr != 0 or not raw_ptr.value:
            return
        try:
            raw_json = ctypes.wstring_at(raw_ptr.value)
        finally:
            _co_task_mem_free(raw_ptr.value)

        try:
            msg = json.loads(raw_json)
            if isinstance(msg, str):
                msg = json.loads(msg)
        except Exception:
            return
        if not isinstance(msg, dict):
            return
        if msg.get("type") == "window_close":
            QTimer.singleShot(0, self._page.windowCloseRequested.emit)
            return
        if msg.get("type") != "call":
            return

        req_id = msg.get("id")
        obj_name = msg.get("object") or "pyBackend"
        method_name = msg.get("method")
        call_args = msg.get("args") or []
        backend = self._backends.get(obj_name)
        if backend is None or not method_name:
            if req_id is not None:
                self._post_json_to_js({"type": "reply", "id": req_id, "result": None})
            return

        fn = getattr(backend, method_name, None)
        if not callable(fn):
            if req_id is not None:
                self._post_json_to_js({"type": "reply", "id": req_id, "result": None})
            return

        # Defer invocation slightly via QTimer so re-entrant capture loops don't block COM callback
        def _invoke():
            try:
                res = fn(*call_args)
            except Exception as exc:
                print(f"[WebView2] backend.{method_name} error: {exc}")
                res = None
            if req_id is not None:
                self._post_json_to_js({"type": "reply", "id": req_id, "result": res})

        QTimer.singleShot(0, _invoke)
