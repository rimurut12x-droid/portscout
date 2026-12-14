# Rules

Generated from `portscout/rules.py`. Severity `blocker`: does not compile or link on QNX 8.0 as written. `warn`: builds but needs a QNX path. `check`: depends on SDP release; verify against your headers.

## QNX001: epoll is not available on QNX

- Severity: `blocker`
- Kind: source
- Why: QNX 8.0 has no epoll. Event loops that require it fail to compile.
- Fix: Use poll()/select(), or QNX ionotify() for edge notification. qnx-ports/epoll provides an epoll-compatible shim when a rewrite is not practical.
- Seen in qnx-ports:
  - qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`
  - qnx-ports/pistache include/pistache/emosandlibevdefs.h: epoll replaced by a libevent backend on QNX
  - qnx-ports/libuv CMakeLists.txt: QNX builds src/unix/posix-poll.c
  - qnx-ports/epoll (shim repository)

## QNX002: Linux kernel headers (<linux/...>)

- Severity: `blocker`
- Kind: source
- Why: Headers under linux/ describe the Linux kernel ABI and do not exist in the QNX SDP.
- Fix: Guard the code with `#ifdef __linux__` and provide a QNX path (io-sock, devctl(), or a resource manager).
- Seen in qnx-ports:
  - qnx-ports/libuv: Linux sources are excluded and src/unix/qnx.c is added for QNX

## QNX003: SCM_CREDENTIALS / struct ucred peer credentials

- Severity: `blocker`
- Kind: source
- Why: QNX does not implement Linux SCM_CREDENTIALS or SO_PEERCRED.
- Fix: Use SCM_CREDS with the BSD-style credential message (see the vsomeip port), or getpeereid() where only the uid/gid is needed.
- Seen in qnx-ports:
  - qnx-ports/vsomeip: `#ifdef __QNX__` branches swap SCM_CREDENTIALS/ucred for SCM_CREDS

## QNX004: CLOCK_MONOTONIC_RAW / CLOCK_BOOTTIME

- Severity: `blocker`
- Kind: source
- Why: These Linux-specific clock ids are not defined by QNX.
- Fix: Use CLOCK_MONOTONIC. For cycle-accurate timing, ClockCycles() with SYSPAGE_ENTRY(qtime)->cycles_per_sec.
- Seen in qnx-ports:
  - qnx-ports/pistache include/pistache/winornix.h: QNX clock table omits CLOCK_MONOTONIC_RAW and the _COARSE clocks

## QNX005: Reading /proc or /sys for hardware facts

- Severity: `blocker`
- Kind: source
- Why: QNX procfs is not Linux procfs and there is no sysfs. These files do not exist.
- Fix: Read the system page (SYSPAGE_ENTRY(cpuinfo), _syspage_ptr->num_cpu), sysconf(_SC_NPROCESSORS_ONLN), or devctl() on /proc/<pid>/as.
- Seen in qnx-ports:
  - qnx-ports/cpuinfo: QNX backend reads the syspage (SYSPAGE_ARRAY_IDX)
  - qnx-ports/SDL src/cpuinfo/SDL_cpuinfo.c: /proc and auxv reads replaced on QNX

## QNX006: sendfile()

- Severity: `blocker`
- Kind: source
- Why: QNX has no sendfile().
- Fix: Fall back to a read()/write() loop or mmap() + write().
- Seen in qnx-ports:
  - qnx-ports/pistache src/common/ps_sendfile.cc: sendfile wrapped behind a QNX-aware shim

## QNX007: glibc backtrace (<execinfo.h>)

- Severity: `warn`
- Kind: source
- Why: execinfo.h is a glibc extension that QNX does not ship.
- Fix: Use libunwind (shipped with the QNX toolchain) or drop the feature on QNX.
- Seen in qnx-ports:
  - qnx-ports/g3log src/crashhandler_unix.cpp: `#if !defined(__QNX__)` around <execinfo.h>
  - qnx-ports/glog cmake/FindUnwind.cmake: QNX branch for libunwind

## QNX008: CPU affinity through sched_setaffinity / cpu_set_t

- Severity: `blocker`
- Kind: source
- Why: QNX expresses affinity as a runmask, not cpu_set_t.
- Fix: Use ThreadCtl(_NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT, ...) with a runmask (RMSK_SET) from <sys/neutrino.h>.

## QNX009: prctl()

- Severity: `blocker`
- Kind: source
- Why: prctl() is Linux-only.
- Fix: For thread names use pthread_setname_np(). Other prctl options need a QNX-specific design.

## QNX010: eventfd / timerfd / signalfd

- Severity: `check`
- Kind: source
- Why: These Linux file-descriptor primitives are not part of the classic QNX API; support varies by release.
- Fix: Check your SDP headers. Portable replacements: a pipe for eventfd, timer_create() with a sigevent pulse for timerfd, sigwaitinfo() for signalfd.

## QNX011: inotify

- Severity: `check`
- Kind: source
- Why: File change notification on QNX depends on the filesystem and release.
- Fix: Check <sys/inotify.h> in your SDP; otherwise poll file mtimes or use ionotify() on the resource manager.

## QNX012: System V shared memory (shmget/shmat)

- Severity: `blocker`
- Kind: source
- Why: QNX implements POSIX shared memory (shm_open), not System V shm.
- Fix: Port to shm_open() + mmap(), or link qnx-ports/libsysv-ipc-shim, which wraps shm_* in the SysV API.
- Seen in qnx-ports:
  - qnx-ports/libsysv-ipc-shim: "Wrapper on top of shm_* to provide old SysV style ipc"

## QNX013: sysinfo() / <sys/sysinfo.h>

- Severity: `blocker`
- Kind: source
- Why: sysinfo() is Linux-only.
- Fix: Use sysconf(_SC_NPROCESSORS_ONLN), sysconf(_SC_PHYS_PAGES), or the system page.

## QNX014: getauxval() / <sys/auxv.h>

- Severity: `blocker`
- Kind: source
- Why: The ELF auxiliary vector API used for CPU feature detection is Linux-specific.
- Fix: Read CPU features from the system page (SYSPAGE_ENTRY(cpuinfo)->flags).
- Seen in qnx-ports:
  - qnx-ports/SDL src/cpuinfo/SDL_cpuinfo.c: getauxval(AT_HWCAP) replaced by SYSPAGE_ENTRY(cpuinfo)->flags & ARM_CPU_FLAG_NEON

## QNX015: glibc-only allocator and process APIs

- Severity: `warn`
- Kind: source
- Why: These come from glibc, not POSIX, and are missing or different on QNX.
- Fix: Guard with `#ifdef __GLIBC__`; use getprogname() for the program name.

## QNX016: statfs / <sys/vfs.h>

- Severity: `warn`
- Kind: source
- Why: statfs() and sys/vfs.h are Linux-flavoured.
- Fix: Use the POSIX statvfs() from <sys/statvfs.h>.

## QNX017: gettid() / syscall(SYS_...)

- Severity: `warn`
- Kind: source
- Why: Raw Linux syscall numbers mean nothing on the QNX microkernel.
- Fix: Use gettid() from <process.h> or pthread_self(); replace other raw syscalls with library calls.

## QNX018: Platform switch with no QNX case

- Severity: `warn`
- Kind: source
- Why: A `#error` at the end of an OS switch fires on QNX because __linux__ and __APPLE__ are not defined.
- Fix: Add an `#elif defined(__QNX__)` case. QNX defines __QNX__ and __QNXNTO__.
- Seen in qnx-ports:
  - qnx-ports/chrony sys.c: `#error Unknown system` path gains SYS_QNX_Initialise()
  - qnx-ports/zenoh-pico CMakeLists.txt: adds a ZENOH_QNX platform case

## QNX019: MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2

- Severity: `check`
- Kind: source
- Why: Newer Linux socket and descriptor flags arrived in QNX at different releases (some are io-sock only).
- Fix: Verify each symbol in your SDP 8.0 headers; fall back to fcntl(FD_CLOEXEC/O_NONBLOCK) and SO_NOSIGPIPE or SIGPIPE ignore.

## QNX020: Linux kernel clock discipline (adjtimex / ntp_adjtime)

- Severity: `blocker`
- Kind: source
- Why: QNX has no Linux kernel PLL interface; sys/timex.h and adjtimex() are missing.
- Fix: Slew the clock with ClockAdjust() from <sys/neutrino.h>, or adjtime() for small corrections.
- Seen in qnx-ports:
  - qnx-ports/ntpsec libntp/clockwork.c and include/ntp_syscall.h: <sys/timex.h> paths are disabled on QNX

## QNX021: SOL_TCP and Linux TCP keep-alive tunables

- Severity: `check`
- Kind: source
- Why: SOL_TCP is a Linux alias and several TCP_* options are Linux-specific.
- Fix: Use IPPROTO_TCP. Check which keep-alive options your io-sock stack supports; otherwise rely on SO_KEEPALIVE.
- Seen in qnx-ports:
  - qnx-ports/restbed source/corvusoft/restbed/detail/socket_impl.cpp: keep-alive setsockopt block changed for QNX
  - qnx-ports/aws-c-io source/posix/socket.c: keep-alive options guarded for QNX

## QNX022: ALSA (<alsa/asoundlib.h>)

- Severity: `blocker`
- Kind: source
- Why: QNX audio is io-snd with the QNX Sound Architecture API, not Linux ALSA.
- Fix: Port to <sys/asoundlib.h> (QSA, snd_pcm_* with QNX signatures) or an abstraction such as SDL audio.
- Seen in qnx-ports:
  - qnx-ports/SDL src/audio/qsa/SDL_qsa_audio.c: QNX backend uses the QSA API

## QNX023: udev (<libudev.h>)

- Severity: `blocker`
- Kind: source
- Why: There is no udev on QNX; device discovery goes through the QNX device managers.
- Fix: Enumerate devices with libusb (backed by io-usb-otg), the PCI server API, or devctl() on /dev nodes.
- Seen in qnx-ports:
  - qnx-ports/OpenNI2 ThirdParty/PSCommon/XnLib/Source/Linux/XnLinuxUSB.cpp: udev path replaced on QNX

## QNX024: <elf.h> / <link.h> location

- Severity: `warn`
- Kind: source
- Why: QNX ships these headers as <sys/elf.h> and <sys/link.h>.
- Fix: Include <sys/elf.h> / <sys/link.h> under `#ifdef __QNX__`.
- Seen in qnx-ports:
  - qnx-ports/glog src/symbolize.h: <elf.h>/<link.h> switched for QNX

## QNX025: getrandom() / <sys/random.h>

- Severity: `check`
- Kind: source
- Why: getrandom() is a Linux syscall wrapper; availability on QNX depends on the release.
- Fix: Use arc4random_buf() or read /dev/urandom (QNX random service).
- Seen in qnx-ports:
  - qnx-ports/libuv src/random.c: the getrandom path is skipped on QNX

## QNX026: fmemopen() / open_memstream()

- Severity: `check`
- Kind: source
- Why: In-memory FILE streams are not available in every QNX libc release.
- Fix: Check your SDP headers; otherwise write to a temporary file or parse the buffer directly.
- Seen in qnx-ports:
  - qnx-ports/strongswan src/libstrongswan/plugins/sshkey/sshkey_builder.c: fmemopen path replaced on QNX

## QNXB01: Socket API used but libsocket is never linked

- Severity: `blocker`
- Kind: build
- Why: On QNX the BSD socket functions (socket, getaddrinfo, inet_ntop, ...) live in libsocket, not libc. Linking fails with undefined references.
- Fix: Add `if(QNX) target_link_libraries(<target> socket) endif()` (CMake) or `LIBS += -lsocket` (make/autotools).
- Seen in qnx-ports:
  - qnx-ports/mosquitto client/CMakeLists.txt: `if (QNX) target_link_libraries(mosquitto_pub socket)`
  - qnx-ports/libevent CMakeLists.txt: "The socket functions live in libsocket, not libc."

## QNXB02: Strict C89/C90 mode

- Severity: `warn`
- Kind: build
- Why: QNX system headers need C99 or later; qcc in c89 mode breaks on them.
- Fix: Drop -std=c89 for QNX builds (`if(QNX) list(REMOVE_ITEM ... -std=c89)`).
- Seen in qnx-ports:
  - qnx-ports/cJSON CMakeLists.txt: `if(QNX) list(REMOVE_ITEM custom_compiler_flags -std=c89)`
  - qnx-ports/c-ares configure.ac: "QCC ... does not support c90"

## QNXB03: Unconditional -lrt / -ldl / -lpthread

- Severity: `warn`
- Kind: build
- Why: On QNX these functions are part of libc; there is no librt or libdl, so a hard -lrt or -ldl fails to link.
- Fix: Link them only on Linux (`if(CMAKE_SYSTEM_NAME STREQUAL "Linux")`), or use find_library() and skip when missing. For threads prefer `find_package(Threads)` and Threads::Threads.
- Seen in qnx-ports:
  - qnx-ports/mosquitto src/CMakeLists.txt: QNX branch links `m socket`, not `dl` or `rt`

## QNXB04: config.sub does not know QNX

- Severity: `blocker`
- Kind: build
- Why: autoconf rejects `--host=aarch64-unknown-nto-qnx8.0.0` when config.sub predates QNX 8 support.
- Fix: Refresh config.sub/config.guess from GNU config (or run `autoreconf -fi`) before configuring.

## QNXB05: Build logic gated on Linux only

- Severity: `check`
- Kind: build
- Why: Features enabled only for Linux are silently dropped on QNX; Linux-only sources may be selected for UNIX.
- Fix: Review each branch; add `OR QNX` where the code is POSIX, or a QNX-specific branch.
- Seen in qnx-ports:
  - qnx-ports/restbed CMakeLists.txt: `if ( UNIX AND NOT APPLE AND NOT QNX)`
