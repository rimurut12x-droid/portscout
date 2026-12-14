"""Measure portscout against real QNX ports.

Input: a directory holding checkouts of qnx-ports forks (one sub-directory
per repository). Every preprocessor block in those forks whose condition
mentions __QNX__ is a place where a maintainer had to change upstream code.
When such a block has a non-QNX side (the original code kept for other
platforms), that side is what an upstream porter would have faced.

A site counts as caught when at least one portscout source rule matches the
non-QNX side. The report lists caught and missed sites so the numbers can be
checked by hand.
"""
import collections
import os
import re

from .rules import SOURCE_RULES
from .scanner import SRC_EXT, strip_comments, _read

DIRECTIVE = re.compile(r"^\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)")
QNX_RE = re.compile(r"__QNX__|__QNXNTO__")
SKIP = {".git", "third_party", "3rdparty", "external", "vendor", "node_modules"}


def qnx_sites(lines):
    """Yield (line, cond, qnx_side, other_side) for blocks that test __QNX__."""
    stack = []
    for i, line in enumerate(lines):
        m = DIRECTIVE.match(line)
        if not m:
            for fr in stack:
                fr["cur"].append(line)
            continue
        kind, rest = m.group(1), m.group(2)
        if kind in ("if", "ifdef", "ifndef"):
            q = QNX_RE.search(rest) is not None
            neg = kind == "ifndef" or bool(re.search(r"!\s*\(?\s*defined\s*\(?\s*__QNX", rest))
            stack.append({"start": i + 1, "cond": rest.strip(), "qnx": q,
                          "side": (not neg) if q else None, "parts": [], "cur": []})
        elif kind in ("elif", "else") and stack:
            fr = stack[-1]
            fr["parts"].append((fr["side"], fr["cur"]))
            fr["cur"] = []
            if kind == "elif":
                if QNX_RE.search(rest):
                    fr["qnx"] = True
                    fr["side"] = not re.search(r"!\s*\(?\s*defined", rest)
                else:
                    fr["side"] = False if fr["qnx"] else None
            else:
                fr["side"] = (not fr["side"]) if fr["side"] is not None else None
        elif kind == "endif" and stack:
            fr = stack.pop()
            fr["parts"].append((fr["side"], fr["cur"]))
            body = [l for _, part in fr["parts"] for l in part]
            for parent in stack:
                parent["cur"].extend(body)
            if fr["qnx"]:
                q = [l for s, part in fr["parts"] if s for l in part]
                o = [l for s, part in fr["parts"] if s is False for l in part]
                yield fr["start"], fr["cond"], q, o


def _meaningful(lines):
    text = strip_comments("\n".join(lines))
    return [l for l in text.splitlines() if l.strip() and not l.strip().startswith("#") or
            l.strip().startswith("#include") or l.strip().startswith("#error")]


def run(forks_dir):
    sites = []
    for repo in sorted(os.listdir(forks_dir)):
        base = os.path.join(forks_dir, repo)
        if not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = sorted(d for d in dn if d not in SKIP)
            for f in sorted(fn):
                if os.path.splitext(f)[1].lower() not in SRC_EXT:
                    continue
                p = os.path.join(dp, f)
                try:
                    lines = _read(p).splitlines()
                except OSError:
                    continue
                for start, cond, q, o in qnx_sites(lines):
                    other = _meaningful(o)
                    hits = sorted({r.id for r in SOURCE_RULES for l in other if r.regex.search(l)})
                    sites.append({"repo": repo, "file": os.path.relpath(p, forks_dir), "line": start,
                                  "cond": cond, "replaces_code": bool(other), "rules": hits,
                                  "other": other[:12]})
    return sites


def summarize(sites):
    repl = [s for s in sites if s["replaces_code"]]
    caught = [s for s in repl if s["rules"]]
    per_rule = collections.Counter(r for s in caught for r in s["rules"])
    per_repo = collections.defaultdict(lambda: [0, 0])
    for s in repl:
        per_repo[s["repo"]][0] += 1
        per_repo[s["repo"]][1] += bool(s["rules"])
    return {
        "repos": len({s["repo"] for s in sites}),
        "qnx_blocks": len(sites),
        "replacement_sites": len(repl),
        "caught": len(caught),
        "recall": (len(caught) / len(repl)) if repl else 0.0,
        "repos_with_replacements": len(per_repo),
        "repos_with_a_catch": sum(1 for v in per_repo.values() if v[1]),
        "per_rule": dict(per_rule.most_common()),
        "per_repo": {k: {"sites": v[0], "caught": v[1]} for k, v in sorted(per_repo.items())},
    }


def render(summary, sites, show=8):
    s = summary
    out = [f"portscout bench: {s['repos']} qnx-ports repositories",
           f"  {s['qnx_blocks']} preprocessor blocks test __QNX__",
           f"  {s['replacement_sites']} of them replace upstream code (non-QNX side present)",
           f"  {s['caught']} caught by at least one rule -> site recall {s['recall']:.0%}",
           f"  repositories where portscout points at a real QNX change: "
           f"{s['repos_with_a_catch']}/{s['repos_with_replacements']}", "",
           "  hits per rule:"]
    for rid, n in s["per_rule"].items():
        out.append(f"    {rid}  {n}")
    out += ["", "  per repository (caught/sites):"]
    for repo, v in s["per_repo"].items():
        bar = "#" * v["caught"] + "." * (v["sites"] - v["caught"])
        out.append(f"    {repo:<22} {v['caught']:>3}/{v['sites']:<3} {bar[:40]}")
    caught = [x for x in sites if x["rules"]][:show]
    if caught:
        out += ["", "  sample caught sites:"]
        for x in caught:
            out.append(f"    {x['file']}:{x['line']}  {','.join(x['rules'])}  {x['other'][0].strip()[:70]}")
    return "\n".join(out)
