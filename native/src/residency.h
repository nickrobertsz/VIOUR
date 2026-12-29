#pragma once

#include <cstddef>
#include <cstdint>
#include <iterator>
#include <list>
#include <unordered_map>

namespace viour {

struct BlockNode {
    size_t slot = 0;
    uint64_t block = 0;
};

struct Residency {
    explicit Residency(size_t slots);
    struct Answer { size_t slot; bool loaded; int64_t evicted; };
    Answer use(uint64_t block);
    bool has(uint64_t block) const;
    uint64_t hits = 0, misses = 0, evictions = 0;
private:
    size_t slots_ = 0;
    std::list<BlockNode> list_;
    std::unordered_map<uint64_t, std::list<BlockNode>::iterator> map_;
};

inline Residency::Residency(size_t slots) : slots_(slots) {}

inline bool Residency::has(uint64_t block) const {
    return map_.contains(block);
}

inline Residency::Answer Residency::use(uint64_t block) {
    auto it = map_.find(block);
    if (it != map_.end()) {
        ++hits;
        list_.splice(list_.end(), list_, it->second);
        return {it->second->slot, false, -1};
    }
    ++misses;
    if (slots_ == 0) return {0, true, -1};
    if (list_.size() < slots_) {        // slots are never given back, so the lowest free one is the number of used ones
        list_.push_back({list_.size(), block});
        map_.emplace(block, std::prev(list_.end()));
        return {list_.back().slot, true, -1};
    }
    const uint64_t old = list_.front().block;
    map_.erase(old);
    list_.front().block = block;
    list_.splice(list_.end(), list_, list_.begin());
    map_.emplace(block, std::prev(list_.end()));
    ++evictions;
    return {list_.back().slot, true, static_cast<int64_t>(old)};
}

} // namespace viour
