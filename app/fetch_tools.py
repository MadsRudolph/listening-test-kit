"""Download the programs the app carries (mpv, ffmpeg, ffprobe, minidsp-rs) for one OS into a tools folder.

    python app/fetch_tools.py                       # this computer's OS and processor, into build/app/tools
    python app/fetch_tools.py --os windows --arch x86_64 --out build/app/tools

All are ready-made builds published by the projects themselves (or, for ffmpeg, by the builders FFmpeg links to):
  mpv         https://github.com/mpv-player/mpv/releases (Windows, macOS) ·
              https://github.com/pkgforge-dev/mpv-AppImage (Linux: one AppImage, runs on any distribution)
  ffmpeg      https://github.com/BtbN/FFmpeg-Builds (Windows, Linux; the LGPL builds) ·
              https://ffmpeg.martin-riedl.de (macOS)
  minidsp-rs  https://github.com/mrene/minidsp-rs/releases
THIRD-PARTY.txt in the tools folder says which file came from where, its SHA-256 and its licence.
"""
import argparse
import hashlib
import io
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kit.setup_pc import MINIDSP_URL, MINIDSP_VERSION, minidsp_asset  # noqa: E402

MPV = 'v0.42.0'
MPV_URL = 'https://github.com/mpv-player/mpv/releases/download/{v}/{asset}'
MPV_ASSETS = {('windows', 'x86_64'): 'mpv-{v}-x86_64-pc-windows-msvc.zip',
              ('windows', 'arm64'): 'mpv-{v}-aarch64-pc-windows-msvc.zip',
              ('macos', 'arm64'): 'mpv-{v}-macos-15-arm.zip',
              ('macos', 'x86_64'): 'mpv-{v}-macos-15-intel.zip'}
MPV_APPIMAGE_TAG = 'v0.42.0@2026-11-07_1794059289'
MPV_APPIMAGE = 'https://github.com/pkgforge-dev/mpv-AppImage/releases/download/{tag}/mpv-v0.42.0-anylinux-{arch}.AppImage'
FFMPEG_SERIES = 'n8.1'                      # BtbN's stable release branch builds, refreshed daily
FFMPEG_BTBN = {('windows', 'x86_64'): 'win64-lgpl-shared', ('windows', 'arm64'): 'winarm64-lgpl-shared',
               ('linux', 'x86_64'): 'linux64-lgpl-shared', ('linux', 'arm64'): 'linuxarm64-lgpl-shared'}
FFMPEG_MAC = 'https://ffmpeg.martin-riedl.de/redirect/latest/macos/{arch}/release/{tool}.zip'

LICENCES = {
    'mpv': 'GPL-2.0-or-later (this build). Source: https://github.com/mpv-player/mpv/tree/{v}',
    'ffmpeg': 'LGPL-2.1-or-later (Windows, Linux: the "lgpl" builds; macOS: see https://ffmpeg.martin-riedl.de). '
              'Source: https://ffmpeg.org/download.html and the build scripts of the builder named above',
    'minidsp-rs': 'Apache-2.0, by Mathieu Rene and contributors. Source: https://github.com/mrene/minidsp-rs',
}


def norm_arch(machine=None):
    m = (machine or platform.machine()).lower()
    return 'arm64' if m in ('arm64', 'aarch64') else 'x86_64'


def norm_os(system=None):
    s = (system or platform.system()).lower()
    return {'darwin': 'macos'}.get(s, s)


def get(url, log):
    log(f'  downloading {url}')
    req = urllib.request.Request(url, headers={'user-agent': 'listening-test-kit-build', 'accept': '*/*'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read(), r.geturl()


def btbn_asset(flavour, log):
    """The current file name of BtbN's daily 'latest' build of the stable series for this flavour."""
    data, _ = get('https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/tags/latest', log)
    for a in json.loads(data)['assets']:
        n = a['name']
        if n.startswith(f'ffmpeg-{FFMPEG_SERIES}-latest-{flavour}-') and n.endswith(('.zip', '.tar.xz')):
            return a['browser_download_url']
    raise RuntimeError(f'no BtbN build {FFMPEG_SERIES} {flavour}')


def make_exec(p):
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def fetch(osname, arch, out, log=print):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    record = []

    def note(name, url, data, files):
        record.append((name, url, hashlib.sha256(data).hexdigest(), files))

    # ---- mpv ----
    if osname == 'linux':
        url = MPV_APPIMAGE.format(tag=urllib.parse.quote(MPV_APPIMAGE_TAG, safe=''), arch='aarch64' if arch == 'arm64' else 'x86_64')
        data, _ = get(url, log)
        img = out / 'mpv.AppImage'
        img.write_bytes(data)
        make_exec(img)
        if norm_os() == 'linux' and norm_arch() == arch:
            # Unpacked now, so the app never needs FUSE to mount it (an AppImage started without FUSE can hang):
            # tools/mpv-app is the AppImage's folder, tools/mpv a two-line script that starts its AppRun.
            subprocess.run([str(img), '--appimage-extract'], cwd=out, check=True, timeout=600,
                           stdout=subprocess.DEVNULL, env=dict(os.environ, APPIMAGE_EXTRACT_AND_RUN='1'))
            (out / 'squashfs-root').rename(out / 'mpv-app')
            img.unlink()
            (out / 'mpv').write_text('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/mpv-app/AppRun" "$@"\n')
            make_exec(out / 'mpv')
            note('mpv', url, data, ['mpv-app/ (the AppImage, unpacked)', 'mpv'])
        else:
            img.rename(out / 'mpv')
            note('mpv', url, data, ['mpv'])
    else:
        url = MPV_URL.format(v=MPV, asset=MPV_ASSETS[(osname, arch)].format(v=MPV))
        data, _ = get(url, log)
        z = zipfile.ZipFile(io.BytesIO(data))
        if osname == 'windows':
            files = [n for n in z.namelist() if n.lower().endswith(('mpv.exe', '.dll'))]
            for n in files:
                (out / Path(n).name).write_bytes(z.read(n))
            note('mpv', url, data, [Path(n).name for n in files])
        else:                                    # macOS: mpv.app inside a tar.gz inside the zip; the system tar
            inner = next(n for n in z.namelist() if n.endswith('.tar.gz'))       # keeps the code signatures
            tgz = out / 'mpv.tar.gz'
            tgz.write_bytes(z.read(inner))
            subprocess.run(['tar', 'xzf', str(tgz), '-C', str(out)], check=True)
            tgz.unlink()
            note('mpv', url, data, ['mpv.app'])

    # ---- ffmpeg + ffprobe ----
    if osname == 'macos':
        for tool in ('ffmpeg', 'ffprobe'):
            data, real = get(FFMPEG_MAC.format(arch='arm64' if arch == 'arm64' else 'amd64', tool=tool), log)
            z = zipfile.ZipFile(io.BytesIO(data))
            n = next(n for n in z.namelist() if Path(n).name == tool)
            (out / tool).write_bytes(z.read(n))
            make_exec(out / tool)
            note(tool, real, data, [tool])
    else:
        url = btbn_asset(FFMPEG_BTBN[(osname, arch)], log)
        data, _ = get(url, log)
        files = []
        if url.endswith('.zip'):                 # Windows, shared: ffmpeg.exe + ffprobe.exe + the FFmpeg DLLs
            z = zipfile.ZipFile(io.BytesIO(data))
            for n in z.namelist():
                name = Path(n).name
                if '/bin/' in n and (name in ('ffmpeg.exe', 'ffprobe.exe') or name.endswith('.dll')):
                    (out / name).write_bytes(z.read(n))
                    files.append(name)
        else:                                    # Linux, shared: ffmpeg/bin/{ffmpeg,ffprobe} find ffmpeg/lib by their
            (out / 'ffmpeg' / 'bin').mkdir(parents=True)      # rpath ($ORIGIN/../lib); a third of the static size
            (out / 'ffmpeg' / 'lib').mkdir()
            with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as t:
                for m in t.getmembers():
                    name = Path(m.name).name
                    if m.isfile() and '/bin/' in m.name and name in ('ffmpeg', 'ffprobe'):
                        (out / 'ffmpeg' / 'bin' / name).write_bytes(t.extractfile(m).read())
                        make_exec(out / 'ffmpeg' / 'bin' / name)
                        files.append(name)
                    soname = re.match(r'(lib\w+\.so\.\d+)\.\d+\.\d+$', name)
                    if m.isfile() and '/lib/' in m.name and soname:      # stored under the name the programs ask for
                        (out / 'ffmpeg' / 'lib' / soname.group(1)).write_bytes(t.extractfile(m).read())
        if not {'ffmpeg', 'ffprobe'} <= {f.removesuffix('.exe') for f in files}:
            raise RuntimeError(f'ffmpeg/ffprobe not found in {url}')
        note('ffmpeg', url, data, files)

    # ---- minidsp-rs ----
    asset = minidsp_asset({'windows': 'Windows', 'macos': 'Darwin', 'linux': 'Linux'}[osname], arch)
    if asset:
        url = MINIDSP_URL.format(v=MINIDSP_VERSION, asset=asset)
        data, _ = get(url, log)
        name = 'minidsp.exe' if osname == 'windows' else 'minidsp'
        if asset.endswith('.zip'):
            z = zipfile.ZipFile(io.BytesIO(data))
            (out / name).write_bytes(z.read(next(m for m in z.namelist() if Path(m).name == name)))
        else:
            with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as t:
                m = next(m for m in t.getmembers() if m.isfile() and Path(m.name).name == name)
                (out / name).write_bytes(t.extractfile(m).read())
            make_exec(out / name)
        note('minidsp-rs', url, data, [name])

    lines = ['Programs carried by Listening Test Kit, unmodified, as published by their projects.',
             'Each is a separate program the app starts; each keeps its own licence.', '']
    for name, url, sha, files in record:
        lic = LICENCES['ffmpeg' if name == 'ffprobe' else name].format(v=MPV)
        lines += [f'{name}: {", ".join(files)}', f'  from    {url}', f'  sha256  {sha}', f'  licence {lic}', '']
    (out / 'THIRD-PARTY.txt').write_text('\n'.join(lines), encoding='utf-8')
    log(f'tools for {osname} {arch} in {out}:')
    for f in sorted(out.iterdir()):
        size = sum(x.stat().st_size for x in f.rglob('*') if x.is_file()) if f.is_dir() else f.stat().st_size
        log(f'  {f.name:28} {size / 1e6:7.1f} MB')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--os', default=norm_os(), choices=['windows', 'macos', 'linux'])
    ap.add_argument('--arch', default=norm_arch(), choices=['x86_64', 'arm64'])
    ap.add_argument('--out', default=str(ROOT / 'build' / 'app' / 'tools'))
    a = ap.parse_args()
    fetch(a.os, a.arch, a.out)


if __name__ == '__main__':
    main()
