#!/usr/bin/env python3
"""Does the work survive (1) a context refresh and (2) an agent that dies in the middle of an answer?
Every task starts from the same broken header, so both ways repair the same thing. 'history': the long conversation goes on. 'refresh': a new conversation from the checked package. 'crash': the connection is cut while the agent writes, then the package goes to a new session.
usage: refresh.py WORKER"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2])); W0 = sys.argv[1]; sys.argv = ['run.py', '--worker', W0, '--modes', '', '--out', '/dev/null']
from viour import continuation, dory, paths
from experiments.shared_context import project as P
src = (Path(__file__).parent/'run.py').read_text().split("for mode in a.modes.split(',')")[0].replace('__file__', repr(str(Path(__file__).parent/'run.py'))); exec(src)      # the same turn and test functions
T0 = time.monotonic(); BROKEN = {k: f'```cpp\n#pragma once\n// agent {Agent(k).word}\n#include "types.h"\nnamespace quay {{\n// not finished\n}}\n```' for k in P.TASKS}
out = open(paths.STATE/'context_refresh.jsonl', 'a')
for way in ('history', 'refresh', 'crash'):
    shared = f'(run {time.time():.0f} {way})\n'+RULES+P.spec(20); long = [{'role': 'system', 'content': shared}]
    if way == 'history':       # what a long session looks like: the other tasks were already discussed
        for k in P.TASKS: long += [{'role': 'user', 'content': Agent(k).ask()}, {'role': 'assistant', 'content': BROKEN[k]}]
    for k in P.TASKS:
        ag = Agent(k); v, why = test(k, code_of(BROKEN[k])); fix = f'Agent {ag.word}, that does not work yet:\n{why}\nReturn the complete corrected header.'; t = time.monotonic(); lost = 0
        p = continuation.package(ag.ask(), shared, P.TASKS[k][2], BROKEN[k], fix); msgs = long+[{'role': 'user', 'content': fix}] if way == 'history' else continuation.messages(p, shared)
        if way == 'crash':
            class Cut(Exception): pass
            n = [0]
            def cut(_):
                n[0] += 1
                if n[0] > 40: raise Cut()
            try: W.chat(msgs, max_tokens=1200, temperature=0.0, on_text=cut)
            except Cut: lost = round(time.monotonic()-t, 1)
            assert continuation.problems(p, shared) == []; msgs = continuation.messages(p, shared)
        turn(ag, msgs)
        if not ag.done: msgs = msgs+[{'role': 'assistant', 'content': '(your last header)'}, {'role': 'user', 'content': 'It still fails: '+ag.turns[-1]['why']+'\nReturn the complete corrected header.'}]; turn(ag, msgs)
        r = {'worker': W0, 'way': way, 'task': k, 'passed': ag.done, 'tries': ag.tries, 'seconds': round(time.monotonic()-t, 1), 'lost_s': lost, 'prompt': ag.turns[0]['prompt'], 'cached': ag.turns[0]['cached'], 'facts': ag.turns[-1]['facts'], 'contaminated': any(x['contaminated_by'] for x in ag.turns)}; out.write(json.dumps(r)+'\n'); out.flush(); print(r, flush=True)
