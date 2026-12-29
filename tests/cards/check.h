#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#define CHECK(c, ...) do { if (!(c)) { std::printf("CHECK failed, line %d: %s\n  ", __LINE__, #c); std::printf(__VA_ARGS__); std::printf("\n"); std::exit(1); } } while (0)
inline bool near(double a, double b, double e = 1e-9) { return std::fabs(a - b) <= e * (1 + std::fabs(b)); }
