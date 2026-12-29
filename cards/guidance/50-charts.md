1. `fmt`’s regex cannot match. Replace the return with `return s.replace(/(\.\d*?[1-9])0+(?=[KM]?$)|\.0+(?=[KM]?$)/, '$1');`.
2. `ticks` uses absolute tolerance. Change the loop bound to `x <= hi + step * 1e-9`.
3. `line` reassigns `const` variables. Compute y bounds including `mark.y` before padding, using `range = (maxY - minY) || 1`.
4. Use `X(x) = x0 + (x1 - x0) * (x - minX) / ((maxX - minX) || 1)` for paths, dots and ticks.
5. Generate x ticks with `ticks(minX, maxX)`, skip empty series, and apply `.toFixed(1)` to both path coordinates.
6. Give grid and reference lines `x1="56"` and `x2="${w - 16}"`.
7. Empty SVGs should respect supplied dimensions and the required aria-label.
8. In `bars`, replace `esc(name)` with `esc(r.name)` and parenthesize `(y + 14)` in both text coordinates.
9. Add the missing bottom-left corner before `Z` to make rectangular bars, and nest `<title>` inside each path.
10. Draw error lines horizontally at `y + 14`, scaling low and high into x coordinates using the bar scale.
11. Position value labels after the larger of value and high. Escape `r.valStr` and the unit in titles.