#pragma once
// Counts the threads that are really created: a helper that ignores its thread count must not pass as parallel.
#include <atomic>
#include <dlfcn.h>
#include <pthread.h>
inline std::atomic<int> threads_made{0};
extern "C" int pthread_create(pthread_t* t, const pthread_attr_t* a, void* (*f)(void*), void* x) noexcept {
    static auto real = reinterpret_cast<int (*)(pthread_t*, const pthread_attr_t*, void* (*)(void*), void*)>(dlsym(RTLD_NEXT, "pthread_create"));
    threads_made++; return real(t, a, f, x);
}
template <class F> int threads_of(F f) { threads_made = 0; f(); return threads_made; }
// with 4 threads asked for: 3 (the caller works too) or 4 new ones
#define CHECK_THREADS(what, call) do { int made = threads_of([&] { call; }); CHECK(made == 3 || made == 4, what ": 4 threads were asked for, but %d were created. The work must be done by std::thread objects that run at the same time and are joined at the end", made); } while (0)
