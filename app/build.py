"""Build the app for the computer this runs on: Windows, macOS or Linux. GitHub Actions runs it on all three
(.github/workflows/app.yml); it also works by hand:

    python -m pip install pyinstaller pillow
    python app/build.py                  # fetch the tools, build, package, then the smoke test of the result

Results in dist/:
  Windows  ListeningTestKit-<version>-windows-x64-setup.exe   (installer: no administrator rights needed)
           ListeningTestKit-<version>-windows-x64.zip         (the same, to unzip and run)
  macOS    ListeningTestKit-<version>-macos-arm64.dmg         (drag the app to Applications)
  Linux    ListeningTestKit-<version>-linux-x86_64.tar.gz     (unpack, run ListeningTestKit)
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'app'))
from fetch_tools import fetch, norm_arch, norm_os  # noqa: E402
from kit import __version__  # noqa: E402

NAME = 'ListeningTestKit'
DIST, WORK = ROOT / 'dist', ROOT / 'build' / 'pyinstaller'


def run(cmd, **kw):
    print('$', ' '.join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def mac_finish(app, tools):
    """Put the tools into the .app (Resources/tools, reached from Frameworks like PyInstaller's own data) and sign
    the whole app again (ad hoc: no Apple developer account), so macOS on Apple silicon lets every program run."""
    res = app / 'Contents' / 'Resources' / 'tools'
    if res.exists():
        shutil.rmtree(res)
    run(['ditto', tools, res])                       # ditto keeps mpv.app's signature and attributes
    link = app / 'Contents' / 'Frameworks' / 'tools'
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(Path('..') / 'Resources' / 'tools')
    for f in ('ffmpeg', 'ffprobe', 'minidsp'):
        if (res / f).exists():
            run(['codesign', '--force', '--sign', '-', res / f])
    run(['codesign', '--force', '--sign', '-', app])
    run(['codesign', '--verify', '--verbose', app])


def package(osname, arch, version):
    tag = f'{NAME}-{version}-{osname}-{"x64" if osname == "windows" and arch == "x86_64" else arch}'
    out = []
    if osname == 'windows':
        folder = DIST / NAME
        z = DIST / f'{tag}.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for f in sorted(folder.rglob('*')):
                if f.is_file():
                    zf.write(f, Path(NAME) / f.relative_to(folder))
        out.append(z)
        iscc = shutil.which('iscc') or next((str(p) for p in (Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Inno Setup 6' / 'ISCC.exe',
                                                               Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Inno Setup 6' / 'ISCC.exe') if p.exists()), None)
        if iscc:
            run([iscc, f'/DAppVersion={version}', f'/DSourceDir={folder}', f'/DOutDir={DIST}', f'/DOutName={tag}-setup',
                 ROOT / 'app' / 'installer.iss'])
            out.append(DIST / f'{tag}-setup.exe')
        else:
            print('Inno Setup (iscc) not found: no installer, only the zip', flush=True)
    elif osname == 'macos':
        stage = WORK / 'dmg'
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        run(['ditto', DIST / f'{NAME}.app', stage / 'Listening Test Kit.app'])
        (stage / 'Applications').symlink_to('/Applications')
        dmg = DIST / f'{tag}.dmg'
        if dmg.exists():
            dmg.unlink()
        run(['hdiutil', 'create', '-volname', 'Listening Test Kit', '-srcfolder', stage, '-format', 'UDZO', '-ov', dmg])
        out.append(dmg)
    else:
        tgz = DIST / f'{tag}.tar.gz'
        run(['tar', '-czf', tgz, '-C', DIST, NAME])
        out.append(tgz)
    return out


def app_executable(osname):
    if osname == 'macos':
        return DIST / f'{NAME}.app' / 'Contents' / 'MacOS' / NAME
    return DIST / NAME / (f'{NAME}.exe' if osname == 'windows' else NAME)


def tools_in_app(osname):
    if osname == 'macos':
        return DIST / f'{NAME}.app' / 'Contents' / 'Resources' / 'tools'
    return DIST / NAME / '_internal' / 'tools'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--skip-fetch', action='store_true', help='use the tools already in build/app/tools')
    ap.add_argument('--no-smoke', action='store_true', help='do not run the smoke test of the built app')
    a = ap.parse_args()
    osname, arch = norm_os(), norm_arch()
    version = os.environ.get('LTK_VERSION', __version__)
    tools = ROOT / 'build' / 'app' / 'tools'
    if not (a.skip_fetch and tools.exists()):
        fetch(osname, arch, tools)
    for d in (DIST / NAME, DIST / f'{NAME}.app'):
        if d.exists():
            shutil.rmtree(d)
    run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--distpath', DIST, '--workpath', WORK,
         ROOT / 'app' / 'listening-test-kit.spec'], env=dict(os.environ, LTK_TOOLS=str(tools), LTK_VERSION=version))
    if osname == 'macos':
        mac_finish(DIST / f'{NAME}.app', tools)
    elif osname == 'linux':
        shutil.copytree(tools, DIST / NAME / '_internal' / 'tools', symlinks=True)
    if not a.no_smoke:
        run([sys.executable, ROOT / 'tools' / 'ci' / 'panel_smoke.py', '--app', app_executable(osname),
             '--tools', tools_in_app(osname)])
    for f in package(osname, arch, version):
        print(f'built {f}  ({f.stat().st_size / 1e6:.0f} MB)', flush=True)


if __name__ == '__main__':
    main()
