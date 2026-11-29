"""Listening Test Kit, the app: the one program a lab PC needs. Double-click it and the control panel opens.

What it does each time it starts:
  1. puts the programs it carries (mpv, ffmpeg, ffprobe, minidsp-rs) first on this process's PATH,
  2. makes the folder "Listening Test Kit" in Documents the first time (your test file, the examples, the panel's
     settings and the admin key live there, so they survive an update of the app),
  3. starts the control panel with that test and opens it in the browser,
  4. shows a small window: open the panel again, silent rehearsal on/off, open the test folder, quit.

The same file runs from the repo, without packaging:   python3 app/launcher.py [--test] [--no-window]
Options:  --test (start in silent rehearsal) · --no-browser · --no-window (no small window: Ctrl+C quits)
          --workspace DIR (instead of Documents/Listening Test Kit) · --port N · anything else goes to the panel
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

FROZEN = getattr(sys, 'frozen', False)
BUNDLE = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent   # kit/, control-panel/, examples/ …
IS_WIN, IS_MAC = os.name == 'nt', sys.platform == 'darwin'
APP_NAME = 'Listening Test Kit'


def tool_dirs(bundle=BUNDLE):
    """The folders with the programs the app carries (the build puts them in tools/)."""
    t = bundle / 'tools' if FROZEN or bundle != BUNDLE else bundle / 'build' / 'app' / 'tools'   # from the repo: fetch_tools.py's
    return [d for d in (t / 'mpv.app' / 'Contents' / 'MacOS', t / 'ffmpeg' / 'bin', t) if d.is_dir()]


def add_tools_to_path(bundle=BUNDLE, env=os.environ):
    dirs = [str(d) for d in tool_dirs(bundle)]
    if dirs:
        env['PATH'] = os.pathsep.join(dirs + [env.get('PATH', '')])
    if sys.platform.startswith('linux') and not os.path.exists('/dev/fuse'):
        env.setdefault('APPIMAGE_EXTRACT_AND_RUN', '1')       # the carried mpv is an AppImage: run it without FUSE
    return dirs


def documents_dir():
    """The user's Documents folder (on Windows the real one, also when OneDrive has moved it)."""
    if IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes
            class GUID(ctypes.Structure):
                _fields_ = [('a', wintypes.DWORD), ('b', wintypes.WORD), ('c', wintypes.WORD), ('d', ctypes.c_ubyte * 8)]
            docs = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(docs), 0, None, ctypes.byref(out)) == 0:
                path = out.value
                ctypes.windll.ole32.CoTaskMemFree(out)
                if path and os.path.isdir(path):
                    return Path(path)
        except (OSError, AttributeError, ValueError):
            pass
    d = Path.home() / 'Documents'
    return d if d.is_dir() else Path.home()


README = """Listening Test Kit: your files
==============================

test.json             your test: tracks, parts, hidden orders, the MiniDSP levels. Change it into your own test
                      (open it in any text editor; it is explained line by line). It starts as the System D example.
examples/             the worked examples the kit comes with, and the files test.json points to (MiniDSP filters,
                      voice cues). Updating the app adds new example files here but never overwrites yours.
admin-key.txt         the deployment's admin key, for solo rounds (paste it in the panel's Solo view).
panel_settings.json   the panel's settings (music folder, output, track starts). Delete it to start over.
panel.log             what the panel did, for when something goes wrong.

The music: the panel looks in the folder you choose in the panel (Setup or Output view), else in
"Music/" next to this file, else in "Music/Listening test" and "Music" in your home folder.
Inside it: Artist / Album / track files, as the test file names them.
"""


def prepare_workspace(ws, bundle=BUNDLE):
    """Make the user's folder the first time, and add example files a newer app brings. Never overwrites."""
    ws = Path(ws)
    ws.mkdir(parents=True, exist_ok=True)
    if not (ws / 'test.json').exists() and (bundle / 'test.json').exists():
        shutil.copy2(bundle / 'test.json', ws / 'test.json')
    src = bundle / 'examples'
    if src.is_dir():
        for f in src.rglob('*'):
            dst = ws / 'examples' / f.relative_to(src)
            if f.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            elif not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
    (ws / 'READ ME.txt').write_text(README, encoding='utf-8')
    return ws


def unquarantine_app():
    """macOS marks a downloaded app as quarantined, file by file. Once the user has chosen to open this app, the
    programs inside it (mpv, ffmpeg, minidsp) must be allowed to run too: clear the mark on this app's own bundle."""
    if IS_MAC and FROZEN:
        app = Path(sys.executable).resolve().parents[2]
        if app.suffix == '.app':
            subprocess.run(['xattr', '-dr', 'com.apple.quarantine', str(app)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def linux_menu_entry(bundle=BUNDLE):
    """Linux: put the app in the desktop's app launcher (once, and again if the app has moved)."""
    if not (FROZEN and sys.platform.startswith('linux')):
        return None
    apps = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'applications'
    entry = apps / 'listening-test-kit.desktop'
    text = ('[Desktop Entry]\nType=Application\nName=Listening Test Kit\nComment=Blind listening tests: the control panel\n'
            f'Exec="{sys.executable}"\nIcon={bundle / "app" / "icon.png"}\nTerminal=false\nCategories=AudioVideo;Audio;Education;\n')
    try:
        if not entry.exists() or entry.read_text(encoding='utf-8') != text:
            apps.mkdir(parents=True, exist_ok=True)
            entry.write_text(text, encoding='utf-8')
        return entry
    except OSError:
        return None


def hide_console_windows():
    """A windowed app on Windows: every ffmpeg or ffprobe it starts would flash a black console window."""
    if not (IS_WIN and FROZEN):
        return
    flag = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
    init = subprocess.Popen.__init__

    def quiet_init(self, *a, **kw):
        kw['creationflags'] = kw.get('creationflags', 0) | flag
        init(self, *a, **kw)
    subprocess.Popen.__init__ = quiet_init


def log_to_file(path):
    """A windowed app has no terminal: what the panel prints goes to panel.log (the previous run's to panel.log.1)."""
    path = Path(path)
    try:
        if path.exists():
            path.replace(path.with_suffix('.log.1'))
        f = open(path, 'w', encoding='utf-8', errors='replace', buffering=1)
    except OSError:
        return None
    sys.stdout = sys.stderr = f
    return f


def main(argv=None):
    ap = argparse.ArgumentParser(prog='listening-test-kit', description=__doc__.split('\n')[0])
    ap.add_argument('--workspace', help='your folder (default: Documents/Listening Test Kit)')
    ap.add_argument('--no-window', action='store_true', help='no small window (the terminal shows the log; Ctrl+C quits)')
    a, rest = ap.parse_known_args(argv)
    ws = Path(a.workspace).expanduser().resolve() if a.workspace else documents_dir() / APP_NAME
    prepare_workspace(ws)
    use_window = not a.no_window
    if (use_window and FROZEN) or sys.stdout is None:       # a windowed app has no terminal to print to
        log_to_file(ws / 'panel.log')
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors='replace')
        except (AttributeError, ValueError):
            pass
    unquarantine_app()
    if use_window:
        linux_menu_entry()                                     # not for test runs (--no-window)
    hide_console_windows()
    print('programs carried by the app:', ', '.join(add_tools_to_path()) or 'none (using the ones installed)', flush=True)

    sys.path.insert(0, str(BUNDLE / 'control-panel'))
    sys.path.insert(0, str(BUNDLE))
    import control_panel as cp
    from kit import __version__
    cp.APP_MODE = True
    cp.LIBRARY_CANDIDATES.insert(0, str(ws / 'Music'))
    cp.SoloLink.KEY_FILE = ws / 'admin-key.txt'
    panel_args = ['--test-file', str(ws / 'test.json'), '--settings', str(ws / 'panel_settings.json'),
                  '--cache', str(ws / 'loudness_cache.json')]
    panel_args += rest                                         # later options win (e.g. --test-file in the smoke test)
    print(f'{APP_NAME} {__version__} · your folder: {ws}', flush=True)

    ui = None
    if use_window:
        try:
            from window import make_window                     # app/window.py (tkinter)
        except ImportError:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            try:
                from window import make_window
            except ImportError as e:                           # no tkinter: the browser page alone (it has Quit)
                print('no window (tkinter missing):', e, flush=True)
                make_window = None
        if make_window:
            ui = make_window(cp, ws, __version__)
    cp.main(panel_args, ui=ui)


if __name__ == '__main__':
    main()
