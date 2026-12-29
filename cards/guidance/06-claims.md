The negative lookbehind `(?<![\w.,])` in `NUM` prevents matching `20%` immediately after a comma.
Change it to `(?<![\w.])` by removing the comma.
Keep `(?:,\d{3})+` unchanged so thousands separators still work.
No other changes are needed to pass the supplied tests.