---
target: viour/contributions.py
lang: python
test: tests/cards/test_contributions.py
---
Who did what, from the activity log. An event is a dict with 'kind' and 't' (seconds) and more keys.
`contributions(events)` returns a dict: worker name -> {'done': int, 'blocked': int, 'tries': int, 'first_try': int, 'guided': int, 'refused': int, 'written': int, 'read': int, 'seconds': float, 'cards': [card names done, in order]}.
- 'card.try' (keys worker, card, verdict, seconds, written, prompt): counts in tries; adds seconds, written and prompt (as 'read'); any of these can be None, count None as 0; verdict 'refused' counts in refused.
- 'card.done' (keys worker, card, tries, guided): counts in done and appends the card; tries == 1 and not guided counts in first_try; guided true counts in guided.
- 'card.blocked' (keys worker, card): counts in blocked.
- Other kinds are ignored. A card that is done again by the same worker after a review counts again in done but stands in 'cards' only once.
- seconds is rounded to 1 decimal at the end.
`totals(c)`: takes that result, returns {'done', 'tries', 'written', 'read', 'seconds', 'share'}: sums over all workers (seconds rounded to 1 decimal) and share = {worker: done / all done}, rounded to 3 decimals, 0.0 for everybody when nothing is done.
`table(c)`: a Markdown table, one string without a newline at the end. Header `| Worker | Tasks done | First try | With guidance | Blocked | Tries | Tokens written | Minutes |`, then `|---|---|---|---|---|---|---|---|`, then one row for each worker, sorted by done (largest first), then by name. Minutes = seconds / 60 with one decimal.
