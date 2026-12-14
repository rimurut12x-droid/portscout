# QNX 8.0 porting report: mavlink-router

Scanned upstream commit `5e38c7a` with `portscout scan`.

- Source files: 39 (8,999 lines)
- Build system: meson
- Readiness: **46/100** (needs porting work)
- Findings: 9 blocker, 1 warn, 6 check

| Rule | Severity | Hits | Issue |
|---|---|---|---|
| QNX001 | blocker | 7 | epoll is not available on QNX |
| QNX002 | blocker | 1 | Linux kernel headers (<linux/...>) |
| QNXB01 | blocker | 1 | Socket API used but libsocket is never linked |
| QNX015 | warn | 1 | glibc-only allocator and process APIs |
| QNX010 | check | 4 | eventfd / timerfd / signalfd |
| QNX019 | check | 2 | MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2 |

## QNX001: epoll is not available on QNX

**Why:** QNX 8.0 has no epoll. Event loops that require it fail to compile.

**Fix:** Use poll()/select(), or QNX ionotify() for edge notification. qnx-ports/epoll provides an epoll-compatible shim when a rewrite is not practical.

**Seen in qnx-ports:**

- qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`
- qnx-ports/pistache include/pistache/emosandlibevdefs.h: epoll replaced by a libevent backend on QNX
- qnx-ports/libuv CMakeLists.txt: QNX builds src/unix/posix-poll.c
- qnx-ports/epoll (shim repository)

- `src/endpoint.cpp:37` `#include <sys/epoll.h>`
- `src/mainloop.cpp:22` `#include <sys/epoll.h>`
- `src/mainloop.cpp:91` `epollfd = epoll_create1(EPOLL_CLOEXEC);`
- `src/mainloop.cpp:110` `if (epoll_ctl(epollfd, EPOLL_CTL_MOD, fd, &epev) < 0) {`
- `src/mainloop.cpp:125` `if (epoll_ctl(epollfd, EPOLL_CTL_ADD, fd, &epev) < 0) {`
- `src/mainloop.cpp:135` `if (epoll_ctl(epollfd, EPOLL_CTL_DEL, fd, nullptr) < 0) {`
- `src/mainloop.cpp:264` `r = epoll_wait(epollfd, events, max_events, -1);`

## QNX002: Linux kernel headers (<linux/...>)

**Why:** Headers under linux/ describe the Linux kernel ABI and do not exist in the QNX SDP.

**Fix:** Guard the code with `#ifdef __linux__` and provide a QNX path (io-sock, devctl(), or a resource manager).

**Seen in qnx-ports:**

- qnx-ports/libuv: Linux sources are excluded and src/unix/qnx.c is added for QNX

- `src/endpoint.cpp:30` `#include <linux/serial.h>`

## QNXB01: Socket API used but libsocket is never linked

**Why:** On QNX the BSD socket functions (socket, getaddrinfo, inet_ntop, ...) live in libsocket, not libc. Linking fails with undefined references.

**Fix:** Add `if(QNX) target_link_libraries(<target> socket) endif()` (CMake) or `LIBS += -lsocket` (make/autotools).

**Seen in qnx-ports:**

- qnx-ports/mosquitto client/CMakeLists.txt: `if (QNX) target_link_libraries(mosquitto_pub socket)`
- qnx-ports/libevent CMakeLists.txt: "The socket functions live in libsocket, not libc."

- `examples/arm-authorizer.cpp:353` `fd = socket(AF_INET, SOCK_STREAM, 0);`

## QNX015: glibc-only allocator and process APIs

**Why:** These come from glibc, not POSIX, and are missing or different on QNX.

**Fix:** Guard with `#ifdef __GLIBC__`; use getprogname() for the program name.

- `src/main.cpp:92` `program_invocation_short_name);`

## QNX010: eventfd / timerfd / signalfd

**Why:** These Linux file-descriptor primitives are not part of the classic QNX API; support varies by release.

**Fix:** Check your SDP headers. Portable replacements: a pipe for eventfd, timer_create() with a sigevent pulse for timerfd, sigwaitinfo() for signalfd.

- `examples/px4-offboard-mode.cpp:47` `#include <sys/timerfd.h>`
- `examples/px4-offboard-mode.cpp:630` `timeout_fd = timerfd_create(CLOCK_MONOTONIC, 0);`
- `src/mainloop.cpp:23` `#include <sys/timerfd.h>`
- `src/mainloop.cpp:513` `t->fd = timerfd_create(CLOCK_MONOTONIC, TFD_NONBLOCK);`

## QNX019: MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2

**Why:** Newer Linux socket and descriptor flags arrived in QNX at different releases (some are io-sock only).

**Fix:** Verify each symbol in your SDP 8.0 headers; fall back to fcntl(FD_CLOEXEC/O_NONBLOCK) and SO_NOSIGPIPE or SIGPIPE ignore.

- `src/endpoint.cpp:1538` `fd = accept4(listener_fd, sock, &addrlen, SOCK_NONBLOCK);`
- `src/mainloop.cpp:475` `fd = socket(AF_INET6, SOCK_STREAM | SOCK_NONBLOCK, 0);`
