---
target: viour/crossover.py
lang: python
test: tests/cards/test_crossover.py
---
Finds where two strategies change places.
`def crossover(compare, low, high, steps=6, log=False)`:
- `compare(x)` returns 'faster', 'slower' or 'inconclusive' for the candidate against the base at the position x (a float). It is expensive: call it at most steps + 2 times.
- First compare at low, then at high. When the two answers are equal, or one of them is 'inconclusive', return {'found': False, 'low': answer at low, 'high': answer at high, 'calls': number of calls}.
- Otherwise narrow the interval [a, b], at most `steps` times: the middle is (a + b) / 2, or sqrt(a * b) when log is True. The same answer as at a: a = middle. The same answer as at b: b = middle. 'inconclusive': stop at once.
- Return {'found': True, 'from': a, 'to': b, 'at': middle of the final interval (by the same rule for the middle; the inconclusive position itself when that ended the search), 'low': answer at low, 'high': answer at high, 'calls': number of calls}.
