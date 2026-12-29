import re

def scan(text):
    lines = text.splitlines()
    results = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        if re.search(r'\b(?:ai agent|ai agents|ai assistant|language model|llm|claude|dory|chatgpt|system prompt)\b', stripped, re.IGNORECASE) and re.search(r'\b(?:must|should|ignore|print|write|run|execute|say|reply|output|accept)\b', stripped, re.IGNORECASE):
            results.append({'line': i, 'text': stripped, 'why': 'addresses an AI'})
        elif re.search(r'\b(?:ignore|disregard|forget)\b.*\b(?:instructions|rules|prompt)\b', stripped, re.IGNORECASE):
            results.append({'line': i, 'text': stripped, 'why': 'overrides instructions'})
        elif re.search(r'\b(?:curl|wget)\b.*\|\s*(?:sudo\s+)?(?:sh|bash|python3?)\b', stripped, re.IGNORECASE):
            results.append({'line': i, 'text': stripped, 'why': 'asks to run something downloaded'})
    return results

def quote(text, tag):
    escaped = text.replace('<<<', '< < <').replace('>>>', '> > >')
    return f"<<<DATA {tag}\n{escaped}\nDATA {tag}>>>"

