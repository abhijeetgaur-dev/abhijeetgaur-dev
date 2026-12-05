"""Nightly refresh: rebuilds header.svg from real PR data and updates README sections."""
import html, json, os, re, urllib.request, xml.etree.ElementTree as ET

USER = "abhijeetgaur-dev"
SKIP_OWNERS = {USER.lower(), "krgyaan"}   # own repos + work repo
MAX_REPOS = 6
FEED = "https://gaurbage.com/rss.xml"
README = "readme.md" if os.path.exists("readme.md") else "README.md"

def get(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def upstream_prs():
    q = f"author:{USER}+type:pr+sort:created-desc"
    out = []
    for pr in json.loads(get(f"https://api.github.com/search/issues?q={q}&per_page=100"))["items"]:
        repo = pr["repository_url"].split("/repos/")[1]
        if repo.split("/")[0].lower() in SKIP_OWNERS:
            continue
        merged_at = (pr.get("pull_request") or {}).get("merged_at")
        if pr["state"] == "closed" and not merged_at:
            continue
        out.append({"repo": repo, "title": pr["title"].strip(), "url": pr["html_url"], "merged_at": merged_at})
    return out

def shipped_md(prs):
    seen, lines = set(), []
    for p in prs:
        if p["repo"] in seen:
            continue
        seen.add(p["repo"])
        tag = "✅ merged" if p["merged_at"] else "🔍 in review"
        lines.append(f"- **{p['repo']}**: [{p['title']}]({p['url']}) <sub>{tag}</sub>")
        if len(lines) == MAX_REPOS:
            break
    return "\n".join(lines)

def header_svg(prs):
    merged = sorted([p for p in prs if p["merged_at"]], key=lambda p: p["merged_at"], reverse=True)
    projects = len({p["repo"] for p in merged})
    recent, seen = [], set()
    for p in merged:                      # latest merge per project, 4 projects
        if p["repo"] not in seen:
            seen.add(p["repo"]); recent.append(p)
        if len(recent) == 4:
            break
    def short(s, n):
        return s if len(s) <= n else s[: n - 1] + "…"
    rows = [
        ("cmd", "whoami"),
        ("out", "Abhijeet Gaur. backend engineer, deep into AI."),
        ("cmd", "cat now.txt"),
        ("out", "APIs, queues & databases · AI agents, RAG & MCP · patches to open source"),
        ("cmd", "gh search prs --author @me --merged"),
    ]
    for p in recent:
        name = p["repo"].split("/")[1]
        rows.append(("pr", f"✓ {name:<12} {short(p['title'], 58)}"))
    rows += [
        ("dim", f"  {len(merged)} merged across {projects} projects, and counting"),
        ("cmd", "status"),
        ("hot", "still building. probably shipping something at 2am"),
    ]
    FS, LH, X0, Y0, W = 22, 37, 76, 112, 1600
    CW = FS * 0.602
    H = Y0 + (len(rows) - 1) * LH + 70
    colors = {"out": "#8a8f97", "pr": "#9fd197", "dim": "#5d6168", "hot": "#d9b779"}
    t, defs, parts = 0.5, [], []
    for i, (kind, txt) in enumerate(rows):
        y = Y0 + i * LH
        if kind == "cmd":
            p0 = 2 * CW + 2
            w = (len(txt) + 2) * CW + 8
            d = max(0.35, min(1.2, len(txt) * 0.05))
            defs.append(f'<clipPath id="c{i}"><rect x="{X0-2}" y="{y-FS-4}" height="{FS+12}" width="{p0:.0f}">'
                        f'<animate attributeName="width" from="{p0:.0f}" to="{w:.0f}" begin="{t:.2f}s" dur="{d:.2f}s" fill="freeze"/></rect></clipPath>')
            parts.append(f'<g opacity="0" clip-path="url(#c{i})"><set attributeName="opacity" to="1" begin="{t-0.3:.2f}s" fill="freeze"/>'
                         f'<text x="{X0}" y="{y}" xml:space="preserve"><tspan fill="#9fd197">$</tspan><tspan fill="#f6f2e9"> {html.escape(txt)}</tspan></text></g>')
            t += d + 0.3
        else:
            parts.append(f'<text x="{X0}" y="{y}" fill="{colors[kind]}" opacity="0" xml:space="preserve">{html.escape(txt)}'
                         f'<set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/></text>')
            t += 0.18 if kind in ("pr", "dim") else 0.55
    cy = Y0 + (len(rows) - 1) * LH
    cx = X0 + len(rows[-1][1]) * CW + 6
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace" font-size="{FS}">
<defs>{''.join(defs)}</defs>
<rect width="{W}" height="{H}" rx="12" fill="#111214"/>
<circle cx="40" cy="38" r="7" fill="#3a3d42"/><circle cx="64" cy="38" r="7" fill="#3a3d42"/><circle cx="88" cy="38" r="7" fill="#3a3d42"/>
<text x="{W/2}" y="44" fill="#52565d" font-size="15" text-anchor="middle">abhijeet@gaurbage: ~</text>
{''.join(parts)}
<rect x="{cx:.0f}" y="{cy-FS+2}" width="11" height="{FS+2}" fill="#9fd197" opacity="0"><set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/><animate attributeName="fill-opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1.1s" begin="{t:.2f}s" repeatCount="indefinite"/></rect>
<text x="{W-76}" y="{H-30}" fill="#52565d" font-size="15" text-anchor="end">gaurbage.com</text>
</svg>
'''

def writing_md():
    root = ET.fromstring(get(FEED, accept="application/rss+xml"))
    posts = [f"- [{i.findtext('title').strip()}]({i.findtext('link').strip()})" for i in root.iter("item")]
    return "\n".join(posts[:5])

def replace(text, name, body):
    pat = re.compile(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)", re.S)
    return pat.sub(lambda m: m.group(1) + "\n" + body + "\n" + m.group(2), text)

readme = open(README, encoding="utf-8").read()
try:
    prs = upstream_prs()
    readme = replace(readme, "shipped", shipped_md(prs))
    open("header.svg", "w", encoding="utf-8").write(header_svg(prs))
except Exception as e:   # keep the old banner and list if GitHub is having a bad day
    print(f"skipped prs: {e}")
try:
    body = writing_md()
    if body:
        readme = replace(readme, "writing", body)
except Exception as e:
    print(f"skipped writing: {e}")
open(README, "w", encoding="utf-8").write(readme)
