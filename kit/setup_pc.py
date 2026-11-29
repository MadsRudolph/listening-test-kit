"""Check the lab PC for what the control panel needs, and say how to install anything missing.

    python3 -m kit setup-pc              # check only; prints the install command for this Linux
    python3 -m kit setup-pc --minidsp    # also the MiniDSP tool (minidsp-rs) for the optional automation

Nothing is installed with sudo by this command: it prints the one command to run.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# tool -> (what it is for, package per package manager)
TOOLS = {
    'mpv':     ('plays the local test tracks', {'pacman': 'mpv', 'apt': 'mpv', 'dnf': 'mpv'}),
    'ffmpeg':  ('measures loudness, cuts the excerpts', {'pacman': 'ffmpeg', 'apt': 'ffmpeg', 'dnf': 'ffmpeg'}),
    'ffprobe': ('reads track lengths', {'pacman': 'ffmpeg', 'apt': 'ffmpeg', 'dnf': 'ffmpeg'}),
    'pactl':   ('finds the audio output', {'pacman': 'libpulse', 'apt': 'pulseaudio-utils', 'dnf': 'pulseaudio-utils'}),
    'busctl':  ('controls Spotify and other players (optional)', {'pacman': 'systemd', 'apt': 'systemd', 'dnf': 'systemd'}),
}
OPTIONAL = {'busctl'}
INSTALL = {'pacman': 'sudo pacman -S --needed {}', 'apt': 'sudo apt install {}', 'dnf': 'sudo dnf install {}'}


def package_manager():
    return next((pm for pm in INSTALL if shutil.which(pm if pm != 'apt' else 'apt-get')), None)


def check(minidsp=False, which=shutil.which, log=print):
    """Returns the list of missing required tools (empty = ready)."""
    ok = sys.version_info >= (3, 9)
    log(f'{"ok " if ok else "NO "} python {sys.version.split()[0]} (3.9 or newer)')
    missing = [] if ok else ['python3']
    for tool, (why, _) in TOOLS.items():
        have = which(tool)
        log(f'{"ok " if have else "-- " if tool in OPTIONAL else "NO "} {tool:8} {why}')
        if not have and tool not in OPTIONAL:
            missing.append(tool)
    if not which('node'):
        log('--  node     only to deploy the phone form (kit deploy) and run its tests')
    if minidsp:
        have = which('minidsp')
        log(f'{"ok " if have else "NO "} minidsp  sets the MiniDSP 2x4 HD over USB (optional automation)')
        if not have:
            missing.append('minidsp')
    pm = package_manager()
    pkgs = sorted({TOOLS[t][1].get(pm, t) for t in missing if t in TOOLS})
    if pkgs:
        log(f'\nInstall: {INSTALL[pm].format(" ".join(pkgs))}' if pm else f'\nInstall these with your package manager: {", ".join(pkgs)}')
    if 'minidsp' in missing:
        log(f'MiniDSP tool: bash {ROOT / "control-panel/minidsp/setup_minidsp.sh"}   (then once, for USB access:'
            f' bash {ROOT / "control-panel/minidsp/setup_minidsp.sh"} --udev, and replug the MiniDSP)')
    if not missing:
        log('\nReady. Start the panel: python3 control-panel/control_panel.py --test   (silent rehearsal)')
    return missing


def install_minidsp():
    return subprocess.call(['bash', str(ROOT / 'control-panel/minidsp/setup_minidsp.sh')])
