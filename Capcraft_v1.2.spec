# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs
from pathlib import Path
import sys
sys.path.insert(0, SPECPATH)
from scripts.prepare_release_resources import prepare
resources = prepare(Path(SPECPATH))
ocr_data, ocr_bins, ocr_imports = collect_all('rapidocr')
ocr_data += [('natural-pens.js', '.')]
ocr_data += [('line-anchors.js', '.')]
ocr_data += [('shape-pens.js', '.')]
ocr_data += [('stroke-effects.js', '.')]
ocr_data += [('smart-guides.js', '.')]
ocr_data += [('webview2-bridge.js', '.')]
ort_data, ort_bins, ort_imports = collect_all('onnxruntime')
kiwi_data, kiwi_bins, kiwi_imports = collect_all('kiwipiepy')
ocr_data += kiwi_data
ocr_bins += kiwi_bins
ocr_imports += kiwi_imports

a = Analysis(
    ['main.py'],
    pathex=[str(resources)],
    binaries=ocr_bins + ort_bins + collect_dynamic_libs('uiautomation'),
    datas=[
        ('index.html', '.'),
        (str(resources / 'icon.ico'), '.'),
        (str(resources / 'licenses'), 'licenses'),
        ('LICENSE', '.'),
        ('SOURCE_CODE.md', '.'),
        ('vendor', 'vendor'),
        ('popout-quality.js', '.'),
        ('presentation-refresh.js', '.'),
        ('ocr-ui.js', '.'),
    ] + ocr_data + ort_data,
    hiddenimports=['_guide_resource', 'PyQt6.QtNetwork'] + ocr_imports + ort_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['scripts/frozen_diagnostics.py'],
    excludes=[
        'PyQt6.QtWebEngineWidgets',
        'PyQt6.QtWebEngineCore',
        'PyQt6.QtWebChannel',
        'PyQt6.QtQuick',
        'PyQt6.QtQuickWidgets',
        'PyQt6.QtQuick3D',
        'PyQt6.QtQml',
        'PyQt6.QtOpenGL',
        'PyQt6.QtOpenGLWidgets',
        'PyQt6.QtPositioning',
        'PyQt6.QtPdf',
        'PyQt6.QtMultimedia',
        'PyQt6.QtMultimediaWidgets',
        'PyQt6.QtDesigner',
        'PyQt6.QtHelp',
        'PyQt6.QtSql',
        'PyQt6.QtTest',
        'lingua',
        'kiwipiepy_model',
    ],
    noarchive=False,
    optimize=0,
)

# 1. Never redistribute non-system ICU DLLs
# 2. Exclude unused FFmpeg video codec DLL from OpenCV (~29MB) and unused Qt WebEngine/Quick/SoftwareGL DLLs
_DROP_BIN_EXACT = {'icuuc.dll', 'icuin.dll', 'icu.dll', 'opengl32sw.dll'}
_DROP_BIN_PREFIXES = (
    'opencv_videoio_ffmpeg',
    'qt6webengine',
    'qt6quick',
    'qt6qml',
    'qt6pdf',
    'qt6shadertools',
    'qt6positioning',
    'qt6multimedia',
    'qtwebengineprocess',
)
a.binaries = [
    entry for entry in a.binaries
    if Path(entry[0]).name.lower() not in _DROP_BIN_EXACT
    and not Path(entry[0]).name.lower().startswith(_DROP_BIN_PREFIXES)
]

# 3. Trim unused Qt translations/resources (keep only Korean/English)
_KEEP_QM = {'qt_ko.qm', 'qtbase_ko.qm', 'qt_en.qm', 'qtbase_en.qm'}
def _keep_data(entry):
    dest = str(entry[0]).replace('\\', '/').lower()
    if '/qt6/translations/' in dest or dest.startswith('pyqt6/qt6/translations/'):
        return Path(dest).name in _KEEP_QM
    if '/qt6/resources/' in dest or '/qt6/qml/' in dest:
        return False
    return True

a.datas = [entry for entry in a.datas if _keep_data(entry)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Capcraft v1.3.1',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(resources / 'icon.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Capcraft v1.3.1',
)
