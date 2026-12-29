- `make_ring(0, seed)` underflows at `n - 1`, causing the reported invalid vector access. Add `if (n == 0) return v;` immediately after constructing `v`.
- Include `"rng.h"` and remove the duplicate `mix64`, `unit`, and `task_work` definitions.
- In both sum functions, replace `static_cast<uint64_t>(v[i]) * 3u` with `v[i] * 3u` to preserve required 32-bit overflow.
- In `branchless`, keep the existing mask and replace the remaining loop body with:
```cpp
uint64_t add = sum + (v[i] * 3u);
uint64_t x = sum ^ v[i];
sum = (add & mask) | (x & ~mask);
```
- Keep both `asm` statements in `branchy` unchanged.