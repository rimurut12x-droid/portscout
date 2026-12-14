# Devpost submission text

Category: **Developer Tooling & Host Tools**

- Repository: https://github.com/rimurut12x-droid/portscout
- Video: https://youtu.be/eDh43oOyt9s
- License: MIT

## Project name

portscout

## Tagline

Find what breaks on QNX 8.0 before you port: a scanner built from real qnx-ports patches.

## About the project

### Inspiration

QNX maintains more than 260 repositories of open-source ports. Each new port starts the same way. Someone sets up SDP 8.0 on a Linux host, runs the build, and fixes errors one at a time: `sys/epoll.h: No such file`, then undefined `socket`, then `CLOCK_MONOTONIC_RAW`. We wanted that list on minute one, on any machine, before anyone installs the SDP.

### What it does

portscout is a host-side tool for QNX 8.0. Point it at a C/C++ source tree:

- `portscout scan <dir>` reports the Linux-only APIs, headers and link flags that will break a `qcc` build. Each finding has a severity (blocker, warn, check), the QNX fix, file:line locations, and the qnx-ports fork where maintainers solved the same problem.
- It gives a readiness score so teams can compare candidate projects.
- Output formats: coloured text, Markdown, JSON and HTML.
- `portscout scaffold <dir>` writes a starter port in the qnx-ports/build-files layout (`Makefile`, `common.mk`, `nto-aarch64-le/`, `nto-x86_64-o/`) for CMake, Meson or autotools. Findings feed into it: if sockets are used, `-lsocket` is already on the link line.
- `portscout bench` measures the rules against real QNX porting work.
- It runs in CI as a GitHub Action with `--fail-on blocker`.

### How we built it

The rules are mined, not guessed. We cloned the qnx-ports forks and extracted every preprocessor block that tests `__QNX__` and keeps a non-QNX side. Those are places where a maintainer had to change upstream code. We also compared the build files. That gave 26 source rules and 5 build rules, for example:

- No epoll on QNX (mosquitto, libuv, pistache, and the qnx-ports/epoll shim).
- Socket functions live in libsocket, not libc.
- `SCM_CREDS` instead of `SCM_CREDENTIALS` (vsomeip).
- `SYSPAGE_ENTRY(cpuinfo)` instead of `getauxval` and `/proc/cpuinfo`.
- QSA `<sys/asoundlib.h>` instead of ALSA.
- `<sys/elf.h>` and `<sys/link.h>` instead of `<elf.h>` and `<link.h>`.

The scanner is preprocessor-aware. Code under `#ifdef __linux__`, under other-OS branches, or under `#ifndef __QNX__` never compiles on QNX, so it is not reported. Code behind configure probes (`HAVE_*`) and platform-named files are counted separately. Vendored directories are skipped by default.

It is pure Python 3.8+ with no dependencies, so it runs on macOS, Linux and Windows hosts.

### Challenges we ran into

False positives. The first version flagged code in forks that were already ported. Fixing that needed the preprocessor state tracking, probe handling and platform-file detection described above.

Honest measurement. We split the forks into a train set and a holdout set. The rules were tuned on train only. The holdout forks were scored once, after the rules were frozen.

### Accomplishments that we're proud of

- On the holdout set, portscout points at a real QNX change in 4 of 14 repositories, with rules that never saw them. On train it is 11 of 28.
- Every rule cites the qnx-ports location that motivated it.
- Example reports for mavlink-router (drone telemetry), can-utils (SocketCAN) and open62541 (OPC UA), plus a generated port skeleton for mavlink-router.

### What we learned

Most QNX blocks in the ports are not OS-interface problems. `cpuinfo` alone has 134 blocks for ISA feature fields, and many C++ ports only adjust tests for the QNX compiler. Site recall is therefore low (12% train, 16% holdout). The useful number is how often the tool finds a real porting site in a project, and that is about a third of repositories.

### What's next

- Run the generated ports through SDP 8.0 on a Raspberry Pi 4 and QEMU, and feed compiler errors back as new rules.
- Mine more forks as qnx-ports grows.
- Evaluate Makefile conditions instead of reading them line by line.

## Built with

python, qnx, qnx-sdp-8.0, qcc, cmake, meson, autotools, github-actions

## QNX version, target and toolchain

- QNX 8.0 (SDP 8.0 / QNX Everywhere).
- portscout runs on the host. It needs no SDP.
- Generated ports target `aarch64le` (for example Raspberry Pi 4) and `x86_64` (for example QEMU), built with `qcc`/`q++` from SDP 8.0 on a Linux host.
- Build: `source ~/qnx800/qnxsdp-env.sh && QNX_PROJECT_ROOT=<src> make -C <port-dir> install`.
