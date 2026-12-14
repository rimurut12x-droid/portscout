"""Scan a C/C++ source tree for QNX 8.0 porting problems."""
import os
import re
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

from .rules import SOURCE_RULES, BUILD_RULES, BY_ID, SOCKET_USE, SOCKET_LINK

SRC_EXT = {".c", ".h", ".cc", ".cpp", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".inl", ".ipp", ".m", ".mm"}
BUILD_NAMES = re.compile(r"^(CMakeLists\.txt|.*\.cmake|configure\.ac|configure\.in|Makefile(\.am|\.in)?|GNUmakefile|meson\.build|.*\.mk)$")
SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "build", "_build", "out", ".venv", "venv"}
VENDORED_DIRS = {"third_party", "third-party", "thirdparty", "3rdparty", "vendor", "vendored", "external", "extern", "deps"}

DIRECTIVE = re.compile(r"^\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)")
QNX_MACRO = re.compile(r"__QNX__|__QNXNTO__")
# Macros whose positive test excludes QNX: code under them never compiles there.
NON_QNX_OS = re.compile(
    r"\b(__linux__|__linux|linux|__gnu_linux__|__ANDROID__|__APPLE__|__MACH__|_WIN32|_WIN64|WIN32|_MSC_VER|"
    r"__FreeBSD__|__NetBSD__|__OpenBSD__|__DragonFly__|__sun|__HAIKU__|__CYGWIN__|__MINGW32__|__EMSCRIPTEN__|"
    r"__Fuchsia__|__hpux|_AIX|__GLIBC__|__GNU__|LINUX|DARWIN|ANDROID)\b")


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    line: int
    text: str

    def to_dict(self):
        d = asdict(self)
        r = BY_ID[self.rule]
        d.update(title=r.title, why=r.why, fix=r.fix, evidence=r.evidence)
        return d


PROBE = re.compile(r"\b(HAVE_\w+|\w+_HAVE_\w+|USE_\w+|\w+_USE_\w+|ENABLE_\w+|\w+_ENABLED?|\w+_SUPPORTED?)\b")
TOKEN = re.compile(r"[A-Za-z_]\w*")


def _alt_is_other_os(alt: str) -> bool:
    for conj in alt.split("&&"):
        c = conj.strip().strip("()").strip()
        if c.startswith("!"):
            continue
        toks = [x for x in TOKEN.findall(c) if x != "defined"]
        if toks and all(NON_QNX_OS.fullmatch(x) for x in toks):
            return True
    return False


def _classify(cond: str, kind: str):
    """State of a branch on QNX: False (never compiled there), True (QNX-only),
    "probe" (behind a configure feature probe), None (unknown, assume compiled)."""
    c = re.sub(r"/\*.*?\*/|//.*", "", cond).strip()
    if QNX_MACRO.search(c):
        if kind == "ifndef" or re.search(r"!\s*\(?\s*defined\s*\(?\s*__QNX", c):
            return False
        return True
    if kind == "ifndef":
        return None
    if kind == "ifdef":
        if NON_QNX_OS.fullmatch(c):
            return False
        return "probe" if PROBE.fullmatch(c) else None
    alts = c.replace("(", " ( ").replace(")", " ) ").split("||")
    if all(_alt_is_other_os(a) for a in alts):
        return False
    if "!" not in c and PROBE.search(c):
        return "probe"
    return None


def line_states(lines: List[str]) -> List[object]:
    """For each line: True (may compile on QNX), False (cannot), or "probe"."""
    out = []
    stack = []  # each: [state, claimed, qnx_mentioned]
    def state():
        st = True
        for f in stack:
            if f[0] is False:
                return False
            if f[0] == "probe":
                st = "probe"
        return st
    for line in lines:
        m = DIRECTIVE.match(line)
        if m:
            kind, rest = m.group(1), m.group(2)
            if kind in ("if", "ifdef", "ifndef"):
                st = _classify(rest, kind)
                stack.append([st, st is True, QNX_MACRO.search(rest) is not None])
            elif kind == "elif" and stack:
                fr = stack[-1]
                st = _classify(rest, "if")
                if fr[1]:
                    st = False
                fr[0] = st
                fr[1] = fr[1] or st is True
                fr[2] = fr[2] or QNX_MACRO.search(rest) is not None
            elif kind == "else" and stack:
                fr = stack[-1]
                if fr[1]:
                    fr[0] = False
                elif fr[0] is False and fr[2]:
                    fr[0] = True
                else:
                    fr[0] = None
            elif kind == "endif" and stack:
                stack.pop()
        out.append(state())
    return out


def active_lines(lines: List[str]) -> List[bool]:
    return [s is True for s in line_states(lines)]


PLATFORM_FILE = re.compile(
    r"(^|[/_.\-])(linux|android|darwin|macos|osx|apple|ios|win|win32|win64|windows|mingw|cygwin|os390|zos|aix|sunos|"
    r"solaris|freebsd|openbsd|netbsd|dragonfly|haiku|fuchsia|emscripten|kqueue|epoll|io_uring|inotify|procfs|"
    r"sysinfo|systemd|netlink)([/_.\-]|$)", re.I)


def is_platform_file(rel: str) -> bool:
    return bool(PLATFORM_FILE.search(rel.replace(os.sep, "/")))


def _read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def strip_comments(text: str, strings: bool = False) -> str:
    """Blank out comments (and string literals when strings=True), keeping line numbers."""
    def repl(m):
        s = m.group(0)
        if s.startswith("/*") or s.startswith("//"):
            return re.sub(r"[^\n]", " ", s)
        if strings and s[0] in "\"'":
            return s[0] + " " * (len(s) - 2) + s[-1]
        return s
    return re.sub(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", repl, text, flags=re.S)


def iter_files(root: str, vendored: bool = False):
    skip = SKIP_DIRS if vendored else SKIP_DIRS | VENDORED_DIRS
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d.lower() not in skip and not d.startswith("."))
        for f in sorted(fn):
            yield os.path.join(dp, f)


def _in_os_switch(lines, i, back=40):
    """True when the #error at line i closes an #if/#elif chain that tests OS macros."""
    depth = 0
    for j in range(i - 1, max(-1, i - back), -1):
        m = DIRECTIVE.match(lines[j])
        if not m:
            continue
        kind, rest = m.group(1), m.group(2)
        if kind == "endif":
            depth += 1
        elif kind in ("if", "ifdef", "ifndef"):
            if depth == 0:
                return bool(NON_QNX_OS.search(rest))
            depth -= 1
        elif kind == "elif" and depth == 0 and NON_QNX_OS.search(rest):
            return True
    return False


def scan_source(path: str, rel: str):
    """Return (findings, suppressed) where suppressed counts hits behind a
    feature probe, in another OS's branch, or in a platform-specific file."""
    try:
        raw = _read(path)
    except OSError:
        return [], {}
    text = strip_comments(raw)
    lines = text.splitlines()
    rawlines = raw.splitlines()
    states = line_states(lines)
    platform = is_platform_file(rel)
    found, sup = [], {"other_os": 0, "probe": 0, "platform_file": 0}
    for i, line in enumerate(lines):
        for r in SOURCE_RULES:
            if not r.regex.search(line):
                continue
            if r.id == "QNX018" and not _in_os_switch(lines, i):
                continue
            if states[i] is False:
                sup["other_os"] += 1
            elif states[i] == "probe":
                sup["probe"] += 1
            elif platform:
                sup["platform_file"] += 1
            else:
                found.append(Finding(r.id, r.severity, rel, i + 1, rawlines[i].strip()[:160]))
    return found, sup


@dataclass
class Report:
    root: str
    files_scanned: int
    source_files: int
    build_files: int
    loc: int
    build_system: str
    findings: List[Finding]
    suppressed: Dict[str, int] = None

    def counts(self) -> Dict[str, int]:
        c = {"blocker": 0, "warn": 0, "check": 0}
        for f in self.findings:
            c[f.severity] += 1
        return c

    def by_rule(self) -> Dict[str, List[Finding]]:
        d: Dict[str, List[Finding]] = {}
        for f in self.findings:
            d.setdefault(f.rule, []).append(f)
        order = {"blocker": 0, "warn": 1, "check": 2}
        return dict(sorted(d.items(), key=lambda kv: (order[BY_ID[kv[0]].severity], -len(kv[1]), kv[0])))

    def readiness(self) -> int:
        """0-100. Each distinct blocker rule costs 15, warn 5, check 2."""
        cost = 0
        for rid in self.by_rule():
            cost += {"blocker": 15, "warn": 5, "check": 2}[BY_ID[rid].severity]
        return max(0, 100 - cost)

    def to_dict(self):
        return {
            "root": self.root, "files_scanned": self.files_scanned, "source_files": self.source_files,
            "build_files": self.build_files, "loc": self.loc, "build_system": self.build_system,
            "counts": self.counts(), "readiness": self.readiness(), "suppressed": self.suppressed or {},
            "findings": [f.to_dict() for f in self.findings],
        }


def detect_build_system(root: str) -> str:
    names = set(os.listdir(root))
    if "CMakeLists.txt" in names:
        return "cmake"
    if "meson.build" in names:
        return "meson"
    if names & {"configure.ac", "configure.in", "configure"}:
        return "autotools"
    if names & {"Makefile", "GNUmakefile", "makefile"}:
        return "make"
    return "unknown"


def scan(root: str, vendored: bool = False) -> Report:
    root = os.path.abspath(root)
    findings: List[Finding] = []
    n_files = n_src = n_build = loc = 0
    uses_socket: Optional[Finding] = None
    uses_socket_secondary = False
    links_socket = False
    config_subs = []
    suppressed: Dict[str, int] = {}
    for path in iter_files(root, vendored):
        rel = os.path.relpath(path, root)
        name = os.path.basename(path)
        n_files += 1
        ext = os.path.splitext(name)[1].lower()
        if ext in SRC_EXT:
            n_src += 1
            fs, sup = scan_source(path, rel)
            findings.extend(fs)
            for k, v in sup.items():
                suppressed[k] = suppressed.get(k, 0) + v
            try:
                body = _read(path)
            except OSError:
                continue
            loc += body.count("\n")
            secondary = re.search(r"(^|/)(examples?|samples?|tests?|demo|tools)/", rel.replace(os.sep, "/"))
            if (uses_socket is None or (uses_socket_secondary and not secondary)) and not is_platform_file(rel):
                clean = strip_comments(body, strings=True).splitlines()
                act = active_lines(clean)
                for i, l in enumerate(clean):
                    if act[i] and SOCKET_USE.search(l):
                        uses_socket = Finding("QNXB01", "blocker", rel, i + 1, body.splitlines()[i].strip()[:160])
                        uses_socket_secondary = bool(secondary)
                        break
        elif BUILD_NAMES.match(name):
            n_build += 1
            try:
                body = _read(path)
            except OSError:
                continue
            if SOCKET_LINK.search(body):
                links_socket = True
            for r in BUILD_RULES:
                if not r.pattern or (r.files and not re.search(r.files, name)):
                    continue
                for i, l in enumerate(body.splitlines()):
                    if l.lstrip().startswith("#") and name != "configure.ac":
                        continue
                    if r.regex.search(l):
                        findings.append(Finding(r.id, r.severity, rel, i + 1, l.strip()[:160]))
        elif name == "config.sub":
            config_subs.append((path, rel))
    if uses_socket and not links_socket:
        findings.append(uses_socket)
    for path, rel in config_subs:
        body = _read(path)
        if "nto-qnx" not in body:
            findings.append(Finding("QNXB04", "blocker", rel, 1, "config.sub has no nto-qnx* entry"))
    findings.sort(key=lambda f: (f.file, f.line, f.rule))
    return Report(root, n_files, n_src, n_build, loc, detect_build_system(root), findings, suppressed)
