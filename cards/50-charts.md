---
target: ui/charts.mjs
lang: js
test: tests/cards/test_charts.mjs
---
Pure functions that return SVG markup as a string. They never touch the page.
Export five functions:

`esc(t)`: String(t) with & < > " replaced by &amp; &lt; &gt; &quot; .

`fmt(v)`: a number as short text. null, undefined and NaN: '–'. Math.abs(v) >= 1e6: (v / 1e6).toFixed(1) + 'M'. >= 1e4: (v / 1e3).toFixed(1) + 'K'. >= 100: toFixed(0). >= 1 : toFixed(2) . otherwise toFixed(3). After toFixed with decimals (also before the K or M) remove trailing zeros and a trailing dot: 2.50 becomes 2.5, 3.00 becomes 3, 12.0K becomes 12K, 0 becomes 0. toFixed(0) results stay as they are (100 stays 100).

`ticks(lo, hi, n = 5)`: round axis values. step = 10 ** Math.floor(Math.log10((hi - lo) / n)); multiply it by the first m of [1, 2, 5, 10] for which (hi - lo) / (step * m) <= n. Return all multiples of the final step between lo and hi (inclusive, with a tolerance of step * 1e-9), each cleaned with Number(x.toPrecision(12)). When hi <= lo return [lo].

`line({series, xLabel = '', yLabel = '', w = 640, h = 280, zero = false, mark = null})`: series is [{name, points: [[x, y], ...]}]. A chart with a left margin of 56, right 16, top 16, bottom 44.
- When no series has any point return an <svg> with class "chart" that contains the text "No measurements yet".
- x runs from the smallest to the largest x of all points. y runs from the smallest y (0 when zero is true) to the largest y plus 5 % of the range. When a range is 0 use 1 instead.
- The root is `<svg class="chart" viewBox="0 0 W H" role="img" aria-label="...">` (W and H are w and h, the label is yLabel + ' by ' + xLabel, escaped).
- For each y tick a `<line class="grid" ...>` over the plot width and a `<text class="tick" ...>` with fmt(tick); for each x tick only the text. Axis labels in `<text class="axis" ...>`, the y label at x=4, y=11.
- mark, when it is not null, is {y, name}: a `<line class="ref" ...>` over the plot width at that y with a `<text class="tick" ...>` that contains the name and fmt(y). Include mark.y in the y range.
- For series i (from 0) a `<path class="line s{i+1}" d="M...L..." />` with the points sorted by x, coordinates with toFixed(1), and for every point a `<circle class="dot s{i+1}" r="4" ...>` that contains `<title>name: x, y</title>` (name escaped, x and y through fmt).

`bars({rows, unit = '', w = 640, mark = null})`: rows is [{name, value, low, high, note}], horizontal bars from a common zero line at x=190, the plot ends at w - 70. Row height 28, bar height 16, h = rows.length * 28 + 8. The scale runs from 0 to the largest of all value, high and mark.y (1 when that is 0 or there are none).
- Each row: `<text class="name" ...>` with the name, right aligned (text-anchor="end") at x=182; `<path class="bar" ...>` with the bar, containing `<title>`; when low and high are numbers a `<line class="err" ...>` from low to high; `<text class="val" ...>` with fmt(value) + unit after the bar or after the high end.
- A row with value null has no path; its value text is the note, or 'not measured' without a note.
- The root is an <svg> as in line, aria-label "bars". No rows: the same "No measurements yet" picture.
All text that comes from the data goes through esc.
