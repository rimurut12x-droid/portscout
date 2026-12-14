"""Render a scan Report as terminal text, Markdown, JSON or HTML."""
import html
import json
import os
import sys

from .rules import BY_ID

SEV_ORDER = ("blocker", "warn", "check")
COLORS = {"blocker": "\033[31m", "warn": "\033[33m", "check": "\033[36m", "dim": "\033[2m", "bold": "\033[1m", "end": "\033[0m"}


def _c(name, s, color):
    return f"{COLORS[name]}{s}{COLORS['end']}" if color else s


def verdict(rep):
    c = rep.counts()
    if c["blocker"]:
        return "needs porting work"
    if c["warn"]:
        return "likely builds, review warnings"
    return "no known blockers"


def text(rep, limit=3, color=None):
    if color is None:
        color = sys.stdout.isatty()
    c = rep.counts()
    name = os.path.basename(rep.root.rstrip("/"))
    out = []
    out.append(_c("bold", f"portscout: {name}  (target: QNX 8.0)", color))
    out.append(f"  {rep.source_files} source files, {rep.loc:,} lines, build system: {rep.build_system}")
    out.append(f"  readiness {rep.readiness()}/100 - {verdict(rep)}")
    out.append("  " + "  ".join(_c(s, f"{c[s]} {s}", color) for s in SEV_ORDER))
    sup = rep.suppressed or {}
    if sum(sup.values()):
        out.append(_c("dim", f"  skipped {sup.get('other_os', 0)} hits in other-OS branches, "
                             f"{sup.get('probe', 0)} behind HAVE_/USE_ probes, "
                             f"{sup.get('platform_file', 0)} in platform-specific files", color))
    out.append("")
    for rid, fs in rep.by_rule().items():
        r = BY_ID[rid]
        out.append(_c(r.severity, f"[{r.severity.upper()}] {rid} {r.title}", color) + f"  ({len(fs)})")
        out.append(f"    why: {r.why}")
        out.append(f"    fix: {r.fix}")
        if r.evidence:
            out.append(_c("dim", f"    seen in: {r.evidence[0]}", color))
        for f in fs[:limit]:
            out.append(f"    {f.file}:{f.line}  " + _c("dim", f.text, color))
        if len(fs) > limit:
            out.append(_c("dim", f"    ... {len(fs) - limit} more", color))
        out.append("")
    if not rep.findings:
        out.append("No QNX porting issues found by the current rule set.")
    return "\n".join(out)


def markdown(rep, limit=10):
    c = rep.counts()
    name = os.path.basename(rep.root.rstrip("/"))
    out = [f"# QNX 8.0 porting report: {name}", "",
           f"- Source files: {rep.source_files} ({rep.loc:,} lines)",
           f"- Build system: {rep.build_system}",
           f"- Readiness: **{rep.readiness()}/100** ({verdict(rep)})",
           f"- Findings: {c['blocker']} blocker, {c['warn']} warn, {c['check']} check", ""]
    sup = rep.suppressed or {}
    if sum(sup.values()):
        out += [f"Skipped as not compiled on QNX: {sup.get('other_os', 0)} hits in other-OS branches, "
                f"{sup.get('probe', 0)} behind feature probes, {sup.get('platform_file', 0)} in platform-specific files.", ""]
    out += ["| Rule | Severity | Hits | Issue |", "|---|---|---|---|"]
    for rid, fs in rep.by_rule().items():
        r = BY_ID[rid]
        out.append(f"| {rid} | {r.severity} | {len(fs)} | {r.title} |")
    out.append("")
    for rid, fs in rep.by_rule().items():
        r = BY_ID[rid]
        out += [f"## {rid}: {r.title}", "", f"**Why:** {r.why}", "", f"**Fix:** {r.fix}", ""]
        if r.evidence:
            out += ["**Seen in qnx-ports:**", ""] + [f"- {e}" for e in r.evidence] + [""]
        for f in fs[:limit]:
            out.append(f"- `{f.file}:{f.line}` `{f.text.replace('`', '')}`")
        if len(fs) > limit:
            out.append(f"- ... {len(fs) - limit} more")
        out.append("")
    return "\n".join(out)


def as_json(rep):
    return json.dumps(rep.to_dict(), indent=2)


def as_html(rep, limit=25):
    c = rep.counts()
    name = html.escape(os.path.basename(rep.root.rstrip("/")))
    sup = rep.suppressed or {}
    rows = []
    for rid, fs in rep.by_rule().items():
        r = BY_ID[rid]
        items = "".join(
            f"<li><code>{html.escape(f.file)}:{f.line}</code> <span class=src>{html.escape(f.text)}</span></li>"
            for f in fs[:limit])
        more = f"<li class=more>... {len(fs) - limit} more</li>" if len(fs) > limit else ""
        ev = "".join(f"<li>{html.escape(e)}</li>" for e in r.evidence)
        ev_html = f"<div class=ev><b>Seen in qnx-ports</b><ul>{ev}</ul></div>" if ev else ""
        rows.append(f"""
<section class="rule {r.severity}">
  <header><span class=sev>{r.severity}</span><span class=id>{rid}</span><h2>{html.escape(r.title)}</h2><span class=n>{len(fs)}</span></header>
  <p><b>Why</b> {html.escape(r.why)}</p>
  <p><b>Fix</b> {html.escape(r.fix)}</p>
  {ev_html}
  <ul class=hits>{items}{more}</ul>
</section>""")
    score = rep.readiness()
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<title>portscout: {name}</title>
<style>
:root{{--bg:#0e1116;--card:#161b22;--line:#2a313c;--fg:#e6edf3;--dim:#8b949e;--red:#f85149;--amber:#d29922;--cyan:#39c5cf;--green:#3fb950}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,Segoe UI,Inter,sans-serif}}
main{{max-width:980px;margin:0 auto;padding:40px 24px}}
h1{{font-size:28px;margin:0 0 4px}}.sub{{color:var(--dim);margin:0 0 28px}}
.top{{display:grid;grid-template-columns:180px 1fr;gap:20px;margin-bottom:28px}}
.score{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;text-align:center}}
.score b{{display:block;font-size:52px;line-height:1;color:{'var(--red)' if score < 50 else 'var(--amber)' if score < 85 else 'var(--green)'}}}
.score span{{color:var(--dim);font-size:13px}}
.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
.stat b{{font-size:30px;display:block}}.stat.blocker b{{color:var(--red)}}.stat.warn b{{color:var(--amber)}}.stat.check b{{color:var(--cyan)}}
.meta{{color:var(--dim);font-size:13px;grid-column:1/-1}}
.rule{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--dim);border-radius:10px;padding:16px 20px;margin:14px 0}}
.rule.blocker{{border-left-color:var(--red)}}.rule.warn{{border-left-color:var(--amber)}}.rule.check{{border-left-color:var(--cyan)}}
.rule header{{display:flex;align-items:center;gap:10px}}.rule h2{{font-size:17px;margin:0;flex:1}}
.sev{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;padding:2px 8px;border-radius:99px;background:#222a35}}
.blocker .sev{{color:var(--red)}}.warn .sev{{color:var(--amber)}}.check .sev{{color:var(--cyan)}}
.id{{color:var(--dim);font-family:ui-monospace,Menlo,monospace;font-size:13px}}.n{{font-weight:600}}
.rule p{{margin:8px 0;color:#c9d1d9}}.ev{{font-size:13px;color:var(--dim)}}.ev ul{{margin:4px 0 0 18px;padding:0}}
.hits{{list-style:none;padding:0;margin:10px 0 0;font-size:13px}}.hits li{{padding:4px 0;border-top:1px solid var(--line)}}
code{{font-family:ui-monospace,Menlo,monospace;color:#79c0ff}}.src{{color:var(--dim);font-family:ui-monospace,Menlo,monospace}}
.more{{color:var(--dim)}}footer{{color:var(--dim);font-size:12px;margin-top:32px}}
</style></head><body><main>
<h1>{name}</h1><p class=sub>QNX 8.0 porting report by portscout</p>
<div class=top>
  <div class=score><b>{score}</b><span>readiness / 100</span></div>
  <div class=stats>
    <div class="stat blocker"><b>{c['blocker']}</b>blockers</div>
    <div class="stat warn"><b>{c['warn']}</b>warnings</div>
    <div class="stat check"><b>{c['check']}</b>to check</div>
    <div class=meta>{rep.source_files} source files, {rep.loc:,} lines, build system {html.escape(rep.build_system)}.
    Skipped {sup.get('other_os', 0)} hits in other-OS branches, {sup.get('probe', 0)} behind feature probes,
    {sup.get('platform_file', 0)} in platform-specific files.</div>
  </div>
</div>
{''.join(rows) or '<p>No QNX porting issues found by the current rule set.</p>'}
<footer>Rules are derived from patches in the qnx-ports organisation. Severity "check" means support depends on SDP version; verify against your SDP headers.</footer>
</main></body></html>"""
