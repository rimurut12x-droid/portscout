# portscout

**Know what stops your C/C++ project from building on QNX 8.0 before you open the SDP.**

Demo video (under 3 minutes): https://youtu.be/eDh43oOyt9s

portscout is a host-side developer tool for QNX 8.0. Point it at a source tree and it reports the Linux-only APIs, headers and link flags that will break a `qcc` build. Each finding comes with the QNX way to fix it. It can also write a starter port in the [qnx-ports/build-files](https://github.com/qnx-ports/build-files) layout and run in CI as a GitHub Action.

The rules are not guessed. They are mined from **patches QNX engineers already made**: the preprocessor blocks that test `__QNX__` in the qnx-ports forks, plus their build-file changes. Each rule names the fork that handled the same problem. A benchmark replays those real porting sites and shows how many portscout catches, on a training set and on a holdout set.

```
$ portscout scan mavlink-router
portscout: mavlink-router  (target: QNX 8.0)
  39 source files, 8,999 lines, build system: meson
  readiness 46/100 - needs porting work
  9 blocker  1 warn  6 check

[BLOCKER] QNX001 epoll is not available on QNX  (7)
    why: QNX 8.0 has no epoll. Event loops that require it fail to compile.
    fix: Use poll()/select(), or QNX ionotify() for edge notification. qnx-ports/epoll provides an
         epoll-compatible shim when a rewrite is not practical.
    seen in: qnx-ports/mosquitto src/CMakeLists.txt: `if (HAVE_SYS_EPOLL_H AND NOT QNX)`
    src/endpoint.cpp:37  #include <sys/epoll.h>
    src/mainloop.cpp:22  #include <sys/epoll.h>
    src/mainloop.cpp:91  epollfd = epoll_create1(EPOLL_CLOEXEC);

[BLOCKER] QNXB01 Socket API used but libsocket is never linked  (1)
    why: On QNX the BSD socket functions (socket, getaddrinfo, inet_ntop, ...) live in libsocket,
         not libc. Linking fails with undefined references.
    ...
```

Full example reports: [mavlink-router](examples/mavlink-router/report.md) (drone telemetry router), [can-utils](examples/can-utils/report.md) (SocketCAN tools), [open62541](examples/open62541/report.md) (OPC UA). Each one also has an HTML version.

## Why

QNX runs where timing and reliability matter: cars, medical devices, robots, factory control. Teams moving to QNX 8.0 want the open-source stack they already use on Linux, such as MQTT brokers, MAVLink routers, OPC UA servers and CAN tools.

QNX maintains [more than 260 repositories of ports](https://github.com/qnx-ports) for this reason. Today, each new port starts the same way. Someone sets up the SDP on a Linux host, runs the build, and fixes errors one at a time: `sys/epoll.h: No such file`, then undefined `socket`, then `CLOCK_MONOTONIC_RAW`, and so on.

portscout moves that discovery to minute one, on any machine, with no SDP installed:

- **Before you commit to a port:** see the readiness score and the list of blockers. Use it to estimate effort or to pick between two libraries.
- **While you port:** every finding includes the fix that qnx-ports maintainers used, and the fork to read for an example.
- **After you port:** run the GitHub Action with `--fail-on blocker` so upstream changes cannot quietly break QNX support.

## Install

Python 3.8 or newer. No dependencies.

```bash
pip install git+https://github.com/rimurut12x-droid/portscout
# or run from a checkout without installing:
python3 -m portscout --help
```

## Use

```bash
portscout scan path/to/project                       # terminal report
portscout scan path/to/project -f html -o report.html
portscout scan path/to/project -f md -o report.md    # for PRs and issues
portscout scan path/to/project -f json               # for scripts
portscout scan path/to/project --fail-on blocker     # exit 1 on blockers (CI)
portscout scaffold path/to/project --out build-files/ports/<name>
portscout rules -v                                   # the rule set with evidence
portscout bench path/to/qnx-ports-checkouts          # reproduce the benchmark
```

### GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: rimurut12x-droid/portscout@main
  with:
    fail-on: blocker
```

The Markdown report is written to the job summary.

## How it works

1. **Preprocessor-aware scan.** Code under `#ifdef __linux__`, under `#if defined(__APPLE__) || defined(__FreeBSD__)`, or under `#ifndef __QNX__` never compiles on QNX, so it is not reported. Code behind configure probes (`HAVE_*`, `USE_*`) is counted separately. The probe will fail on QNX and the code drops out, so it is not a blocker. Files named for another platform (`linux.c`, `src/unix/kqueue.c`, `win32/`) are also counted separately. Comments are ignored. String literals are ignored where they would cause false positives.
2. **Rules with provenance.** There are 26 source rules and 5 build rules. Each has a severity:
   - `blocker`: will not compile or link.
   - `warn`: builds, but needs a QNX path.
   - `check`: depends on the SDP release, so verify it against your headers.

   Each rule also has the QNX fix and the qnx-ports location where maintainers solved the same thing. See [docs/RULES.md](docs/RULES.md).
3. **Project-level build checks.** These include:
   - Socket calls with no `libsocket` link anywhere in the build files.
   - `-std=c89` (QNX headers need C99).
   - Hard `-lrt` or `-ldl` (those functions live in libc on QNX).
   - A `config.sub` that predates `nto-qnx`.
   - Feature logic gated on `Linux` only.
4. **Readiness score.** It starts at 100. Each distinct blocker costs 15, each warning 5 and each check 2. Use it to compare projects, not as an absolute measure.
5. **Scaffold.** `portscout scaffold` writes `Makefile`, `common.mk` and `nto-aarch64-le/` + `nto-x86_64-o/`.
   - The layout matches qnx-ports/build-files and the QNX recursive make system (`recurse.mk`, `qtargets.mk`).
   - It supports CMake (with a QNX toolchain file), Meson (with a generated cross file) and autotools (with `build-hooks`).
   - Findings feed into the build: if QNXB01 fired, `-lsocket` is already on the link line.
   - The generated README contains a porting checklist with file:line locations.

## Benchmark

`portscout bench` replays real QNX porting work.

- **What a site is.** Each `#if ... __QNX__` block in a qnx-ports fork that keeps a non-QNX side is code a maintainer had to change.
- **What counts as caught.** The site counts as caught if a portscout rule matches the original code.
- **How the sets were split.** The rules were written and tuned on the **train** set. The **holdout** forks were cloned in advance but scored only after the rules were frozen.

| Set | Forks with sites | QNX blocks | Replace upstream code | Caught | Site recall | Repos with a catch |
|---|---|---|---|---|---|---|
| train | 37 | 674 | 376 | 47 | 12% | 11/28 |
| holdout | 14 | 228 | 116 | 18 | 16% | 4/14 |

Site recall is low, and that is expected. Most QNX blocks in the ports are not OS-interface problems:

- `cpuinfo` alone has 134 blocks toggling ISA feature fields.
- `libcamera` and `libarchive` mostly adjust C++ code and test expectations for the QNX compiler.

What matters is that portscout points at a real QNX change in a third of the repositories, using rules that did not see the holdout. Method, misses and full output: [docs/BENCH.md](docs/BENCH.md). Commits are pinned in `scripts/forks-*.lock`.

## QNX specifics (evidence of QNX use)

All of the following is specific to QNX 8.0:

- [`portscout/rules.py`](portscout/rules.py): QNX replacements for Linux interfaces. These include:
  - `ThreadCtl(_NTO_TCTL_RUNMASK...)` instead of `sched_setaffinity`.
  - `SYSPAGE_ENTRY(cpuinfo)` instead of `/proc/cpuinfo` and `getauxval`.
  - `ClockAdjust()` instead of `adjtimex`.
  - `SCM_CREDS` instead of `SCM_CREDENTIALS`.
  - QSA `<sys/asoundlib.h>` instead of ALSA.
  - `<sys/elf.h>` / `<sys/link.h>`, `libsocket`, `ionotify()`.
  - The qnx-ports shims `epoll` and `libsysv-ipc-shim`.
- [`portscout/scaffold.py`](portscout/scaffold.py): generates QNX build files.
  - It drives `qcc`/`q++` with `-Vgcc_nto<cpu>` and `CMAKE_SYSTEM_NAME QNX`.
  - It writes a Meson cross file with `system = 'qnx'`.
  - It writes `nto-aarch64-le` / `nto-x86_64-o` variant directories for the QNX recursive make system (`qconfig.mk`, `qmacros.mk`, `qtargets.mk`, `qmake-cfg.mk`).
- [`portscout/bench.py`](portscout/bench.py) and [docs/BENCH.md](docs/BENCH.md): measures the rules against 51 qnx-ports forks that contain QNX blocks.
- [`examples/mavlink-router/port/`](examples/mavlink-router/port): a generated QNX 8.0 port skeleton for a real robotics project.

## Build and run instructions

- **QNX version:** QNX 8.0 (SDP 8.0 / QNX Everywhere).
- **portscout itself:** pure Python 3.8+, runs on macOS, Linux or Windows hosts. It needs no SDP.
  - `python3 -m unittest discover -s tests` runs the test suite.
  - `python3 -m portscout scan <dir>` runs the tool.
- **Generated ports:** target `aarch64le` (for example Raspberry Pi 4 with QNX 8.0) and `x86_64` (for example QEMU).
  - Toolchain: `qcc`/`q++` from SDP 8.0, on a Linux host, as the qnx-ports build files expect.
  - Build with `source ~/qnx800/qnxsdp-env.sh && QNX_PROJECT_ROOT=<src> make -C <port-dir> install`.

## Limits

- Static patterns, not a compiler. portscout finds the OS-interface layer. It cannot see template or overload errors, or behaviour differences that only show at run time.
- Rules marked `check` depend on the SDP release. Confirm them against the headers in your SDP before acting.
- Build-file parsing is line-based. Conditions in Makefiles (`ifeq ($(uname_S),Linux)`) are not evaluated, so QNXB03 can over-report there.
- The generated port is a starting point. It still has to be built and tested with the SDP on a QNX target.

## License

MIT. Rule evidence refers to public repositories in the qnx-ports organisation. No code from them is included.
