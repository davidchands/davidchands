# Draws the two contribution cards of the profile README from live GitHub data:
#   img/heatmap.svg  contributions per day for the last 26 weeks, with the count in each cell
#   img/months.svg   contributions per month for the last 12 months, best month highlighted
# Run: pip install fonttools brotli && GH_TOKEN=... python draw.py
# The workflow in .github/workflows/redraw.yml runs it every night.
import base64, datetime as dt, io, json, os, re, subprocess, urllib.request
from collections import defaultdict
from fontTools import subset
from fontTools.ttLib import TTFont

LOGIN = 'davidchands'
GREEN = '#39d353'
BG, FG, DIM, MUTED, LINE = '#0d1117', '#e6edf3', '#8b949e', '#6e7681', '#21262d'
# Empty day, then four levels by quartile. Each pair is the cell fill and the number color.
LEVELS = [('#161b22', '#3d444d'), ('#0e4429', '#9be9a8'), ('#006d32', '#e6edf3'), ('#26a641', '#0d1117'), (GREEN, '#0d1117')]

HEAD = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{a}">
<style>
/*FONTS*/
.s{{font-family:'SG',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif}}
.m{{font-family:'JB',ui-monospace,SFMono-Regular,Menlo,monospace}}
.up{{animation:up .7s cubic-bezier(.2,.8,.2,1) both}}
@keyframes up{{from{{opacity:0;transform:translateY(12px)}}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs><pattern id="g" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="#1c2128"/></pattern></defs>
<rect width="{w}" height="{h}" rx="22" fill="{bg}"/><rect width="{w}" height="{h}" rx="22" fill="url(#g)"/>
<rect x=".5" y=".5" width="{w1}" height="{h1}" rx="21.5" fill="none" stroke="{line}"/>
'''

def head(w, h, aria, css=''):
    return HEAD.format(w=w, h=h, w1=w - 1, h1=h - 1, a=aria, css=css, bg=BG, line=LINE)

# Fonts: Schibsted Grotesk and JetBrains Mono, both SIL Open Font License.
# Each SVG gets a subset holding only the glyphs it uses, so GitHub renders the real type.
FONTS = {'SG': 'fonts/SchibstedGrotesk.woff2', 'JB': 'fonts/JetBrainsMono.woff2'}

def face(name, text):
    f = TTFont(FONTS[name])
    s = subset.Subsetter(subset.Options(flavor='woff2', layout_features=['kern']))
    s.populate(text=text)
    s.subset(f)
    b = io.BytesIO()
    f.flavor = 'woff2'
    f.save(b)
    return "@font-face{font-family:'%s';src:url(data:font/woff2;base64,%s) format('woff2');font-weight:100 900}" % (name, base64.b64encode(b.getvalue()).decode())

def save(name, svg):
    text = ''.join(re.findall(r'>([^<>]+)<', re.sub(r'<style>.*?</style>', '', svg, flags=re.S))) + ' '
    svg = svg.replace('/*FONTS*/', ''.join(face(n, text) for n in FONTS if f"'{n}'" in svg))
    os.makedirs('img', exist_ok=True)
    open(f'img/{name}.svg', 'w').write(svg)
    print(f'img/{name}.svg', round(len(svg) / 1024), 'KB')

# ---- data ----
token = os.environ.get('GH_TOKEN') or subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
q = '{ user(login:"%s"){ contributionsCollection{ contributionCalendar{ weeks{ contributionDays{ date contributionCount } } } } } }' % LOGIN
req = urllib.request.Request('https://api.github.com/graphql', json.dumps({'query': q}).encode(),
                             {'Authorization': f'bearer {token}', 'User-Agent': 'profile-readme'})
cal = json.load(urllib.request.urlopen(req))['data']['user']['contributionsCollection']['contributionCalendar']
weeks = [[(dt.date.fromisoformat(d['date']), d['contributionCount']) for d in w['contributionDays']] for w in cal['weeks']]
days = [d for w in weeks for d in w]
today = days[-1][0]
fmt = lambda n: f'{n:,}'

# ---- heatmap: last 26 weeks ----
last = weeks[-26:]
vals = sorted(n for w in last for _, n in w if n)
cut = [vals[int(len(vals) * f)] for f in (.25, .5, .75)] if vals else [1, 2, 3]
level = lambda n: 0 if not n else 1 + sum(n > c for c in cut)
cells, labels, seen = [], [], set()
for ci, w in enumerate(last):
    x = 48 + ci * 42.4
    for d, n in w:
        if d.month not in seen and (d.day <= 7 or ci == 0):
            seen.add(d.month)
            labels.append(f'<text x="{x:.1f}" y="112" class="m" font-size="14" fill="{DIM}">{d.strftime("%b")}</text>')
        y = 128 + ((d.weekday() + 1) % 7) * 42.4
        bg, fg = LEVELS[level(n)]
        num = f'<text x="{x+19:.1f}" y="{y+24:.1f}" class="m" font-size="{12 if n < 100 else 11}" font-weight="600" fill="{fg}" text-anchor="middle">{n}</text>' if n else ''
        cells.append(f'<g class="pop" style="animation-delay:{ci*.025:.3f}s"><rect x="{x:.1f}" y="{y:.1f}" width="38" height="38" rx="7" fill="{bg}"/>{num}</g>')
six = sum(n for w in last for _, n in w)
legend = ''.join(f'<rect x="{1000 + k*22}" y="453" width="16" height="16" rx="4" fill="{c}"/>' for k, (c, _) in enumerate(LEVELS))
save('heatmap', head(1200, 490, f'{fmt(six)} contributions in the last 6 months, shown per day.',
  '.pop{transform-box:fill-box;transform-origin:center;animation:pop .45s cubic-bezier(.34,1.56,.64,1) both}@keyframes pop{from{opacity:0;transform:scale(.4)}}') + f'''
<text x="48" y="72" class="s up" font-size="34" font-weight="800" letter-spacing="-1" fill="{GREEN}">{fmt(six)}<tspan fill="{FG}" font-size="22" font-weight="600" letter-spacing="0" dx="10">contributions in the last 6 months</tspan></text>
{''.join(labels)}{''.join(cells)}
<text x="48" y="466" class="m" font-size="14" fill="{MUTED}">contributions per day</text>
<text x="990" y="466" class="m" font-size="14" fill="{MUTED}" text-anchor="end">less</text>{legend}<text x="1112" y="466" class="m" font-size="14" fill="{MUTED}">more</text>
</svg>''')

# ---- months: last 12 months as bars, the current month marked "so far" ----
months = defaultdict(int)
for d, n in days:
    months[(d.year, d.month)] += n
keys = sorted(months)[-12:]
full = {k: months[k] for k in keys if k != (today.year, today.month)}
best = max(full, key=full.get)
top = max(months[k] for k in keys) or 1
bars = []
for i, k in enumerate(keys):
    n = months[k]
    h = max(3, 190 * n / top)
    x = 48 + i * 92.5
    y = 300 - h
    hot = k == best
    bars.append(f'''<rect x="{x+12:.1f}" y="{y:.1f}" width="66" height="{h:.1f}" rx="6" fill="{GREEN if hot else '#2d333b'}" class="bar" style="animation-delay:{.1 + i*.06:.2f}s"/>
<text x="{x+45:.1f}" y="{y-10:.1f}" class="m up" font-size="14" font-weight="600" fill="{GREEN if hot else FG}" text-anchor="middle" style="animation-delay:{.5 + i*.06:.2f}s">{fmt(n)}</text>
<text x="{x+45:.1f}" y="326" class="m" font-size="14" fill="{DIM}" text-anchor="middle">{dt.date(k[0], k[1], 1).strftime("%b")}</text>'''
                + (f'<text x="{x+45:.1f}" y="346" class="m" font-size="12" fill="{MUTED}" text-anchor="middle">so far</text>' if k == (today.year, today.month) else ''))
first = next((months[k] for k in keys if months[k]), 0)
save('months', head(1200, 370, f'Contributions per month over the last 12 months, from {fmt(first)} to {fmt(full[best])}.',
  '.bar{transform-box:fill-box;transform-origin:bottom;animation:gr .9s cubic-bezier(.2,.8,.2,1) both}@keyframes gr{from{transform:scaleY(0)}}') + f'''
<text x="48" y="72" class="s up" font-size="34" font-weight="800" letter-spacing="-1" fill="{FG}">From {fmt(first)} to <tspan fill="{GREEN}">{fmt(full[best])}</tspan> a month</text>
<line x1="48" y1="300.5" x2="1152" y2="300.5" stroke="{LINE}"/>
{''.join(bars)}
</svg>''')
print('drawn', today, '| 6 months:', six, '| best month:', best, full[best])
