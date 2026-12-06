/*
 * target_probe_nolibc.c - Zero-dependency ARM64 ELF probe for sagit-ai-kernel
 * Compiles with clang --target=aarch64-linux-gnu -nostdlib -static -O2
 * Verifies:
 *   1. ptrace-less memory read/write on g_secret
 *   2. ptrace-less live read-only .text hot-patch on get_magic_value()
 *   3. EL1 Time Freeze (0.000ms elapsed across freeze) & 10x Time Dilation
 */
typedef unsigned long uint64_t;
typedef long int64_t;

#define SYS_write          64
#define SYS_exit_group     94
#define SYS_nanosleep      101
#define SYS_clock_gettime  113
#define SYS_getpid         172
#define CLOCK_MONOTONIC    1

struct ktimespec {
    int64_t tv_sec;
    int64_t tv_nsec;
};

static inline long sys1(long n, long a0) {
    register long x8 __asm__("x8") = n;
    register long x0 __asm__("x0") = a0;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8) : "memory");
    return x0;
}

static inline long sys2(long n, long a0, long a1) {
    register long x8 __asm__("x8") = n;
    register long x0 __asm__("x0") = a0;
    register long x1 __asm__("x1") = a1;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1) : "memory");
    return x0;
}

static inline long sys3(long n, long a0, long a1, long a2) {
    register long x8 __asm__("x8") = n;
    register long x0 __asm__("x0") = a0;
    register long x1 __asm__("x1") = a1;
    register long x2 __asm__("x2") = a2;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2) : "memory");
    return x0;
}

static void put_str(const char *s) {
    long len = 0;
    while (s[len]) len++;
    sys3(SYS_write, 1, (long)s, len);
}

static void put_u64(uint64_t v) {
    char buf[24];
    int i = 0;
    if (v == 0) { put_str("0"); return; }
    while (v > 0) { buf[i++] = '0' + (v % 10); v /= 10; }
    while (i > 0) sys3(SYS_write, 1, (long)&buf[--i], 1);
}

static void put_hex64(uint64_t v) {
    static const char hex[] = "0123456789abcdef";
    char buf[18];
    buf[0] = '0'; buf[1] = 'x';
    for (int i = 0; i < 16; i++)
        buf[2 + i] = hex[(v >> (60 - i * 4)) & 0xF];
    sys3(SYS_write, 1, (long)buf, 18);
}

static uint64_t now_mono_ms(void) {
    struct ktimespec ts = {0, 0};
    sys2(SYS_clock_gettime, CLOCK_MONOTONIC, (long)&ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)ts.tv_nsec / 1000000ULL;
}

static volatile uint64_t g_secret = 0x1122334455667788ULL;

__attribute__((noinline, aligned(16)))
int get_magic_value(void) {
    __asm__ volatile("" ::: "memory");
    return 42;
}

void _start(void) {
    long pid = sys1(SYS_getpid, 0);
    uint64_t t0 = now_mono_ms();

    put_str("READY pid="); put_u64((uint64_t)pid);
    put_str(" secret_addr="); put_hex64((uint64_t)&g_secret);
    put_str(" func_addr="); put_hex64((uint64_t)&get_magic_value);
    put_str(" t0="); put_u64(t0);
    put_str("\n");

    struct ktimespec slp = {0, 200000000}; /* 200ms */
    int (*volatile magic_fn)(void) = get_magic_value;
    for (int i = 0; i < 100; i++) {
        uint64_t dt = now_mono_ms() - t0;
        put_str("TICK i="); put_u64((uint64_t)i);
        put_str(" dt_ms="); put_u64(dt);
        put_str(" secret="); put_hex64(g_secret);
        put_str(" magic="); put_u64((uint64_t)magic_fn());
        put_str("\n");
        sys2(SYS_nanosleep, (long)&slp, 0);
    }
    sys1(SYS_exit_group, 0);
}
