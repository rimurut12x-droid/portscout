"""portscout command line."""
import argparse
import json
import os
import sys

from . import __version__
from .rules import ALL_RULES


def cmd_scan(a):
    from .scanner import scan
    from . import report
    rep = scan(a.path, vendored=a.vendored)
    if a.format == "json":
        body = report.as_json(rep)
    elif a.format == "md":
        body = report.markdown(rep, limit=a.limit)
    elif a.format == "html":
        body = report.as_html(rep, limit=a.limit)
    else:
        body = report.text(rep, limit=a.limit, color=True if a.color else (False if a.no_color else None))
    if a.output:
        with open(a.output, "w") as f:
            f.write(body)
        print(f"wrote {a.output}")
    else:
        print(body)
    if a.fail_on:
        sev = {"blocker": ("blocker",), "warn": ("blocker", "warn"), "check": ("blocker", "warn", "check")}[a.fail_on]
        if any(f.severity in sev for f in rep.findings):
            return 1
    return 0


def cmd_scaffold(a):
    from .scanner import scan
    from .scaffold import generate
    rep = scan(a.path)
    name = a.name or os.path.basename(os.path.abspath(a.path).rstrip("/"))
    out = a.out or os.path.join("ports", name)
    files = generate(rep, name, out)
    print(f"portscout: wrote {len(files)} files to {out} (build system: {rep.build_system})")
    for f in files:
        print(f"  {f}")
    return 0


def cmd_bench(a):
    from . import bench
    sites = bench.run(a.forks)
    summary = bench.summarize(sites)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"summary": summary, "sites": sites}, f, indent=1)
    print(bench.render(summary, sites))
    return 0


def cmd_rules(a):
    for r in ALL_RULES:
        print(f"{r.id}  {r.severity:<7}  {r.title}")
        if a.verbose:
            print(f"    why: {r.why}\n    fix: {r.fix}")
            for e in r.evidence:
                print(f"    seen in: {e}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="portscout", description="Find what stops a C/C++ project from building on QNX 8.0.")
    p.add_argument("--version", action="version", version=f"portscout {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="scan a source tree and report QNX porting issues")
    s.add_argument("path")
    s.add_argument("-f", "--format", choices=["text", "md", "json", "html"], default="text")
    s.add_argument("-o", "--output")
    s.add_argument("-n", "--limit", type=int, default=3, help="locations shown per rule")
    s.add_argument("--fail-on", choices=["blocker", "warn", "check"], help="exit 1 when findings at this level exist (CI)")
    s.add_argument("--no-color", action="store_true")
    s.add_argument("--color", action="store_true", help="force ANSI colour (e.g. in CI logs)")
    s.add_argument("--vendored", action="store_true", help="also scan third_party/, vendor/, deps/ ...")
    s.set_defaults(fn=cmd_scan)

    g = sub.add_parser("scaffold", help="write a starter port in the qnx-ports/build-files layout")
    g.add_argument("path")
    g.add_argument("--name")
    g.add_argument("--out")
    g.set_defaults(fn=cmd_scaffold)

    b = sub.add_parser("bench", help="measure the rules against checkouts of qnx-ports forks")
    b.add_argument("forks", help="directory containing qnx-ports repository checkouts")
    b.add_argument("--json", help="write every site and verdict to this file")
    b.set_defaults(fn=cmd_bench)

    r = sub.add_parser("rules", help="list the rule set")
    r.add_argument("-v", "--verbose", action="store_true")
    r.set_defaults(fn=cmd_rules)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
