"""Turns compiler messages into one plain instruction each. A small model repeats a mistake when it only sees the raw message; a rule that needs no model removes that whole class."""
import re
HEADER = {'cmath': 'abs fabs floor ceil sqrt pow exp log log2 sin cos tan atan2 fmod round lround isnan isfinite isinf hypot fma nearbyint trunc'.split(), 'algorithm': 'sort stable_sort min max clamp nth_element fill copy all_of any_of none_of count_if find_if max_element min_element partial_sort lower_bound upper_bound reverse swap_ranges'.split(), 'numeric': 'accumulate iota inner_product partial_sum gcd'.split(), 'vector': ['vector'], 'string': 'string to_string stoi'.split(), 'cstdint': 'uint8_t uint16_t uint32_t uint64_t int8_t int16_t int32_t int64_t uintptr_t'.split(), 'thread': ['thread', 'this_thread'], 'atomic': 'atomic memory_order_relaxed atomic_thread_fence'.split(), 'mutex': 'mutex lock_guard unique_lock scoped_lock'.split(), 'condition_variable': ['condition_variable'], 'functional': ['function', 'hash'], 'chrono': ['chrono'], 'random': 'mt19937 mt19937_64 uniform_real_distribution uniform_int_distribution normal_distribution'.split(), 'array': ['array'], 'limits': ['numeric_limits'], 'cstdio': 'printf snprintf fopen'.split(), 'cstdlib': 'malloc free aligned_alloc getenv strtod'.split(), 'cstring': 'memcpy memset strlen memcmp'.split(), 'memory': 'unique_ptr make_unique shared_ptr'.split(), 'optional': ['optional'], 'utility': 'pair move swap'.split(), 'map': ['map'], 'unordered_map': ['unordered_map'], 'barrier': ['barrier'], 'bit': ['popcount', 'bit_cast']}
WHERE = {n: h for h, v in HEADER.items() for n in v}
def cpp(err):
    out = []
    for n in re.findall(r"error: ‘(\w+)’ (?:is not a member of ‘std’|was not declared|does not name a type|in namespace ‘std’ does not name)", err)+re.findall(r"‘(\w+)’ in namespace ‘std’", err):
        if n in WHERE: out.append(f'Add this line below #pragma once: #include <{WHERE[n]}>   (std::{n} needs it)')
    if 'narrowing conversion' in err: out.append('Use static_cast for the narrowing conversion that the compiler names.')
    if 'comparison of integer expressions of different signedness' in err: out.append('Give both sides of the comparison the same type (size_t for sizes).')
    for a, b, tail in re.findall(r"error:[^\n]*?(?:to type|assigning to|initializing) [‘']([\w ]+)[’'] (?:from type|from|with an expression of (?:incompatible )?type) [‘']([\w ]+?) ?\*[’']([^\n]*(?:\n[^\n]*)?)", err):
        if a.strip() != b.strip(): continue
        m = re.search(r'\|\s*(.+?[^=!<>])=\s*([^=].*);', tail); out.append('The right side is an address, not a number.'+(f' Write this line exactly so: {m[1].strip()} = *( {m[2].strip()} );' if m else ' To read the number at that address write *( ... ) around the whole address.'))
    # nvcc speaks its own dialect. A model that renames a function and forgets the call sends the same text again, unless somebody points at the line.
    for f, l, n, line in re.findall(r'([\w./]+)\((\d+)\): error: identifier "(\w+)" is undefined\n\s*(\S[^\n]*)', err): out.append(f'Line {l} of {f} still uses `{n}`, which does not exist: `{line.strip()}`. Add one more edit block that changes this line, and keep your other blocks.')
    if re.search(r"\.comp:\d+: '[^']*' :\s+syntax error, unexpected STAR", err): out.append('GLSL has no pointers and no casts with a star. Remove every line and argument with `*` pointers, and write the name of the array itself.')
    for n in dict.fromkeys(re.findall(r"'(\w+)' : cannot be used \(maybe an instance name is needed\)", err)): out.append(f'{n} is the name of a buffer block, not of an array. Write the name of the array inside its braces.')
    if 'unused parameter' in err or 'unused variable' in err: out.append('Remove the unused name (or leave the parameter without a name).')
    return list(dict.fromkeys(out))
def python(err):
    out = [f'Add: import {m}' for m in re.findall(r"NameError: name '(json|os|re|math|random|time|statistics|sqlite3|hashlib|itertools|collections)' is not defined", err)]
    return list(dict.fromkeys(out))
def explain(err, lang='cpp'):
    h = (cpp if lang == 'cpp' else python)(err)
    return err+('\n\nWhat to do:\n- '+'\n- '.join(h) if h else '')
