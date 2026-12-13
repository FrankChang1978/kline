# 抓 Farside 美國現貨比特幣 ETF 每日淨流（百萬美元），存 data/etf.json：{updated, src, rows:[[YYYY-MM-DD, total], ...]}
import json, re, sys, time, urllib.request, html.parser, datetime as dt
URL = 'https://farside.co.uk/bitcoin-etf-flow-all-data/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
def get(u):
    for k in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'text/html'}), timeout=60)
            return r.status, r.read().decode('utf-8', 'replace')
        except Exception as e:
            print('第', k + 1, '次失敗', e); time.sleep(5)
    sys.exit('抓不到 ' + u)
class P(html.parser.HTMLParser):
    def __init__(s): super().__init__(); s.rows = []; s.row = None; s.cell = None
    def handle_starttag(s, t, a):
        if t == 'tr': s.row = []
        elif t in ('td', 'th') and s.row is not None: s.cell = ''
    def handle_endtag(s, t):
        if t in ('td', 'th') and s.row is not None and s.cell is not None: s.row.append(s.cell.strip()); s.cell = None
        elif t == 'tr' and s.row is not None: s.rows.append(s.row); s.row = None
    def handle_data(s, d):
        if s.cell is not None: s.cell += d
def num(x):
    x = x.replace(',', '').strip()
    if x in ('', '-', '–'): return 0.0
    neg = x.startswith('(') and x.endswith(')')
    x = x.strip('()')
    try: v = float(x)
    except ValueError: return None
    return -v if neg else v
st, h = get(URL)
print('HTTP', st, '長度', len(h))
p = P(); p.feed(h)
out = {}
for r in p.rows:
    if len(r) < 3: continue
    try: d = dt.datetime.strptime(r[0].strip(), '%d %b %Y').date()
    except ValueError: continue
    v = num(r[-1])
    if v is None: continue
    out[d.isoformat()] = v
rows = sorted(out.items())
if len(rows) < 100: sys.exit('解析到的天數太少（%d），可能被擋或版面改了；前 300 字：%s' % (len(rows), h[:300]))
print('共', len(rows), '天；最近 5 天', rows[-5:])
json.dump({'updated': dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), 'src': 'Farside Investors（' + URL + '）', 'unit': '百萬美元', 'rows': rows},
          open('data/etf.json', 'w'), ensure_ascii=False, separators=(',', ':'))
