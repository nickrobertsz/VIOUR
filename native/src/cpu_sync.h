#include <atomic>
#include <mutex>
#include <vector>
#include <thread>

namespace viour {

inline uint64_t count_atomic(unsigned threads, uint64_t each) {
    unsigned actual_threads = threads ? threads : 1;
    std::atomic<uint64_t> total{0};
    std::vector<std::thread> thread_handles;
    for (unsigned i = 0; i < actual_threads; ++i) {
        thread_handles.emplace_back([&, i] {
            for (uint64_t k = 0; k < each; ++k) {
                total.fetch_add(1, std::memory_order_relaxed);
            }
        });
    }
    for (auto& t : thread_handles) {
        t.join();
    }
    return total.load(std::memory_order_relaxed);
}

inline uint64_t count_mutex(unsigned threads, uint64_t each) {
    unsigned actual_threads = threads ? threads : 1;
    uint64_t total{0};
    std::mutex mtx;
    std::vector<std::thread> thread_handles;
    for (unsigned i = 0; i < actual_threads; ++i) {
        thread_handles.emplace_back([&, i] {
            for (uint64_t k = 0; k < each; ++k) {
                std::lock_guard<std::mutex> lock(mtx);
                ++total;
            }
        });
    }
    for (auto& t : thread_handles) {
        t.join();
    }
    return total;
}

inline uint64_t count_neighbours(unsigned threads, uint64_t each) {
    unsigned actual_threads = threads ? threads : 1;
    std::vector<std::atomic<uint64_t>> counters(actual_threads);
    std::vector<std::thread> tds;
    for (unsigned i = 0; i < actual_threads; ++i) {
        tds.emplace_back([&, i] {
            for (uint64_t k = 0; k < each; ++k) {
                counters[i].fetch_add(1, std::memory_order_relaxed);
            }
        });
    }
    for (auto& t : tds) {
        t.join();
    }
    uint64_t sum = 0;
    for (auto& c : counters) {
        sum += c.load(std::memory_order_relaxed);
    }
    return sum;
}

inline uint64_t count_padded(unsigned threads, uint64_t each) {
    unsigned actual_threads = threads ? threads : 1;
    struct Counter {
        alignas(64) std::atomic<uint64_t> val{0};
    };
    std::vector<Counter> counters(actual_threads);
    std::vector<std::thread> tds;
    for (unsigned i = 0; i < actual_threads; ++i) {
        tds.emplace_back([&, i] {
            for (uint64_t k = 0; k < each; ++k) {
                counters[i].val.fetch_add(1, std::memory_order_relaxed);
            }
        });
    }
    for (auto& t : tds) {
        t.join();
    }
    uint64_t sum = 0;
    for (auto& c : counters) {
        sum += c.val.load(std::memory_order_relaxed);
    }
    return sum;
}

inline uint64_t ping_pong(uint64_t rounds) {
    std::atomic<uint32_t> turn{0};
    std::atomic<uint64_t> count0{0};
    std::atomic<uint64_t> count1{0};
    std::thread t0([&] {
        for (uint64_t r = 0; r < rounds; ++r) {
            while (turn.load(std::memory_order_acquire) != 0) {
                std::this_thread::yield();
            }
            ++count0;
            turn.store(1, std::memory_order_release);
        }
    });
    std::thread t1([&] {
        for (uint64_t r = 0; r < rounds; ++r) {
            while (turn.load(std::memory_order_acquire) != 1) {
                std::this_thread::yield();
            }
            ++count1;
            turn.store(0, std::memory_order_release);
        }
    });
    t0.join();
    t1.join();
    return count0.load(std::memory_order_relaxed) + count1.load(std::memory_order_relaxed);
}

} // namespace viour.