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
    for n in ('stop', 'pause', 'resume', 'status', 'watchdog'): s.add_parser(n)
    p = s.add_parser('log'); p.add_argument('-f', action='store_true'); p.add_argument('-n', type=int, default=30)
    a, rest = ap.parse_known_args()
    if a.c == 'supervise':
        from . import dory; supervisor.Run(a.workers or list(dory.workers()), a.once).go()
    elif a.c == 'stop': supervisor.stop('command'); print('Stopped: all sandboxed programs and the supervisor. `viour resume` allows work again.')
    elif a.c == 'pause': supervisor.pause()
    elif a.c == 'resume': supervisor.resume()
    elif a.c == 'status': print(status())
    elif a.c == 'watchdog': supervisor.watchdog()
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
