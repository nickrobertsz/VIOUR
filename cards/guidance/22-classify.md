Your earlier version gave right results but was not parallel. Do this:
1. Resize index to n first. Count each part in its own thread, capture by reference: [&, t].
2. Join. Then compute for each part two positions, one after the other: first_one[t] = sum of the counts of the parts before t; first_other[t] = total + (start of part t - first_one[t]).
3. Start `threads` threads again. Thread t goes over its own part and writes index[one++] for pred != 0 and index[other++] for the others, with one = first_one[t] and other = first_other[t] in local variables. Join.
Never capture pred by value. Include <cstdint>.
