classify_mt of your last answer is right except one thing: call threads_vec.clear() after the first join, before you start the second group of threads.
classify is wrong: it needs two positions: size_t one = 0, other = count; for pred != 0: index[one++] = i; else: index[other++] = i;
Include <cstdint>, <vector>, <thread>. Never capture pred by value.
