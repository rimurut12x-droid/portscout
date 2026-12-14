import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from portscout import bench, report  # noqa: E402
from portscout.rules import ALL_RULES  # noqa: E402
from portscout.scaffold import generate  # noqa: E402
from portscout.scanner import line_states, scan  # noqa: E402

FIX = os.path.join(HERE, "fixtures")


def rules_at(rep, file):
    return {(f.rule, f.line) for f in rep.findings if f.file == file}


class RuleSet(unittest.TestCase):
    def test_ids_unique_and_complete(self):
        ids = [r.id for r in ALL_RULES]
        self.assertEqual(len(ids), len(set(ids)))
        for r in ALL_RULES:
            self.assertIn(r.severity, ("blocker", "warn", "check"))
            self.assertTrue(r.why and r.fix and r.title)


class Preprocessor(unittest.TestCase):
    def test_states(self):
        src = """a
#ifdef __linux__
b
#else
c
#endif
#ifndef __QNX__
d
#else
e
#endif
#if defined(__linux__) || defined(__APPLE__)
f
#endif
#ifdef HAVE_EPOLL
g
#endif
#if defined(__linux__) || defined(MY_FLAG)
h
#endif""".splitlines()
        st = dict(zip(src, line_states(src)))
        self.assertIs(st["a"], True)
        self.assertIs(st["b"], False)
        self.assertIs(st["c"], True)
        self.assertIs(st["d"], False)
        self.assertIs(st["e"], True)
        self.assertIs(st["f"], False)
        self.assertEqual(st["g"], "probe")
        self.assertIs(st["h"], True)  # unknown flag may be set on QNX: keep it


class Scan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = scan(os.path.join(FIX, "linuxy"))
        cls.ok = scan(os.path.join(FIX, "portable"))

    def test_source_findings(self):
        hits = rules_at(self.rep, os.path.join("src", "main.c"))
        rules = {r for r, _ in hits}
        for rid in ("QNX001", "QNX002", "QNX005", "QNX013"):
            self.assertIn(rid, rules)
        # guarded or commented code is not reported
        self.assertNotIn("QNX009", rules)   # prctl under __linux__
        self.assertNotIn("QNX008", rules)   # affinity under linux||freebsd
        self.assertNotIn("QNX004", rules)   # CLOCK_MONOTONIC_RAW under #ifndef __QNX__
        self.assertNotIn("QNX006", rules)   # sendfile behind HAVE_SENDFILE probe
        self.assertNotIn(("QNX001", 6), hits)  # comment

    def test_suppressed_counts(self):
        s = self.rep.suppressed
        self.assertGreaterEqual(s["other_os"], 3)
        self.assertEqual(s["probe"], 1)
        self.assertGreaterEqual(s["platform_file"], 1)  # linux_backend.c

    def test_os_switch_error(self):
        self.assertIn(("QNX018", 8), rules_at(self.rep, os.path.join("src", "net.c")))

    def test_build_rules(self):
        rules = {f.rule for f in self.rep.findings}
        self.assertIn("QNXB01", rules)  # socket() without libsocket
        self.assertIn("QNXB02", rules)  # -std=c89
        self.assertIn("QNXB03", rules)  # rt dl
        sock = [f for f in self.rep.findings if f.rule == "QNXB01"][0]
        self.assertIn("socket(", sock.text)  # points at code, not a string literal

    def test_portable_is_clean(self):
        self.assertEqual(self.ok.counts(), {"blocker": 0, "warn": 0, "check": 0})
        self.assertEqual(self.ok.readiness(), 100)

    def test_readiness_orders(self):
        self.assertLess(self.rep.readiness(), self.ok.readiness())


class Output(unittest.TestCase):
    def test_formats(self):
        rep = scan(os.path.join(FIX, "linuxy"))
        self.assertIn("QNX001", report.text(rep, color=False))
        self.assertIn("| QNX001 | blocker |", report.markdown(rep))
        d = json.loads(report.as_json(rep))
        self.assertEqual(d["counts"]["blocker"], rep.counts()["blocker"])
        self.assertIn("<html", report.as_html(rep))

    def test_cli_fail_on(self):
        env = dict(os.environ, PYTHONPATH=ROOT)
        bad = subprocess.run([sys.executable, "-m", "portscout", "scan", os.path.join(FIX, "linuxy"), "--fail-on", "blocker"],
                             env=env, capture_output=True)
        good = subprocess.run([sys.executable, "-m", "portscout", "scan", os.path.join(FIX, "portable"), "--fail-on", "blocker"],
                              env=env, capture_output=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(good.returncode, 0)


class Scaffold(unittest.TestCase):
    def test_cmake_layout(self):
        rep = scan(os.path.join(FIX, "linuxy"))
        with tempfile.TemporaryDirectory() as d:
            files = generate(rep, "linuxy", d)
            for f in ("Makefile", "common.mk", "qnx.nto.toolchain.cmake", "nto-aarch64-le/Makefile",
                      "nto-x86_64-o/Makefile", "README.md"):
                self.assertIn(f, files)
            with open(os.path.join(d, "common.mk")) as fh:
                common = fh.read()
            self.assertIn("-lsocket", common)  # QNXB01 fed into the build
            self.assertIn("qtargets.mk", common)
            with open(os.path.join(d, "README.md")) as fh:
                readme = fh.read()
            self.assertIn("QNX001", readme)


    def test_meson_cross_file(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            with open(os.path.join(src, "meson.build"), "w") as fh:
                fh.write("project('m', 'c')\nexecutable('m', 'm.c')\n")
            with open(os.path.join(src, "m.c"), "w") as fh:
                fh.write("#include <sys/socket.h>\nint main(void){return socket(2,1,0);}\n")
            rep = scan(src)
            self.assertEqual(rep.build_system, "meson")
            generate(rep, "m", out)
            rule = []
            with open(os.path.join(out, "common.mk")) as fh:
                keep = False
                for line in fh:
                    if line.startswith("qnx_cross.txt:"):
                        keep = True
                    elif line.startswith("ifndef NO_TARGET_OVERRIDE"):
                        keep = False
                    if keep:
                        rule.append(line)
            mk = os.path.join(out, "cross.mk")
            with open(mk, "w") as fh:
                fh.writelines(rule)
            subprocess.run(["make", "-s", "-f", mk, "qnx_cross.txt", "QNX_HOST=/q", "CPU=x86_64", "CPUVARDIR=x86_64"],
                           cwd=out, check=True)
            import configparser
            cp = configparser.ConfigParser()
            cp.read(os.path.join(out, "qnx_cross.txt"))
            self.assertEqual(cp["host_machine"]["system"], "'qnx'")
            self.assertIn("-lsocket", cp["built-in options"]["c_link_args"])


class Bench(unittest.TestCase):
    def test_sites(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "repo"))
            with open(os.path.join(FIX, "forklike", "a.c")) as src, open(os.path.join(d, "repo", "a.c"), "w") as dst:
                dst.write(src.read())
            sites = bench.run(d)
            s = bench.summarize(sites)
            self.assertEqual(s["qnx_blocks"], 3)
            self.assertEqual(s["replacement_sites"], 3)
            self.assertEqual(s["caught"], 2)  # epoll and execinfo, not vector_size
            self.assertEqual(s["per_rule"], {"QNX001": 1, "QNX007": 1})


if __name__ == "__main__":
    unittest.main()
