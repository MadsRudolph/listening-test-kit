"""Smoke test of the real control panel with the real mpv, on any OS (CI runs it on Windows, macOS and Linux).

    python tools/ci/panel_smoke.py

Makes a 6 s tone with ffmpeg, starts the panel in silent mode (--test: mpv plays to a null output) with a test file
whose only track is that tone, then checks over the panel's HTTP API that the page, the plan and the session script
load, that the track plays (mpv over its IPC: a Unix socket, or a named pipe on Windows) and that it stops.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = 8797


def api(path, body=None, timeout=5):
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', data=None if body is None else json.dumps(body).encode(),
                                 headers={'content-type': 'application/json'}, method='GET' if body is None else 'POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return json.loads(data) if path.startswith('/api/') else data


def wait(what, check, seconds=30):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            last = check()
            if last:
                return last
        except Exception as e:                       # the panel may still be starting
            last = e
        time.sleep(0.3)
    raise SystemExit(f'FAILED: {what} (last: {last})')


def mpv_probe(tmp):
    """Talk to mpv directly, without the panel: start, connect to its IPC, one command, time the reply."""
    import socket
    ipc = rf'\\.\pipe\smoke-mpv-{os.getpid()}' if os.name == 'nt' else str(tmp / 'mpv.sock')
    p = subprocess.Popen([shutil.which('mpv'), '--no-config', '--idle=yes', '--no-video', '--no-terminal', '--ao=null',
                          '--force-window=no', f'--input-ipc-server={ipc}', f'--log-file={tmp / "mpv.log"}'],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    try:
        sys.path.insert(0, str(ROOT / 'control-panel'))
        import control_panel as cp
        for _ in range(200):
            try:
                conn = cp.WinPipeIpc(ipc) if os.name == 'nt' else cp.UnixIpc(ipc)
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise SystemExit('mpv probe: no IPC after 10 s')
        print(f'mpv probe: connected after {time.time() - t0:.2f} s')
        got = {}
        import threading

        def reader():
            for line in conn.lines():
                got.setdefault('first', (time.time(), line[:120]))
                return
        th = threading.Thread(target=reader, daemon=True)
        th.start()
        t1 = time.time()
        conn.sendall(b'{"command": ["get_property", "mpv-version"], "request_id": 1}\n')
        th.join(10)
        if 'first' in got:
            print(f'mpv probe: reply after {got["first"][0] - t1:.2f} s: {got["first"][1]!r}')
        else:
            print('mpv probe: NO reply in 10 s')
        conn.close()
    finally:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        log = tmp / 'mpv.log'
        if os.environ.get('CI') and log.exists():
            print('--- mpv log (last 40 lines) ---')
            print('\n'.join(log.read_text(encoding='utf-8', errors='replace').splitlines()[-40:]))


def main():
    sys.path.insert(0, str(ROOT))
    from kit.setup_pc import find_tools_on_windows
    print('added to PATH:', find_tools_on_windows() or 'nothing needed')
    for tool in ('mpv', 'ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            raise SystemExit(f'FAILED: {tool} is not installed')
    tmp = Path(tempfile.mkdtemp())
    if not os.environ.get('SKIP_MPV_PROBE'):
        mpv_probe(tmp)
    lib = tmp / 'library' / 'Smoke' / 'Test'
    lib.mkdir(parents=True)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6',
                    '-ac', '2', str(lib / 'tone.flac')], check=True)
    test = json.loads(json.dumps({
        'kit': 1, 'test': {'title': 'Smoke test'}, 'settings': {'level': {'label': 'Level', 'unit': 'dB', 'range': [-6, 0]}},
        'design': {'level': 0}, 'sessions': {'seats': [{'id': 'L', 'label': 'Left'}]},
        'tracks': [{'id': 'tone', 'name': 'Track 1', 'file': 'Smoke/Test/tone.flac', 'start': 0, 'length': 4}],
        'parts': [{'id': 'A', 'kind': 'rate', 'tracks': ['tone'], 'questions': ['overall']},
                  {'id': 'B', 'kind': 'blind', 'play': ['tone'], 'questions': ['overall'],
                   'conditions': {'D': {}, 'Q': {'set': {'level': -3}}}, 'samples': ['D', 'Q']}]}))
    (tmp / 'test.json').write_text(json.dumps(test), encoding='utf-8')
    settings = {'library_dir': str(tmp / 'library')}
    (tmp / 'settings.json').write_text(json.dumps(settings), encoding='utf-8')
    log = open(tmp / 'panel.log', 'w', encoding='utf-8')
    proc = subprocess.Popen([sys.executable, str(ROOT / 'control-panel' / 'control_panel.py'), '--test', '--no-browser',
                             '--port', str(PORT), '--test-file', str(tmp / 'test.json'), '--settings', str(tmp / 'settings.json'),
                             '--cache', str(tmp / 'cache.json')], stdout=log, stderr=subprocess.STDOUT,
                            env=dict(os.environ, PANEL_STACK_DUMP='1'))
    try:
        try:
            page = wait('the panel page loads', lambda: api('/'), seconds=60)
        except SystemExit:
            if hasattr(__import__('signal'), 'SIGUSR1'):
                proc.send_signal(__import__('signal').SIGUSR1)       # where is it stuck? (stacks go to panel.log)
                time.sleep(1)
            raise
        assert b'panel_steps.js' in page, 'page'
        assert b'function' in api('/panel_steps.js'), 'panel_steps.js'
        plan = api('/api/plan')
        assert plan['test']['title'] == 'Smoke test', plan['test']
        wait('mpv is running', lambda: api('/api/status')['mpv_ok'])
        api('/api/play', {'tracks': [0], 'label': 'smoke'})
        now = wait('the track plays', lambda: (lambda n: n if n.get('mode') == 'test' and (n.get('elapsed') or 0) > 0.5 else None)(api('/api/status')['now']))
        print(f'playing: {now.get("title")}, {now.get("elapsed"):.1f} s of {now.get("length"):.1f} s')
        api('/api/stop', {})
        wait('the track stops', lambda: api('/api/status')['now'].get('mode') is None)
        devices = api('/api/devices')
        print('devices seen by mpv:', len(devices if isinstance(devices, list) else devices.get('devices', [])))
        print(f'OK on {sys.platform}: page, plan, mpv IPC, play and stop')
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        if os.environ.get('CI'):
            print((tmp / 'panel.log').read_text(encoding='utf-8', errors='replace')[-3000:])


if __name__ == '__main__':
    main()
