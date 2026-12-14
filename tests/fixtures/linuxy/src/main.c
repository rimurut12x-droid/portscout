#include <stdio.h>
#include <sys/epoll.h>
#include <sys/sysinfo.h>
#include <linux/can.h>

/* epoll_create(1) in a comment must not count */
static const char *msg = "socket (not a call)";

int main(void) {
    int ep = epoll_create1(0);
    struct sysinfo si;
    sysinfo(&si);
    FILE *f = fopen("/proc/cpuinfo", "r");
#ifdef __linux__
    prctl(1);            /* inside __linux__: never compiled on QNX */
#endif
#if defined(__linux__) || defined(__FreeBSD__)
    sched_setaffinity(0, 0, 0);
#endif
#ifndef __QNX__
    clock_gettime(CLOCK_MONOTONIC_RAW, 0);
#else
    clock_gettime(CLOCK_MONOTONIC, 0);
#endif
#ifdef HAVE_SENDFILE
    sendfile(1, 2, 0, 3);
#endif
    (void)ep; (void)f; (void)msg;
    return 0;
}
