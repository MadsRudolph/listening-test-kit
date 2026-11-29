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
    a = ap.parse_args(argv)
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
