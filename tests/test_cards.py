"""All parts written from task cards, as they are now, against their tests in the sandbox. Usage: python3 tests/test_cards.py [CARD ...]"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour import cards, paths
bad = 0
for c in cards.every():
    if sys.argv[1:] and c.id not in sys.argv[1:]: continue
    v, why = cards.check(c, (paths.ROOT/c.target).read_text()); bad += v != 'pass'; print('pass ' if v == 'pass' else 'FAIL ', c.id, '' if v == 'pass' else v+': '+why[:300])
print('failed:', bad); sys.exit(bool(bad))
