Two changes in your last version, the rest is right:
1. `steps` uses `yield`, so its result is empty after it was read once, and the inner loop finds nothing the second time. Build a list in `steps` with append and `return` that list.
2. `apply` returns None for a change that is in `seen`, and None is appended to the result. Append a change only when `key({**best, **change}) not in seen`.
