"""Put a test online on the course's own Cloudflare account, and fetch its results.

    python3 -m kit deploy examples/system-d/test.json --name system-d-2027        # first time and every update
    python3 -m kit deploy ... --domain listening.example.org                      # on the course's own domain
    python3 -m kit results system-d-2027 -o results.csv                            # the answers, for kit analyze
    python3 -m kit undeploy system-d-2027                                          # remove it, answers included

Needs Node 20+ (wrangler runs through npx) and `npx wrangler login` once, with the course's account.
What `deploy` does, in order (running it again reuses everything that already exists):
  1. checks the test file and builds the plan into a separate build folder (the repo is not touched)
  2. finds or creates the answers store (a KV namespace "<name>-answers")
  3. writes the Worker config: storage, the solo-round Durable Object, the address
  4. deploys the Worker, then sets its admin key (a new random key the first time)
The deployment's state and its admin key live in deployments/<name>.json and deployments/<name>.admin-key
(git-ignored; the key is what opens the results page, so keep it private).
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import urllib.request
from pathlib import Path

from .definition import DefinitionError, build, load, to_js

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / 'deployments'
RE_NAME = re.compile(r'^[a-z][a-z0-9-]{2,50}[a-z0-9]$')
WRANGLER = ['npx', '--yes', 'wrangler@4']


class DeployError(RuntimeError):
    pass


def run(cmd, cwd=None, input=None):
    """Run wrangler (or anything else); returns stdout. Raises DeployError with wrangler's own message."""
    if cmd and cmd[0] == 'npx':                        # npx.cmd on Windows: resolve it, subprocess does not
        cmd = [shutil.which('npx') or 'npx'] + cmd[1:]
    r = subprocess.run(cmd, cwd=cwd, input=input, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode:
        tail = '\n'.join((r.stderr or r.stdout).strip().splitlines()[-8:])
        raise DeployError(f'{" ".join(cmd[3:] if cmd[:3] == WRANGLER else cmd)} failed:\n{tail}')
    return r.stdout


def paths(name):
    return STATE / f'{name}.json', STATE / f'{name}.admin-key'


def load_state(name):
    f, _ = paths(name)
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}


def save_state(name, state):
    STATE.mkdir(exist_ok=True)
    f, _ = paths(name)
    f.write_text(json.dumps(state, indent=1) + '\n', encoding='utf-8')


def admin_key(name, create=False):
    _, k = paths(name)
    if k.exists():
        return k.read_text(encoding='utf-8').strip()
    if not create:
        raise DeployError(f'no admin key for "{name}" ({k}); deploy it from this PC first, or copy the key file here')
    STATE.mkdir(exist_ok=True)
    key = secrets.token_urlsafe(24)
    k.write_text(key + '\n', encoding='utf-8')
    os.chmod(k, 0o600)
    return key


def worker_config(name, kv_id, domain=None):
    """The wrangler config for one deployment (written into the build folder, never into the repo)."""
    cfg = {
        'name': name, 'main': 'src/worker.js', 'compatibility_date': '2026-09-01',
        'assets': {'directory': './public', 'binding': 'ASSETS'},
        'durable_objects': {'bindings': [{'name': 'SOLO', 'class_name': 'SoloRoom'}]},
        'migrations': [{'tag': 'v1', 'new_sqlite_classes': ['SoloRoom']}],
        'kv_namespaces': [{'binding': 'RESP', 'id': kv_id}],
    }
    if domain:
        cfg['routes'] = [{'pattern': domain, 'custom_domain': True}]
        cfg['workers_dev'] = False
    else:
        cfg['workers_dev'] = True
    return cfg


def build_folder(plan, name):
    """A copy of web/ with this test's plan: what gets deployed."""
    out = ROOT / 'build' / name
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / 'web' / 'public', out / 'public')
    (out / 'src').mkdir(parents=True)
    shutil.copy2(ROOT / 'web' / 'src' / 'worker.js', out / 'src' / 'worker.js')
    (out / 'src' / 'plan.js').write_text(to_js(plan), encoding='utf-8')
    return out


def find_kv(title, runner=run):
    for ns in json.loads(runner(WRANGLER + ['kv', 'namespace', 'list']) or '[]'):
        if ns.get('title') == title:
            return ns['id']
    return None


def deploy(test_file, name, domain=None, dry_run=False, runner=run, log=print):
    if not RE_NAME.match(name or ''):
        raise DeployError('--name: 4 to 52 characters, lower-case letters, digits and -, starting with a letter '
                          '(it becomes part of the address, e.g. system-d-2027)')
    test_file = Path(test_file).resolve()
    try:
        plan = build(load(test_file), test_file.parent)
    except DefinitionError as e:
        raise DeployError(f'{test_file.name} has problems; fix them first:\n{e}') from None
    log(f'1/4 test "{plan["test"]["title"]}" checked')
    out = build_folder(plan, name)
    state = load_state(name)
    title = f'{name}-answers'
    if dry_run:
        kv = state.get('kv_id') or '0' * 32
        log('2/4 (dry run) the answers store is not looked up or created')
    else:
        kv = state.get('kv_id') or find_kv(title, runner)
        if not kv:
            runner(WRANGLER + ['kv', 'namespace', 'create', title])
            kv = find_kv(title, runner)
            if not kv:
                raise DeployError(f'the answers store "{title}" was created but cannot be found; run deploy again')
            log(f'2/4 answers store "{title}" created')
        else:
            log(f'2/4 answers store "{title}" found')
    (out / 'wrangler.jsonc').write_text(json.dumps(worker_config(name, kv, domain), indent=1) + '\n', encoding='utf-8')
    log(f'3/4 Worker config written ({"custom domain " + domain if domain else "a workers.dev address"})')
    if dry_run:
        runner(WRANGLER + ['deploy', '--dry-run', '--outdir', str(out / 'dist')], cwd=out)
        log(f'4/4 (dry run) the Worker builds; nothing was uploaded. Folder: {out}')
        return dict(name=name, url=None, dry_run=True)
    text = runner(WRANGLER + ['deploy'], cwd=out)
    urls = re.findall(r'https://[^\s]+', text)
    url = f'https://{domain}' if domain else next((u for u in urls if u.endswith('.workers.dev')), state.get('url'))
    key = admin_key(name, create=True)
    runner(WRANGLER + ['secret', 'put', 'ADMIN_KEY', '--name', name], cwd=out, input=key + '\n')
    save_state(name, dict(state, name=name, kv_id=kv, url=url, domain=domain, test_file=str(test_file),
                          title=plan['test']['title']))
    log(f'4/4 deployed: {url}')
    if url and plan.get('server', '').rstrip('/') != url.rstrip('/'):
        log(f'\nThe test file\'s "server" is {plan.get("server") or "not set"}. Set it to\n  "server": "{url}"\n'
            'so the control panel and the QR code point at this deployment.')
    log(f'\nPhone form:   {url}\nResults page: {url}/results?key=<the key in {_rel(paths(name)[1])}>'
        f'\nControl panel: python3 -m kit panel --test-file {_rel(test_file)} --admin-key {_rel(paths(name)[1])}')
    return dict(name=name, url=url, dry_run=False)


def _rel(p):
    """A path relative to the repo for printing; as it is when that is impossible (another drive on Windows)."""
    try:
        r = os.path.relpath(p, ROOT)
        return str(p) if r.startswith('..') else r
    except ValueError:
        return str(p)


def undeploy(name, runner=run, log=print):
    """Delete the Worker and its answers store, then forget the deployment on this PC. Download the results first."""
    state = load_state(name)
    if not state:
        raise DeployError(f'no deployment "{name}" on this PC (deployments/{name}.json)')
    runner(WRANGLER + ['delete', name], input='y\n')
    log(f'Worker "{name}" deleted')
    if state.get('kv_id'):
        runner(WRANGLER + ['kv', 'namespace', 'delete', '--namespace-id', state['kv_id'], '-y'])
        log(f'answers store deleted')
    for f in paths(name):
        f.unlink(missing_ok=True)
    log('local state and admin key removed')


def results(name, out=None, opener=urllib.request.urlopen):
    """Download the results CSV of a deployment (with its admin key)."""
    state = load_state(name)
    if not state.get('url'):
        raise DeployError(f'no deployment "{name}" on this PC (deployments/{name}.json)')
    key = admin_key(name)
    req = urllib.request.Request(f'{state["url"].rstrip("/")}/results.csv?key={key}', headers={'user-agent': 'listening-test-kit'})
    with opener(req, timeout=30) as r:
        data = r.read()
    if out:
        Path(out).write_bytes(data)
    return data
