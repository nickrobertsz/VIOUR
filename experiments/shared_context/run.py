#!/usr/bin/env python3
"""Which way of sharing a large context lets several Dory agents finish more work per minute?
A one agent, one conversation. B independent sessions, each with its own copy. C several roles in one conversation.
D branches from one shared beginning (the system turn), interleaved. E branches, each finished (with repairs) before the next.
--parallel N sends the first turns of N agents at once (mode D). Results: one JSON line per run in state/shared_context.jsonl"""
import argparse, json, re, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from viour import dory, hints, paths, sandbox
from experiments.shared_context import project as P
RULES = "You write C++20 headers for the project below. Return ONLY the complete header in one ```cpp block. Start with #pragma once. Include every standard header that you use (<cmath> for abs and floor, <algorithm> for sort). Use the numbers of the specification.\n\n"
ap = argparse.ArgumentParser(); ap.add_argument('--worker', default='ps4-fat'); ap.add_argument('--url'); ap.add_argument('--modes', default='A,B,C,D,E'); ap.add_argument('--agents', type=int, default=2); ap.add_argument('--sections', type=int, default=8); ap.add_argument('--parallel', type=int, default=1); ap.add_argument('--repairs', type=int, default=2); ap.add_argument('--tag', default=''); ap.add_argument('--out', default=str(paths.STATE/'shared_context.jsonl')); a = ap.parse_args()
W = dory.workers()[a.worker]
if a.url: W.url = a.url; W.status = ''
def cached(r):
    c = (r['usage'].get('prompt_tokens_details') or {}).get('cached_tokens')
    if c is None and W.status:
        try: c = W.state()['raw']['backend'].get('last_cached_tokens')
        except (KeyError, TypeError): c = None
    return c
def code_of(t):
    b = re.findall(r'```(?:cpp|c\+\+|h)?\s*\n(.*?)```', t, re.S); return max(b, key=len) if b else ''
def test(task, code):
    name = P.TASKS[task][1]
    if not code: return 'compile', 'There was no ```cpp block in the answer.'
    with tempfile.TemporaryDirectory(dir=paths.STATE) as d:
        d = Path(d); (d/'types.h').write_text(P.TYPES); (d/'limits.h').write_text(P.LIMITS); (d/name).write_text(code); (d/'t.cpp').write_text(P.TESTS[task])
        c = sandbox.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-fmax-errors=5', 't.cpp', '-o', 't'], d, 60)
        if not c.ok: return 'compile', hints.explain(c.err[:1500])
        r = sandbox.run(['./t'], d, 10); return ('pass', '') if r.ok else ('test', (r.out+r.err)[:800] or f'exit code {r.code}')
class Agent:
    def __init__(s, task): s.task = task; s.word = {'time': 'HERON', 'price': 'OTTER', 'order': 'BADGER', 'check': 'MARTEN'}[task]; s.msgs = None; s.done = False; s.tries = 0; s.verdict = ''; s.turns = []
    def ask(s): return f"You are agent {s.word}. Your task: {P.TASKS[s.task][0]} Write `// agent {s.word}` as the second line of the header."
def turn(ag, msgs, lock=None):
    stamps = []; t0 = time.monotonic(); r = W.chat(msgs, max_tokens=1200 if ag.tries == 0 else 3000, temperature=0.0, think='low' if ag.tries else False, on_text=lambda t: stamps.append(time.monotonic()))
    code = code_of(r['text']); v, why = test(ag.task, code); ag.tries += 1; ag.done = v == 'pass'; ag.verdict = v
    others = [x for x in ('HERON', 'OTTER', 'BADGER', 'MARTEN') if x != ag.word and x in r['text']]
    ag.turns.append({'agent': ag.word, 'task': ag.task, 'try': ag.tries, 'verdict': v, 'why': why[:300], 'ttft_s': round(r['ttft_s'], 2), 'total_s': round(r['total_s'], 2), 'prompt': r['usage'].get('prompt_tokens'), 'cached': None if a.parallel > 1 and not r['usage'].get('prompt_tokens_details') else cached(r), 'written': r['usage'].get('completion_tokens'), 'contaminated_by': others, 'badge': ag.word in r['text'], 'facts': sum(f in code for f in P.TASKS[ag.task][2])/len(P.TASKS[ag.task][2]), 'first': stamps[0]-T0 if stamps else None, 'last': stamps[-1]-T0 if stamps else None})
    return r['text'], f"That does not work yet:\n{why}\nFind the cause, fix it, and return the complete corrected header."
for mode in a.modes.split(','):
    spec = P.spec(a.sections); ags = [Agent(t) for t in list(P.TASKS)[:a.agents]]; T0 = time.monotonic()
    salt = f"(run {time.time():.0f} {mode})\n"      # nothing may be reused from an earlier run
    shared = [{'role': 'system', 'content': salt+RULES+spec}]
    if mode in 'AC':
        msgs = list(shared)
        def one(ag, text):
            msgs.append({'role': 'user', 'content': text}); t, fix = turn(ag, msgs); msgs.append({'role': 'assistant', 'content': t}); return fix
        if mode == 'A':
            for ag in ags:
                fix = one(ag, ag.ask())
                while not ag.done and ag.tries <= a.repairs: fix = one(ag, fix)
        else:
            fixes = {ag: one(ag, ag.ask()) for ag in ags}
            for _ in range(a.repairs):
                for ag in ags:
                    if not ag.done: fixes[ag] = one(ag, f'Agent {ag.word}: '+fixes[ag])
    else:
        fixes = {}
        for ag in ags: ag.msgs = ([{'role': 'system', 'content': f'{salt}Session of agent {ag.word}.\n'+RULES+spec}] if mode == 'B' else list(shared))+[{'role': 'user', 'content': ag.ask()}]
        def step(ag):
            t, fix = turn(ag, ag.msgs); ag.msgs += [{'role': 'assistant', 'content': t}, {'role': 'user', 'content': fix}]
        if mode == 'E':
            for ag in ags:
                step(ag)
                while not ag.done and ag.tries <= a.repairs: step(ag)
        else:
            for k in range(a.repairs+1):
                todo = [ag for ag in ags if not ag.done]
                for i in range(0, len(todo), a.parallel):
                    th = [threading.Thread(target=step, args=(ag,)) for ag in todo[i:i+a.parallel]]
                    [t.start() for t in th]; [t.join() for t in th]
    wall = time.monotonic()-T0; turns = [t for ag in ags for t in ag.turns]
    iv = sorted((t['first'], t['last']) for t in turns if t['first'] is not None and t['last'] is not None); over = sum(max(0, min(x[1], y[1])-max(x[0], y[0])) for i, x in enumerate(iv) for y in iv[i+1:])
    row = {'time': time.strftime('%F %T'), 'tag': a.tag, 'worker': a.worker, 'mode': mode, 'agents': a.agents, 'parallel': a.parallel, 'sections': a.sections, 'wall_s': round(wall, 1), 'passed': sum(ag.done for ag in ags), 'first_try': sum(ag.done and ag.tries == 1 for ag in ags), 'tasks_per_min': round(sum(ag.done for ag in ags)/wall*60, 3), 'prompt_tokens': sum(t['prompt'] or 0 for t in turns), 'cached_tokens': sum(t['cached'] or 0 for t in turns), 'written': sum(t['written'] or 0 for t in turns), 'writing_overlap_s': round(over, 2), 'contaminated': sum(bool(t['contaminated_by']) for t in turns), 'turns': turns}
    open(a.out, 'a').write(json.dumps(row)+'\n'); print({k: v for k, v in row.items() if k != 'turns'}, flush=True)
    for t in turns: print('   ', t['agent'], t['try'], t['verdict'], 'ttft', t['ttft_s'], 'total', t['total_s'], 'prompt', t['prompt'], 'cached', t['cached'], 'facts', t['facts'], t['contaminated_by'] or '', t['why'][:110].replace('\n', ' | '), flush=True)
