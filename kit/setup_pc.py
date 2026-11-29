"""Check the lab PC (Windows, macOS or Linux) for what the control panel needs, and say how to install anything missing.

    python -m kit setup-pc              # check only; prints the install command for this computer
    python -m kit setup-pc --minidsp    # also the MiniDSP tool (minidsp-rs) for the optional automation:
                                        #   downloads the right build for this computer into .tools/bin/

Nothing is installed with administrator rights by this command: it prints the one command to run.
"""
import io
import os
import platform
import shutil
import stat
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_BIN = ROOT / '.tools' / 'bin'                 # git-ignored; the control panel looks here too
MINIDSP_VERSION = 'v0.1.12'
MINIDSP_URL = 'https://github.com/mrene/minidsp-rs/releases/download/{v}/{asset}'
IS_WIN, IS_MAC, IS_LINUX = os.name == 'nt', sys.platform == 'darwin', sys.platform.startswith('linux')

# tool -> (what it is for, package per package manager); `linux_only` tools are optional elsewhere
TOOLS = {
    'mpv':     ('plays the local test tracks', {'pacman': 'mpv', 'apt': 'mpv', 'dnf': 'mpv', 'brew': 'mpv', 'choco': 'mpv'}),
    'ffmpeg':  ('measures loudness, cuts the excerpts', {'pacman': 'ffmpeg', 'apt': 'ffmpeg', 'dnf': 'ffmpeg', 'brew': 'ffmpeg', 'choco': 'ffmpeg'}),
    'ffprobe': ('reads track lengths (comes with ffmpeg)', {'pacman': 'ffmpeg', 'apt': 'ffmpeg', 'dnf': 'ffmpeg', 'brew': 'ffmpeg', 'choco': 'ffmpeg'}),
    'pactl':   ('shows the system sound output (Linux)', {'pacman': 'libpulse', 'apt': 'pulseaudio-utils', 'dnf': 'pulseaudio-utils'}),
    'busctl':  ('controls Spotify and other players (Linux)', {'pacman': 'systemd', 'apt': 'systemd', 'dnf': 'systemd'}),
}
LINUX_ONLY = {'pactl', 'busctl'}
OPTIONAL = {'pactl', 'busctl'}                       # the panel works without them (no system-volume readout, no Spotify)
INSTALL = {'pacman': 'sudo pacman -S --needed {}', 'apt': 'sudo apt install {}', 'dnf': 'sudo dnf install {}',
           'brew': 'brew install {}', 'choco': 'choco install -y {}   (in an administrator PowerShell)'}
HOW_TO_GET = {'brew': 'Homebrew: https://brew.sh', 'choco': 'Chocolatey: https://chocolatey.org/install'}


def _windows_install_dirs():
    """Where Chocolatey, Scoop, winget and the installers put mpv and ffmpeg on Windows."""
    env = os.environ.get
    pats = [(env('ChocolateyInstall') or r'C:\ProgramData\chocolatey', ['bin', r'lib\*\tools', r'lib\*\tools\*', r'lib\*\tools\*\bin']),
            (env('USERPROFILE', ''), [r'scoop\shims']),
            (env('LOCALAPPDATA', ''), [r'Microsoft\WinGet\Links', r'Microsoft\WinGet\Packages\*\*\bin', r'Programs\mpv*', r'Programs\mpv*\*']),
            (env('ProgramFiles', r'C:\Program Files'), ['mpv*', r'mpv*\*', r'ffmpeg*\bin', 'MPV Player'])]
    for base, globs in pats:
        if base:
            for g in globs:
                yield from Path(base).glob(g)


def find_tools_on_windows(names=('mpv', 'ffmpeg', 'ffprobe')):
    """A tool installed in this session is not on the PATH of a terminal opened before: find it in the usual install
    folders and add its folder to this process's PATH (the panel's child processes inherit it). Windows only."""
    if not IS_WIN:
        return []
    added = []
    for name in names:
        if shutil.which(name):
            continue
        for d in _windows_install_dirs():
            if (d / f'{name}.exe').is_file():
                os.environ['PATH'] = str(d) + os.pathsep + os.environ.get('PATH', '')
                added.append(str(d))
                break
    return added


def package_manager(which=None):
    which = which or shutil.which
    if IS_WIN:
        return 'choco'
    if IS_MAC:
        return 'brew'
    return next((pm for pm in ('pacman', 'apt', 'dnf') if which(pm if pm != 'apt' else 'apt-get')), None)


def minidsp_exe(which=None):
    """The minidsp CLI: on the PATH, or the copy setup-pc --minidsp downloaded."""
    found = (which or shutil.which)('minidsp')
    if found:
        return found
    local = TOOLS_BIN / ('minidsp.exe' if IS_WIN else 'minidsp')
    return str(local) if local.exists() else None


def minidsp_asset(system=None, machine=None):
    """The minidsp-rs release file for this computer, or None if there is no build for it."""
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    arm = machine in ('arm64', 'aarch64')
    if system == 'Windows':
        return None if arm else 'minidsp.x86_64-pc-windows-msvc.zip'
    if system == 'Darwin':
        return 'minidsp.arm64-apple-darwin.tar.gz' if arm else 'minidsp.x86_64-apple-darwin.tar.gz'
    if system == 'Linux':
        return 'minidsp.aarch64-unknown-linux-gnu.tar.gz' if arm else 'minidsp.x86_64-unknown-linux-gnu.tar.gz'
    return None


def install_minidsp(log=print, opener=urllib.request.urlopen):
    """Download minidsp-rs (https://github.com/mrene/minidsp-rs, Apache-2.0) into .tools/bin. Returns the path."""
    asset = minidsp_asset()
    if not asset:
        raise RuntimeError(f'minidsp-rs has no ready-made build for {platform.system()} {platform.machine()}; '
                           'build it from https://github.com/mrene/minidsp-rs (cargo build --release --bin minidsp)')
    url = MINIDSP_URL.format(v=MINIDSP_VERSION, asset=asset)
    log(f'downloading {url}')
    with opener(urllib.request.Request(url, headers={'user-agent': 'listening-test-kit'}), timeout=60) as r:
        data = r.read()
    name = 'minidsp.exe' if IS_WIN else 'minidsp'
    TOOLS_BIN.mkdir(parents=True, exist_ok=True)
    target = TOOLS_BIN / name
    if asset.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            member = next(m for m in z.namelist() if Path(m).name == name)
            target.write_bytes(z.read(member))
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as t:
            member = next(m for m in t.getmembers() if m.isfile() and Path(m.name).name == name)
            target.write_bytes(t.extractfile(member).read())
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    log(f'installed {target}')
    return target


def check(minidsp=False, which=None, log=print):
    """Returns the list of missing required tools (empty = ready)."""
    if which is None:
        find_tools_on_windows()
    which = which or shutil.which
    ok = sys.version_info >= (3, 9)
    py = 'py' if IS_WIN else 'python3'
    log(f'{"ok " if ok else "NO "} python {sys.version.split()[0]} (3.9 or newer)')
    missing = [] if ok else ['python3']
    for tool, (why, _) in TOOLS.items():
        if tool in LINUX_ONLY and not IS_LINUX:
            continue
        have = which(tool)
        log(f'{"ok " if have else "-- " if tool in OPTIONAL else "NO "} {tool:8} {why}')
        if not have and tool not in OPTIONAL:
            missing.append(tool)
    if not IS_LINUX:
        log('--  streams  Spotify and other players can only be controlled on Linux; use local files here')
    if not which('node'):
        log('--  node     only to deploy from the terminal (kit deploy) and run the server tests')
    if minidsp:
        have = minidsp_exe(which)
        log(f'{"ok " if have else "NO "} minidsp  sets the MiniDSP 2x4 HD over USB (optional automation)')
        if not have:
            missing.append('minidsp')
    pm = package_manager(which)
    pkgs = sorted({TOOLS[t][1].get(pm, t) for t in missing if t in TOOLS})
    if pkgs:
        if pm:
            log(f'\nInstall: {INSTALL[pm].format(" ".join(pkgs))}')
            if pm in HOW_TO_GET and not which(pm):
                log(f'  (first install {HOW_TO_GET[pm]})')
        else:
            log(f'\nInstall these with your package manager: {", ".join(pkgs)}')
    if 'minidsp' in missing:
        log(f'MiniDSP tool: {py} -m kit setup-pc --install-minidsp   (downloads minidsp-rs into .tools/bin)')
        if IS_LINUX:
            log(f'  then once, for USB access: bash {ROOT / "control-panel/minidsp/setup_minidsp.sh"} --udev, and replug the MiniDSP')
    if not missing:
        log(f'\nReady. Start the panel: {py} -m kit panel --test   (silent rehearsal)')
    return missing
