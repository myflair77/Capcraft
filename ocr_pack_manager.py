"""On-demand downloader and path resolver for the local offline OCR model pack."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from PyQt6.QtCore import QObject, QUrl, Qt
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from app_version import OCR_PACK_SHA256, OCR_PACK_SIZE, OCR_PACK_URL
from update_service import https_url, sha256_hex

ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
REQUIRED_KIWI_FILES = ('cong.mdl', 'sj.morph', 'default.dict', 'combiningRule.txt')


def get_ocr_pack_dir() -> Path:
    if sys.platform == 'win32':
        base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
        return Path(base) / 'Capcraft' / 'ocr_pack'
    return Path.home() / '.capcraft' / 'ocr_pack'


def _has_valid_ocr_models(model_root: Path) -> bool:
    manifest_path = model_root / 'manifest.json'
    if not manifest_path.is_file():
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for entry in manifest.get('models', {}).values():
            f = model_root / entry['file']
            if not f.is_file() or f.stat().st_size == 0:
                return False
        return True
    except Exception:
        return False


def _has_valid_kiwi_models(model_dir: Path) -> bool:
    return all((model_dir / name).is_file() and (model_dir / name).stat().st_size > 0 for name in REQUIRED_KIWI_FILES)


def resolve_ocr_models_dir() -> Path:
    bundled = ROOT / 'models' / 'ocr'
    if _has_valid_ocr_models(bundled):
        return bundled
    downloaded = get_ocr_pack_dir() / 'models' / 'ocr'
    if _has_valid_ocr_models(downloaded):
        return downloaded
    return downloaded


def resolve_kiwi_model_dir() -> Path | None:
    downloaded = get_ocr_pack_dir() / 'kiwipiepy_model'
    if _has_valid_kiwi_models(downloaded):
        return downloaded
    try:
        from kiwipiepy_model import get_model_path
        p = Path(get_model_path())
        if _has_valid_kiwi_models(p):
            return p
    except Exception:
        pass
    return None


def is_ocr_pack_ready() -> bool:
    models_ok = _has_valid_ocr_models(ROOT / 'models' / 'ocr') or _has_valid_ocr_models(get_ocr_pack_dir() / 'models' / 'ocr')
    kiwi_ok = resolve_kiwi_model_dir() is not None
    return models_ok and kiwi_ok


def extract_ocr_pack_zip(zip_path: Path, dest_dir: Path) -> None:
    """Safely extract models/ocr/* and kiwipiepy_model/* into dest_dir."""
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = Path(info.filename)
            if rel.is_absolute() or '..' in rel.parts:
                continue
            if not rel.parts or rel.parts[0] not in ('models', 'kiwipiepy_model'):
                continue
            target = (dest_root / rel).resolve()
            if not str(target).startswith(str(dest_root)):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, 'r') as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)


class OCRPackDownloader(QObject):
    """Downloads and installs the local OCR pack once on first OCR use."""

    def __init__(self, parent=None, pack_url=None, pack_sha256=None, pack_size=None):
        super().__init__(parent if isinstance(parent, QObject) else None)
        self.pack_url = pack_url or OCR_PACK_URL
        self.pack_sha256 = pack_sha256 or OCR_PACK_SHA256
        self.pack_size = pack_size or OCR_PACK_SIZE
        self.manager = QNetworkAccessManager(self)
        self._reply = None
        self._progress = None
        self._file = None
        self._part_path = None
        self._hasher = None
        self._cancelled = False
        self._pending_callbacks = []

    def ensure_ready(self, on_ready, on_cancel):
        if is_ocr_pack_ready():
            on_ready()
            return
        if self._reply is not None:
            self._pending_callbacks.append((on_ready, on_cancel))
            return
        if not self.pack_url or not self.pack_sha256:
            on_cancel('OCR 모델팩 다운로드 주소가 설정되지 않았습니다.')
            return

        size_hint = f' (약 {self.pack_size})' if self.pack_size else ''
        box = QMessageBox(self.parent())
        box.setWindowTitle('Capcraft 로컬 OCR 모델 설치')
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(
            f'오프라인 OCR 기능을 처음 사용하려면 OCR 모델팩{size_hint}을 1회 다운로드해야 합니다.\n\n'
            '• 한 번 설치하면 이후에는 인터넷 없이 완전 오프라인으로 동작합니다.\n'
            '• 앱을 업데이트할 때도 OCR 모델은 다시 받지 않습니다.\n\n'
            '지금 다운로드하시겠습니까?'
        )
        btn_ok = box.addButton('다운로드', QMessageBox.ButtonRole.AcceptRole)
        box.addButton('취소', QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_ok)
        box.exec()
        if box.clickedButton() is not btn_ok:
            on_cancel('OCR 모델팩 다운로드가 취소되었습니다.')
            return

        self._pending_callbacks = [(on_ready, on_cancel)]
        self._start_download()

    def _cleanup(self, remove_part=False):
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None
        if remove_part and self._part_path is not None:
            try:
                if self._part_path.exists():
                    self._part_path.unlink()
            except OSError:
                pass
        if self._progress is not None:
            try:
                self._progress.close()
                self._progress.deleteLater()
            except Exception:
                pass
            self._progress = None

    def _finish_callbacks(self, ok: bool, error_msg: str = ''):
        callbacks = self._pending_callbacks
        self._pending_callbacks = []
        for on_ready, on_cancel in callbacks:
            if ok:
                on_ready()
            else:
                on_cancel(error_msg)

    def _start_download(self):
        try:
            url = https_url(self.pack_url)
            expected_sha = sha256_hex(self.pack_sha256)
        except ValueError:
            self._finish_callbacks(False, 'OCR 모델팩 다운로드 정보가 올바르지 않습니다.')
            return

        tmp_dir = Path(tempfile.gettempdir()) / 'CapcraftOCRPack'
        try:
            tmp_dir.mkdir(parents=True, exist_ok=True)
            part_path = tmp_dir / 'Capcraft_OCR_Pack_v1.zip.part'
            self._file = open(part_path, 'wb')
        except OSError:
            self._finish_callbacks(False, '임시 폴더에 OCR 모델팩을 저장할 수 없습니다.')
            return

        self._part_path = part_path
        self._hasher = hashlib.sha256()
        self._expected_sha = expected_sha
        self._cancelled = False

        progress = QProgressDialog('로컬 OCR 모델팩을 다운로드하고 있습니다...', '취소', 0, 100, self.parent())
        progress.setWindowTitle('Capcraft OCR 모델 설치')
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.setMinimumDuration(0)
        progress.setValue(0)
        progress.canceled.connect(self._cancel_download)
        progress.show()
        self._progress = progress

        req = QNetworkRequest(QUrl(url))
        req.setTransferTimeout(120000)
        req.setRawHeader(b'Cache-Control', b'no-cache')
        req.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        reply = self.manager.get(req)
        self._reply = reply
        reply.readyRead.connect(lambda: self._on_ready_read(reply))
        reply.downloadProgress.connect(self._on_progress)
        reply.finished.connect(lambda: self._on_finished(reply))

    def _cancel_download(self):
        self._cancelled = True
        if self._reply is not None:
            self._reply.abort()

    def _on_ready_read(self, reply):
        if self._file is None or self._cancelled:
            return
        chunk = bytes(reply.readAll())
        if not chunk:
            return
        try:
            self._file.write(chunk)
            self._hasher.update(chunk)
        except OSError:
            self._cancelled = True
            reply.abort()

    def _on_progress(self, received, total):
        if self._progress is None or self._cancelled:
            return
        mb_recv = received / (1024 * 1024)
        if total > 0:
            pct = min(100, int(received * 100 / total))
            mb_total = total / (1024 * 1024)
            self._progress.setMaximum(100)
            self._progress.setValue(pct)
            self._progress.setLabelText(f'OCR 모델팩 다운로드 중... {mb_recv:.1f} / {mb_total:.1f} MB ({pct}%)')
        else:
            self._progress.setMaximum(0)
            self._progress.setLabelText(f'OCR 모델팩 다운로드 중... {mb_recv:.1f} MB')

    def _on_finished(self, reply):
        self._reply = None
        try:
            if not self._cancelled and reply.error() == QNetworkReply.NetworkError.NoError:
                self._on_ready_read(reply)
                if self._file is not None:
                    self._file.flush()
                    self._file.close()
                    self._file = None

                actual_sha = self._hasher.hexdigest().lower() if self._hasher else ''
                if actual_sha != self._expected_sha:
                    self._cleanup(remove_part=True)
                    self._finish_callbacks(False, 'OCR 모델팩 무결성(SHA-256) 검증에 실패했습니다.')
                    return

                if self._progress is not None:
                    self._progress.setMaximum(0)
                    self._progress.setLabelText('OCR 모델팩 압축을 해제하고 있습니다...')
                    QApplication.processEvents()

                try:
                    extract_ocr_pack_zip(self._part_path, get_ocr_pack_dir())
                except (OSError, ValueError, zipfile.BadZipFile):
                    self._cleanup(remove_part=True)
                    self._finish_callbacks(False, 'OCR 모델팩 압축 해제에 실패했습니다.')
                    return

                self._cleanup(remove_part=True)
                if is_ocr_pack_ready():
                    self._finish_callbacks(True)
                else:
                    self._finish_callbacks(False, 'OCR 모델팩 설치 확인에 실패했습니다.')
            elif self._cancelled:
                self._cleanup(remove_part=True)
                self._finish_callbacks(False, 'OCR 모델팩 다운로드가 취소되었습니다.')
            else:
                self._cleanup(remove_part=True)
                self._finish_callbacks(False, 'OCR 모델팩 다운로드 중 네트워크 오류가 발생했습니다.')
        finally:
            reply.deleteLater()
