# PyInstaller recipe for the app. Run through app/build.py, which fetches the tools first and packages the result.
# On macOS and Linux the tools are copied in afterwards (build.py), so mpv.app / the unpacked AppImage keep their
# own layout (symbolic links included).
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
TOOLS = Path(os.environ.get('LTK_TOOLS', ROOT / 'build' / 'app' / 'tools'))
MAC = sys.platform == 'darwin'
NAME = 'ListeningTestKit'

datas = [
    (str(ROOT / 'control-panel' / 'panel.html'), 'control-panel'),
    (str(ROOT / 'control-panel' / 'panel_steps.js'), 'control-panel'),
    (str(ROOT / 'test.json'), '.'),
    (str(ROOT / 'examples'), 'examples'),
    (str(ROOT / 'check_tones'), 'check_tones'),
    (str(ROOT / 'app' / 'icon.png'), 'app'),
    (str(ROOT / 'LICENSE'), '.'),
]
if sys.platform == 'win32':
    datas.append((str(TOOLS), 'tools'))        # macOS and Linux: build.py copies them in, keeping their links

a = Analysis(
    [str(ROOT / 'app' / 'launcher.py')],
    pathex=[str(ROOT), str(ROOT / 'control-panel'), str(ROOT / 'app')],
    datas=datas,
    hiddenimports=['control_panel', 'window'] + collect_submodules('kit'),
    excludes=['matplotlib', 'numpy', 'PIL', 'pytest'],       # the analysis (kit analyze) is not part of the app
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name=NAME,
    console=False,                       # the app has its own small window; panel.log has what it prints
    icon=str(ROOT / 'app' / 'icon.png'),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)
if MAC:
    app = BUNDLE(
        coll,
        name=f'{NAME}.app',
        icon=str(ROOT / 'app' / 'icon.png'),
        bundle_identifier='io.github.madsrudolph.listening-test-kit',
        version=os.environ.get('LTK_VERSION', '1.0.0'),
        info_plist={
            'CFBundleDisplayName': 'Listening Test Kit',
            'CFBundleName': 'Listening Test Kit',
            'LSMinimumSystemVersion': '15.0',           # the mpv it carries needs macOS 15
            'NSHighResolutionCapable': True,
        },
    )
