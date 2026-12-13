# ETF 過冷計／過熱計（v1）：每天重算，寫 data/heat.json
# 過冷計：ETF 30 日累計淨流，跟「當天以前」所有 30 日累計比分位；≤10% 為過冷（暫定）
# 過熱計：三條件計數 ①收盤在一年最高價 5% 內 ②近 10 個交易日 ETF 單日流入 ≥ 歷史第 98 百分位，或 5 日累計 ≥ 第 95 百分位 ③現貨 72 小時主動淨賣（Binance 現貨 taker）；3 條全中＝過熱（暫定）
import json, urllib.request, datetime as dt, bisect
UA = {'User-Agent': 'Mozilla/5.0'}
get = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read())
R = json.load(open('etf.json'))['rows']
K = []; s = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
while True:
    a = get(f'https://www.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d&startTime={s}&limit=1000'); K += a; s = a[-1][0] + 1
    if len(a) < 1000: break
day = [dict(d=dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date().isoformat(), h=float(k[2]), c=float(k[4]), v=float(k[5]), tb=float(k[9])) for k in K]
f = [r[1] for r in R]; fd = [r[0] for r in R]
s5 = [sum(f[i - 4:i + 1]) if i >= 4 else None for i in range(len(f))]
s30 = [sum(f[i - 29:i + 1]) if i >= 29 else None for i in range(len(f))]
rows = []
for i, x in enumerate(day):
    d = x['d']; k = bisect.bisect_right(fd, d) - 1          # 那天（含）以前最近一個 ETF 交易日
    if k < 40: continue
    past30 = sorted(v for v in s30[:k] if v is not None)
    cold = round(100 * bisect.bisect_left(past30, s30[k]) / len(past30)) if len(past30) >= 30 else None
    p10 = round(past30[int(.10 * (len(past30) - 1))]) if len(past30) >= 30 else None
    P98 = sorted(f[:k])[int(.98 * (k - 1))]; p5 = sorted(v for v in s5[:k] if v is not None); P95 = p5[int(.95 * (len(p5) - 1))]
    hi = max(y['h'] for y in day[max(0, i - 364):i + 1])
    c1 = x['c'] >= hi * 0.95
    c2 = any(f[j] >= P98 or (s5[j] is not None and s5[j] >= P95) for j in range(max(0, k - 9), k + 1))
    a3 = day[max(0, i - 2):i + 1]; r72 = sum(2 * y['tb'] - y['v'] for y in a3) / sum(y['v'] for y in a3)
    c3 = r72 < 0
    rows.append([d, cold, round(s30[k]), int(c1) + int(c2) + int(c3), int(c1), int(c2), int(c3), round(r72 * 100, 1), round(s5[k]), fd[k], p10])
json.dump({'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
           'cols': ['d', 'cold', 's30', 'hot', 'nearHi', 'climax', 'spotSell', 'r72', 's5', 'etfDate', 'p10'] ,
           'note': '門檻暫定：過冷＝30日累計分位≤10；過熱＝三條件全中。ETF 時代只有這一輪，全部是假設。', 'rows': rows}, open('heat.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(rows), rows[-1])
