"""Command line:  python3 -m kit check <test.json>   |   python3 -m kit build <test.json> [-o plan.json]"""
import argparse
import json
import sys
from pathlib import Path

from .definition import DefinitionError, build, load, to_js


def summary(plan):
    t = plan['test']
    lines = [f'{t["title"]}' + (f' · {t["group"]}' if t.get('group') else '') + (f' · {t["course"]}' if t.get('course') else ''),
             f'  {len(plan["tracks"])} tracks, {len(plan["sessions"]["seats"])} seats per session'
             + (', solo rounds possible' if plan['sessions'].get('solo') and any(p['solo'] for p in plan['parts']) else ''),
             '  automation: ' + (', '.join(f'{dev} sets {", ".join(m.get("outputs", {}))}' for dev, m in plan['automation'].items())
                                 or 'none, every change by hand')]
    for p in plan['parts']:
        head = f'  Part {p["id"]} ({p["kind"]})' + ('' if p['enabled'] else ' [off]') + (' [optional]' if p['optional'] else '')
        if p['kind'] == 'rate':
            lines.append(f'{head}: {len(p["items"])} tracks × {len(p["questions"])} questions')
            continue
        by_hand = [c for c, v in p['conditions'].items() if v['by_hand']]
        lines.append(f'{head}: samples {" ".join(p["samples"])}, {len(p["orders"])} order rows'
                     + (' (made by the kit)' if p['orders_generated'] else '')
                     + (f'; by hand: {", ".join(by_hand)}' if by_hand else '; no hand needed')
                     + ('' if p['solo'] else '; not in solo rounds'))
    return '\n'.join(lines)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):               # a Windows console must never crash on "Ω" or "→"
        try:
            stream.reconfigure(errors='replace')
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog='python3 -m kit', description='Check or expand a listening-test definition.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name, text in (('check', 'check a test definition and print a summary'),
                       ('build', 'expand a test definition into the plan the kit runs from')):
        sp = sub.add_parser(name, help=text)
        sp.add_argument('file')
        if name == 'build':
            sp.add_argument('-o', '--out', help='write the plan here (default: print it); a .js name writes an ES module')
    sp = sub.add_parser('analyze', help='numbers, figures and a report from the results CSV (needs matplotlib)')
    sp.add_argument('file'); sp.add_argument('csv')
    sp.add_argument('-o', '--out', default='analysis', help='output folder (default: ./analysis)')
    sp.add_argument('--date', help='only the answers of this day (YYYY-MM-DD)')
    sp = sub.add_parser('sheets', help='printable questionnaire and operator sheet (HTML, print to A4)')
    sp.add_argument('file'); sp.add_argument('-o', '--out', default='sheets', help='output folder (default: ./sheets)')
    sp = sub.add_parser('deploy', help="put the test online on the course's Cloudflare account (needs Node, wrangler login)")
    sp.add_argument('file'); sp.add_argument('--name', required=True, help='the deployment name, e.g. system-d-2027')
    sp.add_argument('--domain', help='a custom domain on that account (default: a workers.dev address)')
    sp.add_argument('--dry-run', action='store_true', help='build and check everything, upload nothing')
    sp = sub.add_parser('results', help="download a deployment's results CSV")
    sp.add_argument('name'); sp.add_argument('-o', '--out', default='results.csv')
    sp = sub.add_parser('undeploy', help='delete a deployment from Cloudflare, answers included (download them first)')
    sp.add_argument('name'); sp.add_argument('--yes', action='store_true', help='do not ask')
    sp = sub.add_parser('setup-pc', help='check the lab PC for what the control panel needs')
    sp.add_argument('--minidsp', action='store_true', help='also the MiniDSP tool (optional automation)')
    sp.add_argument('--install-minidsp', action='store_true', help='download minidsp-rs for this computer into .tools/bin')
    sub.add_parser('panel', help='start the control panel (any options are passed on, e.g. --test)', add_help=False)
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['panel']:                           # everything after "panel" belongs to the control panel
        import subprocess
        return subprocess.call([sys.executable, str(Path(__file__).resolve().parent.parent / 'control-panel' / 'control_panel.py')] + argv[1:])
    a = ap.parse_args(argv)
    if a.cmd in ('deploy', 'results', 'undeploy'):
        from .deploy import DeployError, deploy, results, undeploy
        try:
            if a.cmd == 'undeploy':
                if not a.yes and input(f'Delete "{a.name}" and all its answers from Cloudflare? Type the name to confirm: ').strip() != a.name:
                    print('not deleted'); return 1
                undeploy(a.name)
            elif a.cmd == 'deploy':
                deploy(a.file, a.name, a.domain, a.dry_run)
            else:
                results(a.name, a.out)
                print(f'wrote {a.out}')
        except DeployError as e:
            print(f'kit {a.cmd}: {e}', file=sys.stderr)
            return 1
        return 0
    if a.cmd == 'setup-pc':
        from .setup_pc import check, install_minidsp
        if a.install_minidsp:
            try:
                install_minidsp()
            except Exception as e:
                print(f'kit setup-pc: {e}', file=sys.stderr)
                return 1
        return 1 if check(a.minidsp or a.install_minidsp) else 0
    try:
        plan = build(load(a.file), Path(a.file).resolve().parent)
    except DefinitionError as e:
        print(f'{Path(a.file).name}: {len(e.problems)} problem(s) to fix:\n{e}', file=sys.stderr)
        return 1
    if a.cmd == 'analyze':
        from .analyze import analyze
        lines, files = analyze(plan, a.csv, a.out, a.date)
        print('\n'.join(lines))
        print(f'\nwrote {a.out}/numbers.txt, {", ".join(files)} and report.html')
        return 0
    if a.cmd == 'sheets':
        from .sheets import write_sheets
        for f in write_sheets(plan, a.out):
            print(f'wrote {f}')
        return 0
    if a.cmd == 'check':
        print(summary(plan))
        print('OK')
    else:
        text = json.dumps(plan, indent=1, ensure_ascii=False) + '\n'
        if a.out and a.out.endswith('.js'):
            text = to_js(plan)
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(text, encoding='utf-8')
            print(f'plan written to {a.out}')
        else:
            sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
