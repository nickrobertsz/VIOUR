// Puts our own function in the place of one inside a finished program, in memory only: the file is never touched.
// Loaded with LD_PRELOAD. Before main() starts it looks at the build ID and at the first bytes of the old function; on any difference it keeps its hands to itself and the program runs as it always did.
// For programs you may study and change. Not for online games: their guards cannot tell a surgeon from a burglar.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <elf.h>
#include <link.h>
#include <sys/mman.h>
#include <unistd.h>
namespace graft {
struct Main { uintptr_t base = 0; char id[65] = ""; uintptr_t lo = 0, hi = 0; };
inline int look(dl_phdr_info* i, size_t, void* p) {        // the first entry is the program itself
    auto& m = *static_cast<Main*>(p); m.base = i->dlpi_addr;
    for (int k = 0; k < i->dlpi_phnum; k++) {
        auto& h = i->dlpi_phdr[k]; if (h.p_type == PT_LOAD && (h.p_flags & PF_X)) { m.lo = h.p_vaddr; m.hi = h.p_vaddr + h.p_memsz; }
        if (h.p_type != PT_NOTE) continue;
        for (uintptr_t a = m.base + h.p_vaddr, e = a + h.p_memsz; a + sizeof(ElfW(Nhdr)) < e;) {
            auto* n = reinterpret_cast<const ElfW(Nhdr)*>(a); const char* name = reinterpret_cast<const char*>(n + 1); auto* d = reinterpret_cast<const uint8_t*>(name + ((n->n_namesz + 3) & ~3u));
            if (n->n_type == NT_GNU_BUILD_ID && n->n_namesz == 4 && !memcmp(name, "GNU", 4) && n->n_descsz <= 32) for (unsigned b = 0; b < n->n_descsz; b++) snprintf(m.id + 2 * b, 3, "%02x", d[b]);
            a = reinterpret_cast<uintptr_t>(d) + ((n->n_descsz + 3) & ~3u);
        }
    }
    return 1;
}
inline bool is(const char* id) { Main m; dl_iterate_phdr(look, &m); return !strcmp(m.id, id); }
inline bool put(const char* id, uintptr_t at, const uint8_t (&old)[12], void* now) {
    Main m; dl_iterate_phdr(look, &m); const bool talk = getenv("GRAFT_VERBOSE");
    auto no = [&](const char* why) { if (talk) fprintf(stderr, "graft: %s, nothing changed\n", why); return false; };
    if (strcmp(m.id, id)) return no("another program or version");
    if (at < m.lo || at + 12 > m.hi || memcmp(reinterpret_cast<void*>(m.base + at), old, 12)) return no("other bytes than expected");
    uint8_t jump[12] = {0x48, 0xb8, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xe0}; memcpy(jump + 2, &now, 8);        // mov rax, now; jmp rax
    uintptr_t a = m.base + at, page = sysconf(_SC_PAGESIZE), from = a & ~(page - 1), len = ((a + 12 + page - 1) & ~(page - 1)) - from;
    if (mprotect(reinterpret_cast<void*>(from), len, PROT_READ | PROT_WRITE)) return no("the memory cannot be written");
    memcpy(reinterpret_cast<void*>(a), jump, 12);
    if (mprotect(reinterpret_cast<void*>(from), len, PROT_READ | PROT_EXEC)) abort();        // half an operation is worse than none
    if (talk) fprintf(stderr, "graft: function at 0x%lx replaced\n", static_cast<unsigned long>(at));
    return true;
}
}
