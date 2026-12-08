// SPDX-License-Identifier: GPL-3.0-or-later
// System tick and high-resolution sleep. Pattern from smo-recomp runtime/os/os_threads.c sleep_ns and SuperMarioWonderRecomp kernel.cpp system_tick.
#ifdef _WIN32
#include <windows.h>
#else
#include "nxrt/win_compat.h"
#endif

#include "nxrt/kernel.h"
#include "nxrt/game.h"
#include "nxrt/tt.h"
#include "kernel_internal.h"
#include "nxrt/config.h"
#include "nxrt/log.h"

#include <atomic>
#include <cstdio>
#include <cstring>
#include <ctime>
#ifndef _WIN32
#include <x86intrin.h>
#endif

namespace nxrt::kernel {

uint64_t tick_hz() {
    static const uint64_t hz = game::info().platform == game::Platform::Switch2 ? kTickHzSwitch2 : kTickHzSwitch1;
    return hz;
}

namespace {
uint64_t qpc_tick() {
    static const uint64_t freq = [] {
        LARGE_INTEGER f;
        QueryPerformanceFrequency(&f);
        return static_cast<uint64_t>(f.QuadPart);
    }();
    LARGE_INTEGER c;
    QueryPerformanceCounter(&c);
    const uint64_t v = static_cast<uint64_t>(c.QuadPart);
    const uint64_t hz = tick_hz();
    return (v / freq) * hz + (v % freq) * hz / freq;     // split so the multiplication cannot overflow
}

#ifndef _WIN32
// The game reads the system tick (CNTPCT_EL0, nn::os::GetSystemTick) hundreds of thousands of times a second: through
// clock_gettime and two 64-bit divisions that was ~10 % of the main thread (perf, XC3 NS2). With an invariant TSC that the
// kernel itself uses as its clocksource, the tick is read with rdtsc and one 64x64->128 multiply instead. The QPC path runs
// for the first second while the TSC rate is measured against CLOCK_MONOTONIC, then the TSC map takes over 1 us ahead of the
// QPC value at that moment (the tick never goes back); at 60 s the rate is measured again over the longer span and the map is
// replaced, continuous at the switch. [kernel] tsc_tick = 0 keeps the QPC path.
struct TscMap {
    uint64_t base_tsc;
    uint64_t base_tick;
    uint64_t mult;          // ticks per TSC cycle, 0.64 fixed point (the tick rate is far below the TSC rate)
};
std::atomic<const TscMap*> g_tsc_map{nullptr};
std::atomic<int> g_tsc_stage{0};      // 0 unmeasured, 1 measuring, 2 first map, 3 refined (or off), -1 busy
uint64_t g_cal_tsc = 0;
int64_t g_cal_ns = 0;

uint64_t map_tick(const TscMap* m, uint64_t tsc) {
    return m->base_tick + static_cast<uint64_t>((static_cast<unsigned __int128>(tsc - m->base_tsc) * m->mult) >> 64);
}

bool tsc_usable() {
    if (!config_get_bool("kernel", "tsc_tick", true)) return false;
    char cs[32] = {};
    if (FILE* f = std::fopen("/sys/devices/system/clocksource/clocksource0/current_clocksource", "r")) {
        if (!std::fgets(cs, sizeof cs, f)) cs[0] = 0;
        std::fclose(f);
    }
    if (std::strncmp(cs, "tsc", 3) != 0) return false;
    bool constant = false, nonstop = false;
    if (FILE* f = std::fopen("/proc/cpuinfo", "r")) {
        char line[4096];
        while (std::fgets(line, sizeof line, f)) {
            if (std::strncmp(line, "flags", 5) != 0) continue;
            constant = std::strstr(line, " constant_tsc") != nullptr;
            nonstop = std::strstr(line, " nonstop_tsc") != nullptr;
            break;
        }
        std::fclose(f);
    }
    return constant && nonstop;
}

int64_t mono_ns() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return static_cast<int64_t>(ts.tv_sec) * 1000000000ll + ts.tv_nsec;
}

// TSC cycles per tick in 0.64 fixed point from a measured span.
uint64_t mult_for(uint64_t dtsc, int64_t dns) {
    // ticks per cycle = hz * dns / (1e9 * dtsc)
    const unsigned __int128 num = static_cast<unsigned __int128>(tick_hz()) * static_cast<uint64_t>(dns);
    const unsigned __int128 den = static_cast<unsigned __int128>(1000000000ull) * dtsc;
    return static_cast<uint64_t>((num << 64) / den);
}

[[gnu::noinline]] uint64_t tick_slow() {
    const uint64_t q = qpc_tick();
    int st = g_tsc_stage.load(std::memory_order_acquire);
    if (st == 3 || st == -1) return q;
    static const bool ok = tsc_usable();
    if (!ok) { g_tsc_stage.store(3, std::memory_order_release); return q; }
    if (st == 0) {
        if (g_tsc_stage.compare_exchange_strong(st, -1)) {
            g_cal_ns = mono_ns();
            g_cal_tsc = __rdtsc();
            g_tsc_stage.store(1, std::memory_order_release);
        }
        return q;
    }
    if (st == 1) {
        const int64_t ns = mono_ns();
        if (ns - g_cal_ns < 1000000000ll) return q;
        if (!g_tsc_stage.compare_exchange_strong(st, -1)) return q;
        const uint64_t tsc = __rdtsc();
        const int64_t ns2 = mono_ns();
        auto* m = new TscMap{tsc, qpc_tick() + tick_hz() / 1000000, mult_for(tsc - g_cal_tsc, (ns + ns2) / 2 - g_cal_ns)};
        g_tsc_map.store(m, std::memory_order_release);
        g_tsc_stage.store(2, std::memory_order_release);
        NXLOG_I("kernel", "system tick: TSC map on (%.1f MHz TSC), the QPC path no longer runs",
                static_cast<double>(tsc - g_cal_tsc) / static_cast<double>((ns + ns2) / 2 - g_cal_ns) * 1000.0);
        return map_tick(m, tsc);
    }
    return q;
}

void tsc_refine(const TscMap* m) {
    int st = 2;
    if (!g_tsc_stage.compare_exchange_strong(st, -1)) return;
    const int64_t ns = mono_ns();
    const uint64_t tsc = __rdtsc();
    const int64_t ns2 = mono_ns();
    auto* r = new TscMap{tsc, map_tick(m, tsc), mult_for(tsc - g_cal_tsc, (ns + ns2) / 2 - g_cal_ns)};
    g_tsc_map.store(r, std::memory_order_release);     // the old map stays allocated: a reader may still hold it
    g_tsc_stage.store(3, std::memory_order_release);
}
#endif
}  // namespace

uint64_t system_tick() {
    if (uint64_t vt; tt::virtual_tick(&vt)) return vt;      // deterministic mode: the virtual clock (test tooling)
#ifndef _WIN32
    if (const TscMap* m = g_tsc_map.load(std::memory_order_acquire)) {
        const uint64_t t = map_tick(m, __rdtsc());
        // 60 s past the first map: measure the rate again over the whole span (once)
        if (t - m->base_tick > tick_hz() * 60 && g_tsc_stage.load(std::memory_order_relaxed) == 2) tsc_refine(m);
        return t;
    }
    return tick_slow();
#else
    return qpc_tick();
#endif
}

// SleepThread takes nanoseconds and the console timer is good to a few microseconds. Sleep() counts whole milliseconds on a
// 1 ms or 15.6 ms grid, so the wait runs on a high-resolution waitable timer (100 ns units); Sleep() is only the fallback.
// A zero or negative span yields, as on the console.
namespace {
void sleep_once(int64_t ns) {
    static thread_local HANDLE timer = nullptr;
    static thread_local bool no_timer = false;
    if (ns <= 0) {
        yield_host();
        return;
    }
    // Short sleeps (polls such as Pokopia's GPU-fence wait, 100 us a round) overshoot to about half a millisecond on the timer: yield until the
    // deadline instead. Longer ones keep the timer (no busy waiting while a thread idles).
    if (ns <= 200000) {
        LARGE_INTEGER f, s, n;
        QueryPerformanceFrequency(&f);
        QueryPerformanceCounter(&s);
        const int64_t ticks = ns * f.QuadPart / 1000000000;
        do {
            yield_host();
            QueryPerformanceCounter(&n);
        } while (n.QuadPart - s.QuadPart < ticks);
        return;
    }
    if (!timer && !no_timer) {
        timer = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        if (!timer) no_timer = true;
    }
    LARGE_INTEGER due;
    due.QuadPart = -((ns + 99) / 100);
    if (!timer || !SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE))
        Sleep(static_cast<DWORD>((ns + 999999) / 1000000));
    else
        WaitForSingleObject(timer, INFINITE);
}
}  // namespace

// On the thread set_blocked_hook names, a sleep longer than 10 ms is cut into 10 ms slices with the hook run between them, as in the kernel
// waits: Pokopia's main thread sleeps in SleepThread while the software keyboard applet is open (the freeze report's main stack).
void sleep_ns(int64_t ns) {
    if (tt::virtual_sleep(ns)) return;                      // deterministic mode: time advances, the thread only yields
    constexpr int64_t kSlice = 10000000;
    void (*fn)() = ns > kSlice ? detail::blocked_hook_here() : nullptr;
    if (!fn) return sleep_once(ns);
    const auto qpc_ns = [] {
        LARGE_INTEGER f, c;
        QueryPerformanceFrequency(&f);
        QueryPerformanceCounter(&c);
        return static_cast<int64_t>(c.QuadPart / f.QuadPart * 1000000000 + c.QuadPart % f.QuadPart * 1000000000 / f.QuadPart);
    };
    const int64_t until = qpc_ns() + ns;
    for (int64_t rem = ns; rem > 0; rem = until - qpc_ns()) {
        if (rem <= kSlice) return sleep_once(rem);
        sleep_once(kSlice);
        fn();
    }
}

}  // namespace nxrt::kernel
