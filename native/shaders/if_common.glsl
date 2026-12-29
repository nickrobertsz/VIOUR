// Shared by all strategies of the IF experiments: the same tasks, the same results, another order of work.
#extension GL_EXT_scalar_block_layout : require
#extension GL_EXT_control_flow_attributes : require
layout(local_size_x_id = 0) in;
layout(binding = 0, scalar) buffer B0 { uint X[]; };
layout(binding = 1, scalar) readonly buffer B1 { uint ITERS[]; };
layout(binding = 2, scalar) readonly buffer B2 { uint PRED[]; };
layout(binding = 3, scalar) writeonly buffer B3 { uint OUT[]; };
layout(binding = 4, scalar) buffer B4 { uint INDEX[]; };
layout(binding = 5, scalar) buffer B5 { uint CTL[]; };     // [0..2] indirect arguments, [3] expensive, [4] cheap, [5] next task, [8..10] second arguments, [11] its count
layout(binding = 6, scalar) buffer B6 { uint QUEUE[]; };
layout(binding = 7, scalar) readonly buffer B7 { uint TABLE[]; };   // for tasks that also read memory
layout(push_constant, scalar) uniform P { uint n, cheap, costly, indexed, mem_mask, bound, batch, odd; } p;
uint step1(uint x) { x = x * 1664525u + 1013904223u; x ^= x >> 13; if (p.mem_mask != 0u) x ^= TABLE[x & p.mem_mask]; return x; }
uint work(uint x, uint it) { for (uint k = 0u; k < it; k++) x = step1(x); return x; }
