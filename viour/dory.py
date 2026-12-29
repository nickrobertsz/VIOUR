"""Dory workers: OpenAI-compatible endpoints from config/workers.json. A worker without an entry there does not exist; VIOUR works without any."""
import json, os, ssl, threading, time, urllib.error, urllib.request
from dataclasses import dataclass
from pathlib import Path
from . import paths
@dataclass
class Worker:
    name: str; url: str; model: str; token_file: str = ''; ca: str = ''; status: str = ''; context: int = 16384; think: str = 'qwen'; local_gpu: bool = False; note: str = ''
    def _open(s, url, body=None, timeout=30):
        h = {'Content-Type': 'application/json'}
        if s.token_file: h['Authorization'] = 'Bearer '+Path(os.path.expanduser(s.token_file)).read_text().strip()
        ctx = ssl.create_default_context(cafile=os.path.expanduser(s.ca) or None) if url.startswith('https') else None
        return urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, h), timeout=timeout, context=ctx)
    def state(s, timeout=6):
        """{'up': bool, 'busy': bool, ...}: never raises."""
        try:
            with s._open(s.status or s.url.rstrip('/')+'/models', timeout=timeout) as r: j = json.load(r)
            return {'up': True, 'busy': bool(j.get('active_requests')), 'loaded': j.get('loaded', s.model), 'raw': j}
        except (OSError, ValueError) as e: return {'up': False, 'busy': False, 'error': str(e)[:200]}
    def chat(s, messages, max_tokens=4096, temperature=0.2, think=False, tools=None, timeout=2400, seed=None, on_text=None):
        """Streams, so the time to the first token is real. Returns text, thinking, tool calls, usage and times."""
        b = {'model': s.model, 'messages': messages, 'temperature': temperature, 'max_tokens': max_tokens, 'stream': True, 'stream_options': {'include_usage': True}, 'chat_template_kwargs': {'enable_thinking': bool(think)}}
        if think: b['think'] = True; b['reasoning_effort'] = think if isinstance(think, str) else 'medium'; b['reasoning_budget_tokens'] = {'low': 400, 'medium': 1024, 'high': 4096}[b['reasoning_effort']]   # Garlic reads the effort, llama.cpp the budget
        if tools: b['tools'] = tools
        if seed is not None: b['seed'] = seed
        t0 = time.monotonic(); first = None; text = []; thoughts = []; calls = {}; usage = {}; timings = {}; why = None
        with s._open(s.url.rstrip('/')+'/chat/completions', b, timeout) as r:
            for line in r:
                if not line.startswith(b'data:'): continue
                d = line[5:].strip()
                if d == b'[DONE]': continue      # read to the end: leaving early crashes this llama-server build
                j = json.loads(d); usage = j.get('usage') or usage; timings = j.get('timings') or timings
                if j.get('error'): raise RuntimeError(str(j['error'])[:300])
                for c in j.get('choices') or []:
                    m = c.get('delta') or {}; why = c.get('finish_reason') or why
                    t = m.get('content'); k = m.get('reasoning_content') or m.get('thinking') or m.get('reasoning')
                    if (t or k or m.get('tool_calls')) and first is None: first = time.monotonic()-t0
                    if t: text.append(t); on_text and on_text(t)
                    if k: thoughts.append(k)
                    for q in m.get('tool_calls') or []:
                        e = calls.setdefault(q.get('index', 0), {'name': '', 'arguments': ''}); f = q.get('function') or {}
                        e['name'] += f.get('name') or ''; e['arguments'] += f.get('arguments') or ''
        total = time.monotonic()-t0
        return {'text': ''.join(text), 'thinking': ''.join(thoughts), 'tool_calls': [calls[k] for k in sorted(calls)], 'usage': usage, 'timings': timings, 'finish': why, 'ttft_s': first if first is not None else total, 'total_s': total}
def workers():
    f = paths.CONFIG/'workers.json'
    if not f.exists(): return {}
    return {k: Worker(name=k, **v) for k, v in json.loads(f.read_text()).items() if not k.startswith('_')}
