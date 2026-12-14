# QNX 8.0 porting report: can-utils

Scanned upstream commit `8425c53` with `portscout scan`.

- Source files: 94 (38,840 lines)
- Build system: cmake
- Readiness: **55/100** (needs porting work)
- Findings: 108 blocker, 0 warn, 0 check

Skipped as not compiled on QNX: 0 hits in other-OS branches, 0 behind feature probes, 21 in platform-specific files.

| Rule | Severity | Hits | Issue |
|---|---|---|---|
| QNX002 | blocker | 94 | Linux kernel headers (<linux/...>) |
| QNX001 | blocker | 13 | epoll is not available on QNX |
| QNXB01 | blocker | 1 | Socket API used but libsocket is never linked |

## QNX002: Linux kernel headers (<linux/...>)

**Why:** Headers under linux/ describe the Linux kernel ABI and do not exist in the QNX SDP.

**Fix:** Guard the code with `#ifdef __linux__` and provide a QNX path (io-sock, devctl(), or a resource manager).

**Seen in qnx-ports:**

- qnx-ports/libuv: Linux sources are excluded and src/unix/qnx.c is added for QNX

- `asc2log.c:56` `#include <linux/can.h>`
- `asc2log.c:57` `#include <linux/can/error.h>`
- `bcmserver.c:127` `#include <linux/can.h>`
- `bcmserver.c:128` `#include <linux/can/bcm.h>`
- `calc-bit-timing/compat.h:11` `#include <linux/can/netlink.h>`
- `calc-bit-timing/compat.h:12` `#include <linux/types.h>`
- `canbusload.c:64` `#include <linux/can.h>`
- `canbusload.c:65` `#include <linux/can/raw.h>`
- `candump.c:64` `#include <linux/can.h>`
- `candump.c:65` `#include <linux/can/raw.h>`
- ... 84 more

## QNX001: epoll is not available on QNX

**Why:** QNX 8.0 has no epoll. Event loops that require it fail to compile.

**Fix:** Use poll()/select(), or QNX ionotify() for edge notification. qnx-ports/epoll provides an epoll-compatible shim when a rewrite is not practical.

**Seen in qnx-ports:**

- qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`
- qnx-ports/pistache include/pistache/emosandlibevdefs.h: epoll replaced by a libevent backend on QNX
- qnx-ports/libuv CMakeLists.txt: QNX builds src/unix/posix-poll.c
- qnx-ports/epoll (shim repository)

- `candump.c:57` `#include <sys/epoll.h>`
- `candump.c:508` `fd_epoll = epoll_create(1);`
- `candump.c:528` `if (epoll_ctl(fd_epoll, EPOLL_CTL_ADD, obj->s, &event_setup)) {`
- `candump.c:748` `num_events = epoll_wait(fd_epoll, events_pending, currmax, timeout_ms);`
- `isobusfs/isobusfs_cli.h:7` `#include <sys/epoll.h>`
- `isobusfs/isobusfs_srv.h:9` `#include <sys/epoll.h>`
- `j1939_timedate/j1939_timedate_cmn.h:10` `#include <sys/epoll.h>`
- `j1939_vehicle_position/j1939_vehicle_position_cmn.h:10` `#include <sys/epoll.h>`
- `libj1939.c:24` `#include <sys/epoll.h>`
- `libj1939.c:348` `ret = epoll_ctl(epoll_fd, EPOLL_CTL_ADD, sock, &ev);`
- ... 3 more

## QNXB01: Socket API used but libsocket is never linked

**Why:** On QNX the BSD socket functions (socket, getaddrinfo, inet_ntop, ...) live in libsocket, not libc. Linking fails with undefined references.

**Fix:** Add `if(QNX) target_link_libraries(<target> socket) endif()` (CMake) or `LIBS += -lsocket` (make/autotools).

**Seen in qnx-ports:**

- qnx-ports/mosquitto client/CMakeLists.txt: `if (QNX) target_link_libraries(mosquitto_pub socket)`
- qnx-ports/libevent CMakeLists.txt: "The socket functions live in libsocket, not libc."

- `bcmserver.c:178` `if((sl = socket(PF_INET, SOCK_STREAM, 0)) < 0) {`
