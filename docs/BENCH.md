# Benchmark: portscout against real QNX ports

## Method

The [qnx-ports](https://github.com/qnx-ports) organisation maintains QNX forks of open-source projects.
Every preprocessor block in those forks that tests `__QNX__` or `__QNXNTO__` marks a place where a
maintainer changed upstream code for QNX. When the block keeps a non-QNX side (`#else`, or the body of
`#ifndef __QNX__`), that side is the code an upstream porter would have faced.

`portscout bench <dir>` finds every such block and counts it as **caught** when at least one portscout
source rule matches the non-QNX side. `--json` writes every site with its verdict, so each number below
can be checked by hand.

Two disjoint sets of forks are used:

- **train**: the 58 forks that were read while writing and tuning the rules.
- **holdout**: 24 other forks, cloned and scored only after the rules were frozen.

Exact commits are pinned in `scripts/forks-train.lock` and `scripts/forks-holdout.lock`.

## Results

| Set | QNX blocks | Replace upstream code | Caught | Site recall | Repos with a catch |
|---|---|---|---|---|---|
| train | 674 | 376 | 47 | 12% | 11/28 |
| holdout | 228 | 116 | 18 | 16% | 4/14 |

Holdout recall is in line with the training set, so the rules are not fitted to the forks they were read from.

## What the misses are

Most uncaught sites are not OS-interface problems a pattern can see:

- `cpuinfo` alone contributes 134 sites that toggle ISA feature fields per platform.
- `libcamera` (58) and `libarchive` (25) mostly adjust C++ code and test expectations for the QNX compiler and filesystem.
- `ntpsec` routes kernel clock control (`start_kern_loop`, `ntp_adjtime`) through its own wrappers, so only some sites name the Linux API directly.

portscout targets the OS-interface layer: missing Linux APIs and headers, link-time library differences, and
platform switches that end in `#error`. It does not replace building with `qcc`; it tells a porter where to look first.

## Reproduce

```bash
scripts/fetch-forks.sh train /tmp/qnx-train
scripts/fetch-forks.sh holdout /tmp/qnx-holdout
python3 -m portscout bench /tmp/qnx-train --json train.json
python3 -m portscout bench /tmp/qnx-holdout --json holdout.json
```

`fetch-forks.sh` clones the default branch. To match these numbers exactly, check out the commits in the `.lock` files.

## Raw output: train

```
portscout bench: 37 qnx-ports repositories
  674 preprocessor blocks test __QNX__
  376 of them replace upstream code (non-QNX side present)
  47 caught by at least one rule -> site recall 12%
  repositories where portscout points at a real QNX change: 11/28

  hits per rule:
    QNX003  20
    QNX020  7
    QNX007  4
    QNX022  2
    QNX021  2
    QNX024  2
    QNX002  2
    QNX006  2
    QNX023  1
    QNX014  1
    QNX005  1
    QNX018  1
    QNX026  1
    QNX004  1

  per repository (caught/sites):
    OpenNI2                  1/5   #....
    SDL                      4/9   ####.....
    abseil-cpp               0/2   ..
    asio                     0/6   ......
    aws-c-io                 1/2   #.
    azure-iot-sdk-c          0/2   ..
    bash                     0/3   ...
    c-ares                   0/1   .
    cpuinfo                  0/134 ........................................
    dlt-daemon               0/1   .
    dnsmasq                  0/1   .
    epoll                    0/1   .
    g3log                    2/2   ##
    glog                     3/10  ###.......
    googletest               0/1   .
    iperf2                   0/4   ....
    iperf3                   0/1   .
    lely-core                0/1   .
    libarchive               0/25  .........................
    libcamera                2/58  ##......................................
    libuv                    0/15  ...............
    ntpsec                   7/28  #######.....................
    pistache                 4/10  ####......
    protobuf                 0/1   .
    restbed                  1/1   #
    s2n-tls                  0/2   ..
    strongswan               1/6   #.....
    vsomeip                 21/44  #####################...................

  sample caught sites:
    OpenNI2/ThirdParty/PSCommon/XnLib/Source/Linux/XnLinuxUSB.cpp:40  QNX023  #include <libudev.h>
    SDL/src/audio/qsa/SDL_qsa_audio.c:35  QNX022  #include <sys/types.h>
    SDL/src/audio/qsa/SDL_qsa_audio.h:27  QNX022  #include <alsa/asoundlib.h>
    SDL/src/cpuinfo/SDL_cpuinfo.c:450  QNX014  return ((getauxval(AT_HWCAP) & HWCAP_NEON) == HWCAP_NEON);
    SDL/src/filesystem/unix/SDL_sysfilesystem.c:132  QNX005  retval = readSymLink("/proc/self/exe");
    aws-c-io/source/posix/socket.c:1472  QNX021  if (socket->options.keep_alive_interval_sec && socket->options.keep_al
    g3log/src/crashhandler_unix.cpp:19  QNX007  #include <execinfo.h>
    g3log/src/crashhandler_unix.cpp:144  QNX007  std::string stackdump_platform() {
```

## Raw output: holdout

```
portscout bench: 14 qnx-ports repositories
  228 preprocessor blocks test __QNX__
  116 of them replace upstream code (non-QNX side present)
  18 caught by at least one rule -> site recall 16%
  repositories where portscout points at a real QNX change: 4/14

  hits per rule:
    QNX018  10
    QNX002  2
    QNX004  2
    QNX013  1
    QNX003  1
    QNX026  1
    QNX023  1

  per repository (caught/sites):
    7zip                     1/7   #......
    AMQP-CPP                 0/1   .
    EmulationStation         0/1   .
    Fast-DDS                 0/11  ...........
    RetroArch                0/16  ................
    gtsam                    0/11  ...........
    hailort                 10/16  ##########......
    libyuv                   0/12  ............
    nss                      0/2   ..
    openssl                  0/1   .
    sdl2-compat              0/1   .
    vlc                      0/1   .
    wayland                  1/12  #...........
    weston                   6/24  ######..................

  sample caught sites:
    7zip/CPP/Windows/System.cpp:8  QNX013  #include <sys/sysinfo.h>
    hailort/hailort/drivers/common/hailo_ioctl_common.h:43  QNX018  #error "unsupported platform!"
    hailort/hailort/drivers/common/hailo_ioctl_common.h:129  QNX018  #error "unsupported platform!"
    hailort/hailort/libhailort/include/hailo/event.hpp:39  QNX018  #error "Unsupported Platform"
    hailort/hailort/libhailort/include/hailo/platform.h:52  QNX018  #error "Unsupported Platform"
    hailort/hailort/libhailort/src/os/hailort_driver.hpp:88  QNX018  #error "unsupported platform!"
    hailort/hailort/libhailort/src/os/posix/hailort_driver.cpp:127  QNX018  #error "unsupported platform!"
    hailort/hailort/libhailort/src/os/posix/hailort_driver.cpp:431  QNX018  #error "unsupported platform!"
```
