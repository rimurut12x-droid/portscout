# QNX 8.0 porting report: open62541

Scanned upstream commit `0bae32c` with `portscout scan`.

- Source files: 681 (423,811 lines)
- Build system: cmake
- Readiness: **59/100** (needs porting work)
- Findings: 12 blocker, 5 warn, 15 check

Skipped as not compiled on QNX: 8 hits in other-OS branches, 2 behind feature probes, 0 in platform-specific files.

| Rule | Severity | Hits | Issue |
|---|---|---|---|
| QNX004 | blocker | 8 | CLOCK_MONOTONIC_RAW / CLOCK_BOOTTIME |
| QNX001 | blocker | 4 | epoll is not available on QNX |
| QNXB03 | warn | 5 | Unconditional -lrt / -ldl / -lpthread |
| QNX019 | check | 11 | MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2 |
| QNX010 | check | 2 | eventfd / timerfd / signalfd |
| QNXB05 | check | 2 | Build logic gated on Linux only |

## QNX004: CLOCK_MONOTONIC_RAW / CLOCK_BOOTTIME

**Why:** These Linux-specific clock ids are not defined by QNX.

**Fix:** Use CLOCK_MONOTONIC. For cycle-accurate timing, ClockCycles() with SYSPAGE_ENTRY(qtime)->cycles_per_sec.

**Seen in qnx-ports:**

- qnx-ports/pistache include/pistache/winornix.h: QNX clock table omits CLOCK_MONOTONIC_RAW and the _COARSE clocks

- `arch/lwip/eventloop_lwip.c:279` `# ifdef CLOCK_MONOTONIC_RAW`
- `arch/lwip/eventloop_lwip.c:280` `el->clockSourceMonotonic = CLOCK_MONOTONIC_RAW;`
- `arch/posix/clock_posix.c:61` `#elif !defined(CLOCK_MONOTONIC_RAW)`
- `arch/posix/clock_posix.c:67` `clock_gettime(CLOCK_MONOTONIC_RAW, &ts);`
- `arch/posix/eventloop_glib.c:532` `# ifdef CLOCK_MONOTONIC_RAW`
- `arch/posix/eventloop_glib.c:533` `el->clockSourceMonotonic = CLOCK_MONOTONIC_RAW;`
- `arch/posix/eventloop_posix.c:619` `# ifdef CLOCK_MONOTONIC_RAW`
- `arch/posix/eventloop_posix.c:620` `el->clockSourceMonotonic = CLOCK_MONOTONIC_RAW;`

## QNX001: epoll is not available on QNX

**Why:** QNX 8.0 has no epoll. Event loops that require it fail to compile.

**Fix:** Use poll()/select(), or QNX ionotify() for edge notification. qnx-ports/epoll provides an epoll-compatible shim when a rewrite is not practical.

**Seen in qnx-ports:**

- qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`
- qnx-ports/pistache include/pistache/emosandlibevdefs.h: epoll replaced by a libevent backend on QNX
- qnx-ports/libuv CMakeLists.txt: QNX builds src/unix/posix-poll.c
- qnx-ports/epoll (shim repository)

- `arch/posix/eventloop_posix.c:948` `int err = epoll_ctl(el->epollfd, EPOLL_CTL_ADD, rfd->fd, &event);`
- `arch/posix/eventloop_posix.c:970` `int err = epoll_ctl(el->epollfd, EPOLL_CTL_MOD, rfd->fd, &event);`
- `arch/posix/eventloop_posix.c:983` `int res = epoll_ctl(el->epollfd, EPOLL_CTL_DEL, rfd->fd, NULL);`
- `arch/posix/eventloop_posix.c:1007` `int events = epoll_wait(el->epollfd, epoll_events, 64, timeout);`

## QNXB03: Unconditional -lrt / -ldl / -lpthread

**Why:** On QNX these functions are part of libc; there is no librt or libdl, so a hard -lrt or -ldl fails to link.

**Fix:** Link them only on Linux (`if(CMAKE_SYSTEM_NAME STREQUAL "Linux")`), or use find_library() and skip when missing. For threads prefer `find_package(Threads)` and Threads::Threads.

**Seen in qnx-ports:**

- qnx-ports/mosquitto src/CMakeLists.txt: QNX branch links `m socket`, not `dl` or `rt`

- `CMakeLists.txt:521` `list(APPEND pkgcfg_libsprivate "-lpthread")`
- `arch/posix/posix.cmake:23` `list(APPEND pkgcfg_libsprivate "-lpthread")`
- `arch/posix/posix.cmake:27` `list(APPEND pkgcfg_libsprivate "-lrt")`
- `examples/CMakeLists.txt:205` `target_link_libraries(server_pubsub_publish_rt_state_machine "rt")`
- `examples/CMakeLists.txt:206` `target_link_libraries(server_pubsub_subscribe_rt_state_machine "rt")`

## QNX019: MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2

**Why:** Newer Linux socket and descriptor flags arrived in QNX at different releases (some are io-sock only).

**Fix:** Verify each symbol in your SDP 8.0 headers; fall back to fcntl(FD_CLOEXEC/O_NONBLOCK) and SO_NOSIGPIPE or SIGPIPE ignore.

- `arch/lwip/eventloop_lwip.h:216` `#ifndef MSG_NOSIGNAL`
- `arch/lwip/eventloop_lwip.h:217` `#define MSG_NOSIGNAL 0`
- `arch/lwip/eventloop_lwip_tcp.c:844` `(buf->length - nWritten), MSG_NOSIGNAL);`
- `arch/lwip/eventloop_lwip_udp.c:991` `int flags = MSG_NOSIGNAL;`
- `arch/posix/eventloop_posix.h:179` `#ifndef MSG_NOSIGNAL`
- `arch/posix/eventloop_posix.h:180` `#define MSG_NOSIGNAL 0`
- `arch/posix/eventloop_posix_tcp.c:969` `(buf->length - nWritten), MSG_NOSIGNAL);`
- `arch/posix/eventloop_posix_udp.c:972` `int flags = MSG_NOSIGNAL;`
- `arch/zephyr/eventloop_zephyr.h:104` `#ifndef MSG_NOSIGNAL`
- `arch/zephyr/eventloop_zephyr.h:105` `#define MSG_NOSIGNAL 0`
- ... 1 more

## QNX010: eventfd / timerfd / signalfd

**Why:** These Linux file-descriptor primitives are not part of the classic QNX API; support varies by release.

**Fix:** Check your SDP headers. Portable replacements: a pipe for eventfd, timer_create() with a sigevent pulse for timerfd, sigwaitinfo() for signalfd.

- `arch/zephyr/eventloop_zephyr.c:168` `el->ef = eventfd(0, EFD_NONBLOCK);`
- `arch/zephyr/eventloop_zephyr.c:747` `"Eventloop\t| Error signaling wakeup eventfd (%s)", errno_str));`

## QNXB05: Build logic gated on Linux only

**Why:** Features enabled only for Linux are silently dropped on QNX; Linux-only sources may be selected for UNIX.

**Fix:** Review each branch; add `OR QNX` where the code is POSIX, or a QNX-specific branch.

**Seen in qnx-ports:**

- qnx-ports/restbed CMakeLists.txt: `if ( UNIX AND NOT APPLE AND NOT QNX)`

- `CMakeLists.txt:1893` `if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND NOT UA_ARCHITECTURE_FREERTOS)`
- `examples/CMakeLists.txt:141` `if(CMAKE_SYSTEM_NAME STREQUAL "Linux" OR WIN32)`
