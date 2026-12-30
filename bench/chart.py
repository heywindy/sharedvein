"""Draws docs/memory-light.svg and docs/memory-dark.svg from a result of bench.py: python3 bench/chart.py bench/results/m2pro.json"""
import json, statistics as st, sys

rows = json.load(open(sys.argv[1]))
SERVER, COUNTS = "everything", [1, 4, 8, 16]
mb = {(n, a): st.median(r["mb"] for r in rows if (r["server"], r["n"], r["arm"]) == (SERVER, n, a)) for n in COUNTS for a in ("native", "sharedvein")}
LEFT, WIDTH, TOP, ROW, BAR = 92, 520, 78, 52, 16
scale = WIDTH / max(mb.values())


def bar(y, value, color):
    w = max(value * scale, 5)
    return f'<path d="M{LEFT} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v{BAR - 8}a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{color}"/>'


for mode, ink, soft, rest, accent in (("light", "#191919", "#666666", "#b4b4b4", "#ec4647"), ("dark", "#efefef", "#9c9c9c", "#6a6a6a", "#eb6263")):
    out = [f'<text x="0" y="18" font-size="16" font-weight="600" fill="{ink}">Memory of one MCP server, by number of sessions</text>',
           f'<rect x="0" y="36" width="12" height="12" rx="3" fill="{rest}"/><text x="18" y="46" font-size="13" fill="{soft}">one copy each</text>',
           f'<rect x="120" y="36" width="12" height="12" rx="3" fill="{accent}"/><text x="138" y="46" font-size="13" fill="{soft}">shared, sharedvein included</text>']
    for i, n in enumerate(COUNTS):
        y = TOP + i * ROW
        out.append(f'<text x="{LEFT - 12}" y="{y + BAR + 6}" text-anchor="end" font-size="13" fill="{soft}">{n} session{"s" if n > 1 else ""}</text>')
        for k, (arm, color) in enumerate((("native", rest), ("sharedvein", accent))):
            v, by = mb[n, arm], y + k * (BAR + 2)
            out += [bar(by, v, color), f'<text x="{LEFT + max(v * scale, 5) + 8:.1f}" y="{by + 12.5}" font-size="13" fill="{ink}">{v:.0f} MB</text>']
    h = TOP + len(COUNTS) * ROW
    alt = "; ".join(f"{n} sessions: {mb[n, 'native']:.0f} MB, shared {mb[n, 'sharedvein']:.0f} MB" for n in COUNTS)
    open(f"docs/memory-{mode}.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 {h}" width="700" height="{h}" role="img" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"><title>{alt}</title>{"".join(out)}</svg>\n')
