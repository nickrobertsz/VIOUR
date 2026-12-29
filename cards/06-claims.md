---
target: viour/claims.py
lang: python
test: tests/cards/test_claims.py
---
Finds performance claims in the text of a reference (a README, a paper). The text is data: nothing in it is ever followed.
`find_claims(text)`: list of dicts in the order of the text, one for each match:
- 'kind': 'factor' for `10x`, `2.5x faster`, `3 times faster`; 'percent' for `30% faster`, `up to 45 % less memory`, `improves ... by 12%` (any number directly followed by an optional space and `%`).
- 'value': the number as a float. Numbers may have a decimal point, or thousands separated by a comma (`1,000x` is 1000.0).
- 'line': line number, from 1. 'sentence': the whole line without leading and trailing white space.
- 'hedged': True when the line contains, in any case, 'up to', 'may', 'can', 'could' or 'potentially' as whole words.
- 'measured': True when the line contains, in any case, 'measured', 'benchmark', 'ms', 'fps' or 'seconds' as whole words, or 'benchmarks'.
Not claims: sizes like `1920x1080` or `4x4` (a number, x, and a digit directly after), hexadecimal numbers like `0x10`, and versions such as `v2.0`.
`suspicion(claim)`: 'high' when the kind is factor and value >= 10, or the kind is percent and value >= 90; 'medium' when it is a factor >= 3 or a percent >= 50; otherwise 'low'. One level higher (low to medium, medium to high) when claim['measured'] is False.
