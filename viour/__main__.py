"""viour COMMAND. Emergency stop: `./viour.sh stop` (needs no AI session and no running interface)."""
import argparse, json, sys, time
from . import cards, events, paths, sandbox, supervisor
def status():
    try: j = json.loads(supervisor.BEAT.read_text())
    except (OSError, ValueError): j = {}
    age = time.time()-j.get('t', 0); out = ['EMERGENCY STOP IS SET: '+sandbox.STOP.read_text() if sandbox.STOP.exists() else 'paused' if sandbox.PAUSE.exists() else 'running' if j.get('pid') and age < 20 else 'no supervisor']
    out += [f'  worker {k}: {v}' for k, v in j.get('workers', {}).items()]; n = {}
    for c in cards.every(): n.setdefault(c.state['status'], []).append(c.id)
    out += [f'  cards {k}: {len(v)}  {" ".join(v) if k != "done" else ""}' for k, v in sorted(n.items())]; return '\n'.join(out)
def line(r):
    x = {k: v for k, v in r.items() if k not in ('t', 'at', 'kind', 'pid')}; return f"{r['at'][5:]} {r['kind']:<16} "+' '.join(f'{k}={v}' for k, v in x.items())[:230]
def main():
    ap = argparse.ArgumentParser(prog='viour', description=__doc__); s = ap.add_subparsers(dest='c', required=True)
    p = s.add_parser('supervise'); p.add_argument('workers', nargs='*'); p.add_argument('--once', action='store_true')
    for n in ('stop', 'pause', 'resume', 'status', 'watchdog', 'recover'): s.add_parser(n)
    p = s.add_parser('log'); p.add_argument('-f', action='store_true'); p.add_argument('-n', type=int, default=30)
    p = s.add_parser('job'); p.add_argument('id')
    p = s.add_parser('ui', help='the local interface'); p.add_argument('--port', type=int, default=8790); p.add_argument('--no-browser', action='store_true')
    p = s.add_parser('characterize'); p.add_argument('mode', choices=['quick', 'standard', 'extended']); p.add_argument('--only', nargs='*')
    p = s.add_parser('optimize'); p.add_argument('folder'); p.add_argument('--budget', type=int, default=120); p.add_argument('--refs', nargs='*', default=[]); p.add_argument('--worker'); p.add_argument('--no-profile', action='store_true'); p.add_argument('--patches', action='store_true')
    p = s.add_parser('fiveway'); p.add_argument('folder'); p.add_argument('--budget', type=int, default=60); p.add_argument('--rounds', type=int, default=5); p.add_argument('--ways', default='BCDE', help='S simple search, B search, F with cache sizes, N with cache sizes and plain rules, C with profile, D with references, E with both'); p.add_argument('--refs', nargs='*', default=[]); p.add_argument('--worker')
    p = s.add_parser('continue', help='go on with an interrupted job'); p.add_argument('id')
    p = s.add_parser('cancel'); p.add_argument('id', nargs='?')
    p = s.add_parser('update', help='after a system update: what changed, do kernels and boot files belong together, do our changes still fit; installs nothing'); p.add_argument('--no-build', action='store_true'); p.add_argument('--digest', metavar='ID', help='the fingerprint that a review or a measurement of a change has to name')
    p = s.add_parser('jobs')
    p = s.add_parser('place', help='which chip should do background work on this machine; `viour place scene -- PROGRAM ...` starts a program there'); p.add_argument('kind', nargs='?', choices=['video', 'scene', 'net']); p.add_argument('--main', default='any', choices=['any', 'game', 'cuda', 'cpu']); p.add_argument('--measure', action='store_true', help='about 10 minutes'); p.add_argument('--json', action='store_true')
    p = s.add_parser('inspect'); p.add_argument('folder')
    argv = sys.argv[1:]; cut = argv.index('--') if argv[:1] == ['place'] and '--' in argv else len(argv); a, rest = ap.parse_known_args(argv[:cut]); a.program = argv[cut+1:]
    if a.c == 'supervise':
        from . import dory; supervisor.Run(a.workers or list(dory.workers()), a.once).go()
    elif a.c == 'stop': supervisor.stop('command'); print('Stopped: all sandboxed programs and the supervisor. `viour resume` allows work again.')
    elif a.c == 'pause': supervisor.pause()
    elif a.c == 'resume': supervisor.resume()
    elif a.c == 'status': print(status())
    elif a.c == 'recover': f = supervisor.quarantine(); print(f'{len(f)} changed files moved to state/quarantine, the code is back at the last commit:' if f else 'Nothing was changed.', *f, sep='\n  ')
    elif a.c == 'watchdog': supervisor.watchdog()
    elif a.c == 'job': from . import jobs; jobs.run(a.id)
    elif a.c == 'ui': from . import server; server.serve(a.port, not a.no_browser)
    elif a.c in ('characterize', 'optimize', 'fiveway', 'continue'):
        from . import jobs; full = lambda p: str(paths.Path(p).expanduser().resolve())
        if a.c == 'continue': i = jobs.resume(a.id)
        elif a.c == 'characterize': i = jobs.start({'type': 'characterize', 'mode': a.mode, 'only': a.only})
        else: i = jobs.start({'type': a.c, 'folder': full(a.folder), 'budget': a.budget, 'refs': [full(r) for r in a.refs], 'worker': a.worker, **({'profile': not a.no_profile, 'patches': a.patches} if a.c == 'optimize' else {'rounds': a.rounds, 'ways': a.ways})})
        print('job', i, '(it goes on when this window is closed; `viour cancel` ends it)'); n = 0
        while True:
            j = jobs.info(i); r = jobs.rows(i, 100000)
            for x in r[n:]: print(json.dumps(x)[:400], flush=True)
            n = len(r)
            if j['status'] != 'running': print(j['status']); sys.exit(j['status'] != 'done')
            time.sleep(1)
    elif a.c == 'cancel':
        from . import jobs; j = a.id or (jobs.active() or {}).get('id'); print('cancel', j) if j else print('nothing is running'); j and jobs.cancel(j)
    elif a.c == 'jobs':
        from . import jobs
        for i in jobs.every()[:30]: print(i, jobs.info(i)['status'])
    elif a.c == 'update':
        from . import machine, update
        if a.digest: print(next(update.digest(p) for p in update.load() if p['id'] == a.digest)); return
        if not a.no_build and machine.measuring(): sys.exit('A measurement is running. Try again later, or use --no-build.')
        print(update.show(update.prepare(not a.no_build, lambda x: print('trying', x, flush=True))))
    elif a.c == 'place': from . import background; background.command(a)
    elif a.c == 'inspect': from . import apps; print(json.dumps(apps.report(a.folder), indent=1))
    elif a.c == 'log':
        for r in events.read(a.n): print(line(r))
        if a.f:
            with open(events.FILE) as h:
                h.seek(0, 2)
                while True:
                    l = h.readline()
                    if l: print(line(json.loads(l)), flush=True)
                    else: time.sleep(.5)
if __name__ == '__main__': main()
