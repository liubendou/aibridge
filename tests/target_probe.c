/*
 * target_probe.c - On-device ARM64 verification probe for sagit-ai-kernel
 * Verifies:
 *  1. ptrace-less kernel memory read & write (volatile data variable)
 *  2. ptrace-less live read-only .text code hot-patch + I-cache coherency
 *  3. EL1 per-process Time Freeze (0.000ms elapsed across multi-second freeze)
 *  4. EL1 per-process 10x Time Dilation
 */
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>

static volatile uint64_t g_secret = 0x1122334455667788ULL;

__attribute__((noinline))
int get_magic_value(void)
{
    return 42;
}

static uint64_t now_mono_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)ts.tv_nsec / 1000000ULL;
}

int main(void)
{
    uint64_t t0 = now_mono_ms();
    setvbuf(stdout, NULL, _IONBF, 0);
    printf("READY pid=%d secret_addr=0x%lx func_addr=0x%lx t0=%llu\n",
           getpid(),
           (unsigned long)&g_secret,
           (unsigned long)&get_magic_value,
           (unsigned long long)t0);

    for (int i = 0; i < 60; i++) {
        uint64_t dt = now_mono_ms() - t0;
        printf("TICK i=%02d dt_ms=%llu secret=0x%016llx magic=%d\n",
               i,
               (unsigned long long)dt,
               (unsigned long long)g_secret,
               get_magic_value());
        usleep(200000); /* 200ms */
    }
    return 0;
}
