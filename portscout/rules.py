"""Porting rules for QNX 8.0.

Each rule describes a construct that commonly breaks, or behaves differently,
when a Linux-first C/C++ project is built for QNX 8.0 with qcc/q++.

Severity:
  blocker  - will not compile or link on QNX 8.0 as written.
  warn     - compiles, but behaves differently or needs a QNX-specific path.
  check    - QNX support depends on version or configuration; verify it.

`evidence` lists places in the qnx-ports organisation where maintainers
handled the same construct. `portscout evidence` recomputes these against a
local checkout so they can be verified rather than trusted.
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Rule:
    id: str
    title: str
    severity: str
    pattern: str
    why: str
    fix: str
    kind: str = "source"          # source | build
    evidence: List[str] = field(default_factory=list)
    files: Optional[str] = None   # regex on file name for build rules
    _re: Optional[re.Pattern] = None

    @property
    def regex(self):
        if self._re is None:
            self._re = re.compile(self.pattern)
        return self._re


SOURCE_RULES = [
    Rule(
        "QNX001", "epoll is not available on QNX", "blocker",
        r"#\s*include\s*<sys/epoll\.h>|\bepoll_(create1?|ctl|wait|pwait)\s*\(",
        "QNX 8.0 has no epoll. Event loops that require it fail to compile.",
        "Use poll()/select(), or QNX ionotify() for edge notification. "
        "qnx-ports/epoll provides an epoll-compatible shim when a rewrite is not practical.",
        evidence=["qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`",
                  "qnx-ports/pistache include/pistache/emosandlibevdefs.h: epoll replaced by a libevent backend on QNX",
                  "qnx-ports/libuv CMakeLists.txt: QNX builds src/unix/posix-poll.c",
                  "qnx-ports/epoll (shim repository)"]),
    Rule(
        "QNX002", "Linux kernel headers (<linux/...>)", "blocker",
        r"#\s*include\s*<linux/[^>]+>",
        "Headers under linux/ describe the Linux kernel ABI and do not exist in the QNX SDP.",
        "Guard the code with `#ifdef __linux__` and provide a QNX path (io-sock, devctl(), or a resource manager).",
        evidence=["qnx-ports/libuv: Linux sources are excluded and src/unix/qnx.c is added for QNX"]),
    Rule(
        "QNX003", "SCM_CREDENTIALS / struct ucred peer credentials", "blocker",
        r"\bSCM_CREDENTIALS\b|\bstruct\s+ucred\b|\bSO_PEERCRED\b",
        "QNX does not implement Linux SCM_CREDENTIALS or SO_PEERCRED.",
        "Use SCM_CREDS with the BSD-style credential message (see the vsomeip port), "
        "or getpeereid() where only the uid/gid is needed.",
        evidence=["qnx-ports/vsomeip: `#ifdef __QNX__` branches swap SCM_CREDENTIALS/ucred for SCM_CREDS"]),
    Rule(
        "QNX004", "CLOCK_MONOTONIC_RAW / CLOCK_BOOTTIME", "blocker",
        r"\bCLOCK_(MONOTONIC_RAW|BOOTTIME|MONOTONIC_COARSE|REALTIME_COARSE)\b",
        "These Linux-specific clock ids are not defined by QNX.",
        "Use CLOCK_MONOTONIC. For cycle-accurate timing, ClockCycles() with "
        "SYSPAGE_ENTRY(qtime)->cycles_per_sec.",
        evidence=["qnx-ports/pistache include/pistache/winornix.h: QNX clock table omits CLOCK_MONOTONIC_RAW and the _COARSE clocks"]),
    Rule(
        "QNX005", "Reading /proc or /sys for hardware facts", "blocker",
        r"\"/proc/(cpuinfo|meminfo|stat|self/(maps|status|stat|exe|task)|sys/)|\"/sys/(devices|class|bus)/",
        "QNX procfs is not Linux procfs and there is no sysfs. These files do not exist.",
        "Read the system page (SYSPAGE_ENTRY(cpuinfo), _syspage_ptr->num_cpu), "
        "sysconf(_SC_NPROCESSORS_ONLN), or devctl() on /proc/<pid>/as.",
        evidence=["qnx-ports/cpuinfo: QNX backend reads the syspage (SYSPAGE_ARRAY_IDX)",
                  "qnx-ports/SDL src/cpuinfo/SDL_cpuinfo.c: /proc and auxv reads replaced on QNX"]),
    Rule(
        "QNX006", "sendfile()", "blocker",
        r"#\s*include\s*<sys/sendfile\.h>|\bsendfile(64)?\s*\(",
        "QNX has no sendfile().",
        "Fall back to a read()/write() loop or mmap() + write().",
        evidence=["qnx-ports/pistache src/common/ps_sendfile.cc: sendfile wrapped behind a QNX-aware shim"]),
    Rule(
        "QNX007", "glibc backtrace (<execinfo.h>)", "warn",
        r"#\s*include\s*<execinfo\.h>|\bbacktrace(_symbols(_fd)?)?\s*\(",
        "execinfo.h is a glibc extension that QNX does not ship.",
        "Use libunwind (shipped with the QNX toolchain) or drop the feature on QNX.",
        evidence=["qnx-ports/g3log src/crashhandler_unix.cpp: `#if !defined(__QNX__)` around <execinfo.h>",
                  "qnx-ports/glog cmake/FindUnwind.cmake: QNX branch for libunwind"]),
    Rule(
        "QNX008", "CPU affinity through sched_setaffinity / cpu_set_t", "blocker",
        r"\b(sched_setaffinity|sched_getaffinity|pthread_setaffinity_np|pthread_getaffinity_np)\s*\(|\bcpu_set_t\b|\bCPU_(SET|ZERO|ISSET)\s*\(",
        "QNX expresses affinity as a runmask, not cpu_set_t.",
        "Use ThreadCtl(_NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT, ...) with a runmask "
        "(RMSK_SET) from <sys/neutrino.h>."),
    Rule(
        "QNX009", "prctl()", "blocker",
        r"#\s*include\s*<sys/prctl\.h>|\bprctl\s*\(",
        "prctl() is Linux-only.",
        "For thread names use pthread_setname_np(). Other prctl options need a QNX-specific design."),
    Rule(
        "QNX010", "eventfd / timerfd / signalfd", "check",
        r"#\s*include\s*<sys/(eventfd|timerfd|signalfd)\.h>|\b(eventfd|timerfd_create|signalfd)\s*\(",
        "These Linux file-descriptor primitives are not part of the classic QNX API; support varies by release.",
        "Check your SDP headers. Portable replacements: a pipe for eventfd, timer_create() with a "
        "sigevent pulse for timerfd, sigwaitinfo() for signalfd."),
    Rule(
        "QNX011", "inotify", "check",
        r"#\s*include\s*<sys/inotify\.h>|\binotify_(init1?|add_watch)\s*\(",
        "File change notification on QNX depends on the filesystem and release.",
        "Check <sys/inotify.h> in your SDP; otherwise poll file mtimes or use ionotify() on the resource manager."),
    Rule(
        "QNX012", "System V shared memory (shmget/shmat)", "blocker",
        r"#\s*include\s*<sys/shm\.h>|\bshm(get|at|dt|ctl)\s*\(",
        "QNX implements POSIX shared memory (shm_open), not System V shm.",
        "Port to shm_open() + mmap(), or link qnx-ports/libsysv-ipc-shim, which wraps shm_* in the SysV API.",
        evidence=["qnx-ports/libsysv-ipc-shim: \"Wrapper on top of shm_* to provide old SysV style ipc\""]),
    Rule(
        "QNX013", "sysinfo() / <sys/sysinfo.h>", "blocker",
        r"#\s*include\s*<sys/sysinfo\.h>|\bsysinfo\s*\(\s*&",
        "sysinfo() is Linux-only.",
        "Use sysconf(_SC_NPROCESSORS_ONLN), sysconf(_SC_PHYS_PAGES), or the system page."),
    Rule(
        "QNX014", "getauxval() / <sys/auxv.h>", "blocker",
        r"#\s*include\s*<sys/auxv\.h>|\bgetauxval\s*\(",
        "The ELF auxiliary vector API used for CPU feature detection is Linux-specific.",
        "Read CPU features from the system page (SYSPAGE_ENTRY(cpuinfo)->flags).",
        evidence=["qnx-ports/SDL src/cpuinfo/SDL_cpuinfo.c: getauxval(AT_HWCAP) replaced by SYSPAGE_ENTRY(cpuinfo)->flags & ARM_CPU_FLAG_NEON"]),
    Rule(
        "QNX015", "glibc-only allocator and process APIs", "warn",
        r"\b(malloc_usable_size|malloc_trim|mallinfo2?|mallopt|program_invocation_(short_)?name|gnu_get_libc_version)\b|#\s*include\s*<(malloc\.h|error\.h|gnu/libc-version\.h)>",
        "These come from glibc, not POSIX, and are missing or different on QNX.",
        "Guard with `#ifdef __GLIBC__`; use getprogname() for the program name."),
    Rule(
        "QNX016", "statfs / <sys/vfs.h>", "warn",
        r"#\s*include\s*<sys/(vfs|statfs)\.h>|\bstatfs\s*\(",
        "statfs() and sys/vfs.h are Linux-flavoured.",
        "Use the POSIX statvfs() from <sys/statvfs.h>."),
    Rule(
        "QNX017", "gettid() / syscall(SYS_...)", "warn",
        r"\bsyscall\s*\(\s*(SYS|__NR)_\w+|\bSYS_gettid\b",
        "Raw Linux syscall numbers mean nothing on the QNX microkernel.",
        "Use gettid() from <process.h> or pthread_self(); replace other raw syscalls with library calls."),
    Rule(
        "QNX018", "Platform switch with no QNX case", "warn",
        r"#\s*error\b.*\b([Uu]nsupported|[Uu]nknown|not supported|[Pp]latform|[Oo]perating [Ss]ystem|OS)\b",
        "A `#error` at the end of an OS switch fires on QNX because __linux__ and __APPLE__ are not defined.",
        "Add an `#elif defined(__QNX__)` case. QNX defines __QNX__ and __QNXNTO__.",
        evidence=["qnx-ports/chrony sys.c: `#error Unknown system` path gains SYS_QNX_Initialise()",
                  "qnx-ports/zenoh-pico CMakeLists.txt: adds a ZENOH_QNX platform case"]),
    Rule(
        "QNX019", "MSG_NOSIGNAL / SOCK_CLOEXEC / accept4 / pipe2", "check",
        r"\b(MSG_NOSIGNAL|SOCK_CLOEXEC|SOCK_NONBLOCK|accept4|pipe2|dup3|memfd_create)\b",
        "Newer Linux socket and descriptor flags arrived in QNX at different releases (some are io-sock only).",
        "Verify each symbol in your SDP 8.0 headers; fall back to fcntl(FD_CLOEXEC/O_NONBLOCK) and SO_NOSIGPIPE or SIGPIPE ignore."),
    Rule(
        "QNX020", "Linux kernel clock discipline (adjtimex / ntp_adjtime)", "blocker",
        r"#\s*include\s*<sys/timex\.h>|\b(adjtimex|ntp_adjtime|ntp_gettime|clock_adjtime)\s*\(|\bstruct\s+timex\b",
        "QNX has no Linux kernel PLL interface; sys/timex.h and adjtimex() are missing.",
        "Slew the clock with ClockAdjust() from <sys/neutrino.h>, or adjtime() for small corrections.",
        evidence=["qnx-ports/ntpsec libntp/clockwork.c and include/ntp_syscall.h: <sys/timex.h> paths are disabled on QNX"]),
    Rule(
        "QNX021", "SOL_TCP and Linux TCP keep-alive tunables", "check",
        r"\bSOL_TCP\b|\bTCP_(KEEPIDLE|KEEPINTVL|KEEPCNT|USER_TIMEOUT|CORK|QUICKACK|DEFER_ACCEPT)\b",
        "SOL_TCP is a Linux alias and several TCP_* options are Linux-specific.",
        "Use IPPROTO_TCP. Check which keep-alive options your io-sock stack supports; otherwise rely on SO_KEEPALIVE.",
        evidence=["qnx-ports/restbed source/corvusoft/restbed/detail/socket_impl.cpp: keep-alive setsockopt block changed for QNX",
                  "qnx-ports/aws-c-io source/posix/socket.c: keep-alive options guarded for QNX"]),
    Rule(
        "QNX022", "ALSA (<alsa/asoundlib.h>)", "blocker",
        r"#\s*include\s*<alsa/[^>]+>|\bsnd_pcm_(open|writei|readi|hw_params)\w*\s*\(",
        "QNX audio is io-snd with the QNX Sound Architecture API, not Linux ALSA.",
        "Port to <sys/asoundlib.h> (QSA, snd_pcm_* with QNX signatures) or an abstraction such as SDL audio.",
        evidence=["qnx-ports/SDL src/audio/qsa/SDL_qsa_audio.c: QNX backend uses the QSA API"]),
    Rule(
        "QNX023", "udev (<libudev.h>)", "blocker",
        r"#\s*include\s*<libudev\.h>|\budev_(new|enumerate_\w+|device_\w+|monitor_\w+)\s*\(",
        "There is no udev on QNX; device discovery goes through the QNX device managers.",
        "Enumerate devices with libusb (backed by io-usb-otg), the PCI server API, or devctl() on /dev nodes.",
        evidence=["qnx-ports/OpenNI2 ThirdParty/PSCommon/XnLib/Source/Linux/XnLinuxUSB.cpp: udev path replaced on QNX"]),
    Rule(
        "QNX024", "<elf.h> / <link.h> location", "warn",
        r"#\s*include\s*<(elf|link)\.h>",
        "QNX ships these headers as <sys/elf.h> and <sys/link.h>.",
        "Include <sys/elf.h> / <sys/link.h> under `#ifdef __QNX__`.",
        evidence=["qnx-ports/glog src/symbolize.h: <elf.h>/<link.h> switched for QNX"]),
    Rule(
        "QNX025", "getrandom() / <sys/random.h>", "check",
        r"#\s*include\s*<sys/random\.h>|\bgetrandom\s*\(",
        "getrandom() is a Linux syscall wrapper; availability on QNX depends on the release.",
        "Use arc4random_buf() or read /dev/urandom (QNX random service).",
        evidence=["qnx-ports/libuv src/random.c: the getrandom path is skipped on QNX"]),
    Rule(
        "QNX026", "fmemopen() / open_memstream()", "check",
        r"\b(fmemopen|open_memstream)\s*\(",
        "In-memory FILE streams are not available in every QNX libc release.",
        "Check your SDP headers; otherwise write to a temporary file or parse the buffer directly.",
        evidence=["qnx-ports/strongswan src/libstrongswan/plugins/sshkey/sshkey_builder.c: fmemopen path replaced on QNX"]),
]

BUILD_RULES = [
    Rule(
        "QNXB01", "Socket API used but libsocket is never linked", "blocker",
        r"",  # evaluated in scanner: project-level rule
        "On QNX the BSD socket functions (socket, getaddrinfo, inet_ntop, ...) live in libsocket, not libc. "
        "Linking fails with undefined references.",
        "Add `if(QNX) target_link_libraries(<target> socket) endif()` (CMake) or `LIBS += -lsocket` (make/autotools).",
        kind="build",
        evidence=["qnx-ports/mosquitto client/CMakeLists.txt: `if (QNX) target_link_libraries(mosquitto_pub socket)`",
                  "qnx-ports/libevent CMakeLists.txt: \"The socket functions live in libsocket, not libc.\""]),
    Rule(
        "QNXB02", "Strict C89/C90 mode", "warn",
        r"-std=(c89|c90|gnu89|gnu90|iso9899:1990)|C_STANDARD\s+90\b|-ansi\b",
        "QNX system headers need C99 or later; qcc in c89 mode breaks on them.",
        "Drop -std=c89 for QNX builds (`if(QNX) list(REMOVE_ITEM ... -std=c89)`).",
        kind="build", files=r"(CMakeLists\.txt|\.cmake|configure\.ac|configure\.in|Makefile.*|meson\.build|.*\.mk)$",
        evidence=["qnx-ports/cJSON CMakeLists.txt: `if(QNX) list(REMOVE_ITEM custom_compiler_flags -std=c89)`",
                  "qnx-ports/c-ares configure.ac: \"QCC ... does not support c90\""]),
    Rule(
        "QNXB03", "Unconditional -lrt / -ldl / -lpthread", "warn",
        r"target_link_libraries\([^)]*\b(rt|dl|pthread)\b|-l(rt|dl|pthread)\b",
        "On QNX these functions are part of libc; there is no librt or libdl, so a hard -lrt or -ldl fails to link.",
        "Link them only on Linux (`if(CMAKE_SYSTEM_NAME STREQUAL \"Linux\")`), or use find_library() and skip when missing. "
        "For threads prefer `find_package(Threads)` and Threads::Threads.",
        kind="build", files=r"(CMakeLists\.txt|\.cmake|Makefile.*|meson\.build|.*\.mk)$",
        evidence=["qnx-ports/mosquitto src/CMakeLists.txt: QNX branch links `m socket`, not `dl` or `rt`"]),
    Rule(
        "QNXB04", "config.sub does not know QNX", "blocker",
        r"",  # evaluated in scanner
        "autoconf rejects `--host=aarch64-unknown-nto-qnx8.0.0` when config.sub predates QNX 8 support.",
        "Refresh config.sub/config.guess from GNU config (or run `autoreconf -fi`) before configuring.",
        kind="build"),
    Rule(
        "QNXB05", "Build logic gated on Linux only", "check",
        r"CMAKE_SYSTEM_NAME\s+(STREQUAL|MATCHES)\s+\"?Linux\"?|if\s*\(\s*LINUX\s*\)|host_os.*linux\*",
        "Features enabled only for Linux are silently dropped on QNX; Linux-only sources may be selected for UNIX.",
        "Review each branch; add `OR QNX` where the code is POSIX, or a QNX-specific branch.",
        kind="build", files=r"(CMakeLists\.txt|\.cmake|configure\.ac|meson\.build)$",
        evidence=["qnx-ports/restbed CMakeLists.txt: `if ( UNIX AND NOT APPLE AND NOT QNX)`"]),
]

ALL_RULES = SOURCE_RULES + BUILD_RULES
BY_ID = {r.id: r for r in ALL_RULES}

SOCKET_USE = re.compile(r"(?<![\w:.>])(socket|getaddrinfo|inet_ntop|inet_pton|gethostbyname|setsockopt|getsockopt|recvfrom|sendto|accept)\s*\(")
SOCKET_LINK = re.compile(
    r"-lsocket\b|"
    r"(target_link_libraries|link_libraries|LIBS|LDLIBS|LDADD|find_library|AC_SEARCH_LIBS|AC_CHECK_LIB|"
    r"find_library|dependency|list\s*\(\s*APPEND)[^\n]*\bsocket\b")
