import re

NUM = r'(?<![\w.,])(\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)'
CLAIM = re.compile(NUM + r'(?:(x)(?!\w)|(\s+times\s+faster)|(\s?%))', re.IGNORECASE)
HEDGE = re.compile(r'\b(?:up to|may|can|could|potentially)\b', re.I)
MEASURE = re.compile(r'\b(?:measured|benchmark|ms|fps|seconds|benchmarks)\b', re.I)

def find_claims(text):
    claims = []
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        for m in CLAIM.finditer(line):
            num = m.group(1).replace(',', '')
            value = float(num)
            kind = 'percent' if m.group(4) else 'factor'
            claims.append({
                'kind': kind,
                'value': value,
                'line': line_no,
                'sentence': line,
                'hedged': bool(HEDGE.search(line)),
                'measured': bool(MEASURE.search(line)),
            })
    return claims

def suspicion(claim):
    kind = claim['kind']
    value = claim['value']
    if kind == 'factor' and value >= 10:
        level = 'high'
    elif kind == 'percent' and value >= 90:
        level = 'high'
    elif kind == 'factor' and value >= 3:
        level = 'medium'
    elif kind == 'percent' and value >= 50:
        level = 'medium'
    else:
        level = 'low'
    if not claim['measured']:
        level = 'medium' if level == 'low' else 'high'
    return level


