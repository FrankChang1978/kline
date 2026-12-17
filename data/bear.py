# 熊底狀態燈 v1.4（2026-12-17：加牛市回調區＝收盤在實現價上方且比 STH 低 15% 以上；v1.3 熊市結束新四條；燈 0～4 門檻與權重不變，全部暫定）。輸出 bear.json：{rows:[成分明細], meta:[程式碼、來源]}
import json, math, sys, urllib.request, datetime as dt
UA = {'User-Agent': 'Mozilla/5.0'}
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read())
now = dt.datetime.now(dt.timezone.utc); today = now.date()
start = '2023-10-01'  # v1.2：抓 2023/10 起的歷史，順便回推每天的燈號（同樣 3 次請求）
# 1. 鏈上成本：bitcoin-data.com 免費版（不用金鑰，最近 7 天要付費 → 最新一筆約晚 7 天）
def bd(ep, key):
    a = get(f'https://bitcoin-data.com/v1/{ep}?startday={start}')
    return {x['d']: float(x[key]) for x in a if x.get(key) not in (None, '')}
LTH = bd('lth-realized-price', 'lthRealizedPrice'); STH = bd('sth-realized-price', 'sthRealizedPrice'); RP = bd('realized-price', 'realizedPrice')
ld = max(LTH); sd = max(STH); rd = max(RP)
def asof(m, d):  # 那天或之前最近一筆
    ks = [k for k in m if k <= d]; return m[max(ks)] if ks else None
# 2. ETF：Farside → kline 倉庫 data/etf.json（GitHub 小程式每天抓 4 次）
E = get('https://raw.githubusercontent.com/FrankChang1978/kline/main/data/etf.json'); R = E['rows']
# 3. 幣安現貨 BTCUSDT 日K、1小時K（公開 API）
B = 'https://www.binance.com'
K = get(f'{B}/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=420')  # v1.3：420 天，供 14 日淨買比的 180 天中位數與「一年內亮過燈」
days = [dict(d=dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date().isoformat(), lo=float(k[3]), c=float(k[4]), v=float(k[5]), tb=float(k[9]), closed=k[6] < now.timestamp() * 1000) for k in K]
H = get(f'{B}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=72')
V = sum(float(x[5]) for x in H); TB = sum(float(x[9]) for x in H); r72 = (2 * TB - V) / V
FR = get(f'{B}/fapi/v1/fundingRate?symbol=BTCUSDT&limit=3')
price = days[-1]['c']; pd = days[-1]['d']
L = asof(LTH, pd); S = asof(STH, pd); RPv = asof(RP, pd)
# A 價格 vs LTH（插針＝日K最低價 < 當天 LTH；附近＝收盤在 LTH ±10%）
w30 = [x for x in days if x['d'] > (today - dt.timedelta(days=30)).isoformat()]
wick = [x for x in w30 if x['lo'] < asof(LTH, x['d'])]
near = abs(price / L - 1) <= 0.10
A = 25 if wick else 15 if near else 0
# B STH 下移（最新一筆比 7 天前低）
s7 = asof(STH, (dt.date.fromisoformat(sd) - dt.timedelta(days=7)).isoformat())
Bdown = STH[sd] < s7; Bs = 15 if Bdown else 0
# C ETF 投降旗標
fl = sorted(x[1] for x in R); P2 = fl[int(0.02 * (len(fl) - 1))]
S5 = [(R[i][0], sum(x[1] for x in R[i - 4:i + 1])) for i in range(4, len(R))]; s5s = sorted(v for _, v in S5); P5 = s5s[int(0.05 * (len(s5s) - 1))]
cut = (today - dt.timedelta(days=30)).isoformat()
ext = [i for i, (d, f) in enumerate(R) if d > cut and (f <= P2 or dict(S5).get(d, 0) <= P5)]
C1 = bool(ext)
def wick_near(i):
    a, b = R[max(0, i - 10)][0], R[min(len(R) - 1, i + 10)][0]
    b = (dt.date.fromisoformat(b) + dt.timedelta(days=3)).isoformat() if i + 10 >= len(R) else b
    return any(a <= x['d'] <= b and x['lo'] <= asof(LTH, x['d']) * 1.03 for x in days)
C2 = any(wick_near(i) for i in ext)
s5w = [v for d, v in S5 if d > cut]; peak = min(s5w); s5now = S5[-1][1]
shrink = max(0.0, -s5now) / -peak if peak < 0 else 1.0
C3 = peak < 0 and shrink <= 0.5 and price <= L * 1.10
Cs = 10 * (C1 + C2 + C3)
# D 現貨真買盤（連續計分）：72 小時淨買比 −2% 以下 0 分、+2% 以上 30 分，中間線性
Ds = 30 * min(1, max(0, (r72 + 0.02) / 0.04))
score = A + Bs + Cs + Ds
lamp = 0
if wick or near: lamp = 1
if wick and C1 and C2: lamp = 2
if C1 and C2 and C3 and Bdown: lamp = 3
if lamp == 3 and Ds >= 15: lamp = 4
conf1 = price > RPv; conf2 = price > S and price > L
rec1 = min(x[1] for x in R[:-1]); rec5 = min(v for _, v in S5[:-1])
invalid = price < 40833 and (R[-1][1] < rec1 or s5now < rec5)
# ===== v1.3 熊市結束（新定義，四條同時成立；要一年內亮過燈 1 以上才啟動）=====
cd_ = [x for x in days if x['closed']]
E1n = 0
for x in reversed(cd_):
    if x['c'] > asof(RP, x['d']): E1n += 1
    else: break
E2n = 0
for x in reversed(cd_):
    if x['c'] > asof(LTH, x['d']): E2n += 1
    else: break
E1 = E1n >= 3; E2 = E2n >= 14
nb = lambda w: sum(2 * y['tb'] - y['v'] for y in w) / sum(y['v'] for y in w)
NB = [nb(cd_[i - 13:i + 1]) for i in range(13, len(cd_))]
nb14 = NB[-1]; nbmed = sorted(NB[-181:-1])[len(NB[-181:-1]) // 2]
E3 = nb14 > nbmed
lastext = max([i for i, (d, f) in enumerate(R) if f <= P2 or dict(S5).get(d, 0) <= P5], default=-999)
etfquiet = len(R) - 1 - lastext
E4 = etfquiet >= 20
yago = (today - dt.timedelta(days=365)).isoformat()
armed = any(x['d'] > yago and (x['lo'] < asof(LTH, x['d']) or abs(x['c'] / asof(LTH, x['d']) - 1) <= 0.10) for x in cd_ if asof(LTH, x['d']))
bearEnd = armed and E1 and E2 and E3 and E4
nE = E1 + E2 + E3 + E4
stage = 6 if bearEnd else 5 if conf1 else lamp
PB = 0.85  # v1.4 牛市回調區門檻（暫定）
pull = price > RPv and price < S * PB
NAMES = {0: '不在熊底區', 1: '熊底區觀察', 2: '投降發生', 3: '賣家枯竭', 4: '熊底成立'}
status = '作廢（插針判斷作廢）' if invalid else ('熊市結束（新定義 v1.3）' if bearEnd else ('確認 1：站回實現價' if conf1 else f'燈 {lamp}：{NAMES[lamp]}'))
f0 = lambda v: f'{v:,.0f}'
rows = [
 dict(項目='狀態', 數值=status, 分數=round(score), 滿分=100, 資料日=pd, 說明='熊底分數＝A＋B＋C＋D', 燈=lamp, 階段=stage, 新條件數=int(nE), 現值=round(price), 參考=round(L), 實現價=round(RPv), STH=round(S), 作廢線=40833),
 dict(項目='A 價格 vs LTH', 數值=f'收 {f0(price)}／LTH {f0(L)}（{(price / L - 1) * 100:+.1f}%）；近30天插針 {len(wick)} 天' + (f'，最低 {f0(min(x["lo"] for x in wick))}（{min(wick, key=lambda x: x["lo"])["d"]}）' if wick else ''), 分數=A, 滿分=25, 資料日=f'價 {pd}／LTH {ld}', 說明='插針 25、收盤在 LTH ±10% 為 15', 現值=round(price), 參考=round(L)),
 dict(項目='B STH 下移', 數值=f'STH {f0(STH[sd])} vs 7 天前 {f0(s7)}（{(STH[sd] / s7 - 1) * 100:+.1f}%）', 分數=Bs, 滿分=15, 資料日=sd, 說明='比 7 天前低＝下移。⚠ STH 延遲 7 天，實際值較低', 現值=round(STH[sd]), 參考=round(s7)),
 dict(項目='C ETF 投降旗標', 數值=f'①極端流出 {"成立" if C1 else "未成立"}（單日≤{f0(P2)}M 或5日≤{f0(P5)}M）；②LTH附近插針 {"成立" if C2 else "未成立"}；③衰竭 {"成立" if C3 else "未成立"}（5日累計 {f0(s5now)}M，高峰 {f0(peak)}M，流出剩 {shrink * 100:.0f}%）', 分數=Cs, 滿分=30, 資料日=R[-1][0], 說明='三條同時成立才亮旗；轉流入只算衰竭的極端，不另加分', 現值=round(s5now), 參考=round(peak), C1=int(C1), C2=int(C2), C3=int(C3), P2=round(P2), P5=round(P5)),
 dict(項目='D 現貨真買盤', 數值=f'幣安現貨 72 小時淨買比 {r72 * 100:+.2f}%', 分數=round(Ds, 1), 滿分=30, 資料日=now.strftime('%Y-%m-%d %H:%M UTC'), 說明='30×(淨買比+2%)÷4%，上下限 0～30', 現值=round(r72 * 100, 2)),
 dict(項目='確認 1 實現價', 數值=f'實現價 {f0(RPv)}，收盤 {(price / RPv - 1) * 100:+.1f}%', 分數=None, 滿分=None, 資料日=rd, 說明='收盤站上＝第一道確認。⚠ 延遲 7 天，實際值較低（熊市中實現價逐日下移），當天值請對照 bitbo', 現值=round(price), 參考=round(RPv)),
 dict(項目='熊市結束（新）', 數值=f'{nE}/4 條成立' + ('' if armed else '（一年內未亮過燈，未啟動）') + f'：①站上實現價連續 {E1n} 天（需 3）；②在 LTH 上方連續 {E2n} 天（需 14）；③14 日淨買比 {nb14 * 100:+.2f}% vs 180 天中位數 {nbmed * 100:+.2f}%；④ETF 已 {etfquiet} 個交易日無極端流出（需 20）', 分數=int(nE), 滿分=4, 資料日=pd, 說明='v1.3 新定義：四條同時成立＝熊市結束；要一年內亮過燈 1 以上才啟動', E1=int(E1), E2=int(E2), E3=int(E3), E4=int(E4), E1天=E1n, E2天=E2n, 淨買14=round(nb14 * 100, 2), 淨買中位=round(nbmed * 100, 2), ETF靜默=etfquiet, 啟動=int(armed), 現值=round(price), 參考=round(RPv)),
 dict(項目='牛市回調區', 數值=('成立' if pull else '未成立') + f'：收 {f0(price)}，實現價 {f0(RPv)}（{(price / RPv - 1) * 100:+.1f}%），STH {f0(S)}（{(price / S - 1) * 100:+.1f}%，門檻 −15%）', 分數=int(pull), 滿分=1, 資料日=sd, 說明='v1.4：收盤在實現價上方、且比 STH 新手成本低 15% 以上＝牛市大回調區（新手虧 15%＋、整體結構還在）。跌破實現價就交給熊底燈。門檻暫定', 現值=round(price), 參考=round(S * PB), 實現價=round(RPv)),
 dict(項目='STH 參考（舊確認二）', 數值=f'STH {f0(S)}，收盤 {(price / S - 1) * 100:+.1f}%；站上 STH {"成立" if conf2 else "未成立"}', 分數=None, 滿分=None, 資料日=sd, 說明='v1.3 起只當成本結構參考，不再代表熊市結束（ETF 後站回 STH 7 次有 3 次是假訊號，且偏晚）。⚠ 延遲 7 天', 現值=round(price), 參考=round(S)),
 dict(項目='作廢條件', 數值='觸發' if invalid else '未觸發', 分數=None, 滿分=None, 資料日=pd, 說明='收盤 < 40,833 且 ETF 流出創新高'),
 dict(項目='資金費率（參考）', 數值=' / '.join(f"{float(x['fundingRate']) * 100:+.4f}%" for x in FR), 分數=None, 滿分=None, 資料日=dt.datetime.fromtimestamp(FR[-1]['fundingTime'] / 1000, dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 說明='只參考，不計分'),
]
meta = [dict(label='bear.py', value=open(__file__, encoding='utf-8').read(), type='code', lang='python'),
        dict(label='來源', value='LTH／STH／實現價：bitcoin-data.com 免費版（晚約 7 天）；ETF：Farside（kline 倉庫 data/etf.json）；價格、現貨淨買、資費：幣安公開 API'),
        dict(label='算出時間', value=now.strftime('%Y-%m-%d %H:%M UTC'))]
# 變化紀錄（v1.1）：跟上次（prev.json）比，燈號、狀態、各條件或分數 ±5 以上有變就記下日期與原因；保留最近 20 筆
import os
st = dict(status=status, lamp=lamp, score=round(score), A=A, B=Bs, C1=C1, C2=C2, C3=C3, Dpos=Ds > 0, D15=Ds >= 15, invalid=invalid, conf1=conf1, conf2=conf2, bearEnd=bearEnd, E1=E1, E2=E2, E3=E3, E4=E4, pull=pull, ver='1.3')
prev = json.load(open('prev.json', encoding='utf-8')) if os.path.exists('prev.json') else None
ch = list(prev.get('changes', [])) if prev else []
if prev:
    LAB = dict(status='狀態', A='A 價格分', B='B STH 下移分', C1='C① 極端流出', C2='C② LTH 附近插針', C3='C③ 流出衰竭', Dpos='D 現貨真買盤轉正（>0 分）', D15='D 現貨真買盤 ≥15 分', invalid='作廢條件', conf1='確認 1 站回實現價', conf2='STH 參考：站上 STH', bearEnd='熊市結束（新定義）', E1='新①站穩實現價', E2='新②站穩 LTH', E3='新③真買盤高於中位數', E4='新④ETF 無極端流出 20 日', pull='牛市回調區')
    why = []
    for k, lab in LAB.items():
        a, b = prev.get(k), st[k]
        if a is None or a == b: continue
        if isinstance(b, bool): why.append(f'{lab}：{"成立" if b else "取消"}')
        else: why.append(f'{lab}：{a} → {b}')
    if prev.get('score') is not None and abs(st['score'] - prev['score']) >= 5: why.append(f'熊底分數 {prev["score"]} → {st["score"]}')
    if why: ch.insert(0, dict(date=pd, text='；'.join(why)))
    if prev.get('ver') != '1.3': ch.insert(0, dict(date=pd, text='定義變更 v1.3：熊市結束改用四條（站穩實現價 3 天、站穩 LTH 14 天、14 日真買盤高於 180 天中位數、ETF 20 個交易日無極端流出），STH 降為參考'))
ch = ch[:20]; st['changes'] = ch; st['at'] = now.strftime('%Y-%m-%d %H:%M UTC')
json.dump(st, open('state.json', 'w', encoding='utf-8'), ensure_ascii=False)
for c in ch: rows.append(dict(項目='變化紀錄', 數值=c['text'], 分數=None, 滿分=None, 資料日=c['date'], 說明=''))
json.dump(dict(rows=rows, meta=meta), open('bear.json', 'w', encoding='utf-8'), ensure_ascii=False)
for r in rows: print(r['項目'], '｜', r['數值'], '｜', r['分數'], '｜', r['資料日'])

# ===== 歷史回推（v1.2）：每天只用當天以前的資料；LTH/STH/實現價用當天值（即時版有 7 天延遲）→ bear_hist.json =====
import bisect
L, S, P = LTH, STH, RP
K = []; s = int(dt.datetime(2023, 9, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
while True:
    a = json.loads(urllib.request.urlopen(f'https://www.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d&startTime={s}&limit=1000', timeout=30).read())
    K += a; s = a[-1][0] + 1
    if len(a) < 1000: break
now = dt.datetime.now(dt.timezone.utc).timestamp() * 1000
day = [dict(d=dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date().isoformat(), lo=float(k[3]), c=float(k[4]), v=float(k[5]), tb=float(k[9])) for k in K if k[6] < now]
idx = {x['d']: i for i, x in enumerate(day)}
def asof(m, d):
    ks = sorted(k for k in m if k <= d); return m[ks[-1]] if ks else None
LK = sorted(L);
def asofL(m, d, keys):
    i = bisect.bisect_right(keys, d); return m[keys[i - 1]] if i else None
SK = sorted(S); PK = sorted(P)
D5 = [(R[i][0], sum(x[1] for x in R[i - 4:i + 1])) for i in range(4, len(R))]
out = []; lampdays = []
for i, x in enumerate(day):
    d = x['d']
    if d < '2024-02-15': continue
    Lv = asofL(L, d, LK); Sv = asofL(S, d, SK); Pv = asofL(P, d, PK)
    cut = (dt.date.fromisoformat(d) - dt.timedelta(days=30)).isoformat()
    w30 = [y for y in day[max(0, i - 29):i + 1]]
    wick = [y for y in w30 if y['lo'] < asofL(L, y['d'], LK)]
    near = abs(x['c'] / Lv - 1) <= 0.10
    A = 25 if wick else 15 if near else 0
    s7 = asofL(S, (dt.date.fromisoformat(d) - dt.timedelta(days=7)).isoformat(), SK); Bd = Sv < s7; B = 15 if Bd else 0
    Rt = [r for r in R if r[0] < d]  # ETF 當天 UTC 收盤時還沒公布 → 只用前一天以前
    if len(Rt) < 30: continue
    fl = sorted(r[1] for r in Rt); P2 = fl[int(0.02 * (len(fl) - 1))]
    S5t = [v for v in D5 if v[0] < d]; s5s = sorted(v for _, v in S5t); P5 = s5s[int(0.05 * (len(s5s) - 1))]; s5d = dict(S5t)
    ext = [j for j, r in enumerate(Rt) if r[0] > cut and (r[1] <= P2 or s5d.get(r[0], 0) <= P5)]
    C1 = bool(ext)
    def wn(j):
        a = Rt[max(0, j - 10)][0]; b = Rt[j + 10][0] if j + 10 < len(Rt) else d
        return any(a <= y['d'] <= b and y['d'] <= d and y['lo'] <= asofL(L, y['d'], LK) * 1.03 for y in day)
    C2 = any(wn(j) for j in ext)
    s5w = [v for dd, v in S5t if dd > cut]; peak = min(s5w) if s5w else 0; s5n = S5t[-1][1]
    C3 = peak < 0 and max(0, -s5n) / -peak <= 0.5 and x['c'] <= Lv * 1.10
    a3 = day[max(0, i - 2):i + 1]; r72 = sum(2 * y['tb'] - y['v'] for y in a3) / sum(y['v'] for y in a3)
    Dv = 30 * min(1, max(0, (r72 + 0.02) / 0.04))
    lamp = 0
    if wick or near: lamp = 1
    if wick and C1 and C2: lamp = 2
    if C1 and C2 and C3 and Bd: lamp = 3
    if lamp == 3 and Dv >= 15: lamp = 4
    k1 = 0
    for y in reversed(day[:i + 1]):
        v_ = asofL(P, y['d'], PK)
        if v_ is not None and y['c'] > v_: k1 += 1
        else: break
    k2 = 0
    for y in reversed(day[:i + 1]):
        v_ = asofL(L, y['d'], LK)
        if v_ is not None and y['c'] > v_: k2 += 1
        else: break
    nbs = [sum(2 * y['tb'] - y['v'] for y in day[j - 13:j + 1]) / sum(y['v'] for y in day[j - 13:j + 1]) for j in range(max(13, i - 180), i + 1)]
    e3 = len(nbs) > 60 and nbs[-1] > sorted(nbs[:-1])[len(nbs[:-1]) // 2]
    le = max([j for j, r in enumerate(Rt) if r[1] <= P2 or s5d.get(r[0], 0) <= P5], default=-999)
    e4 = len(Rt) - 1 - le >= 20
    yg = (dt.date.fromisoformat(d) - dt.timedelta(days=365)).isoformat()
    lampdays.append((d, lamp))
    arm = any(dd > yg and lv >= 1 for dd, lv in lampdays)
    be = arm and k1 >= 3 and k2 >= 14 and e3 and e4
    out.append(dict(pb=int(x['c'] > Pv and x['c'] < Sv * PB), be=int(be), ne=int((k1 >= 3) + (k2 >= 14) + e3 + e4), d=d, c=round(x['c']), lamp=lamp, score=round(A + B + 10 * (C1 + C2 + C3) + Dv), A=A, B=B, C=10 * (C1 + C2 + C3), D=round(Dv, 1), c1=x['c'] > Pv, c2=x['c'] > Sv and x['c'] > Lv, L=round(Lv), S=round(Sv), RP=round(Pv)))
EF = dict((r[0], r[1]) for r in R); E5 = dict(D5)
json.dump(dict(cols=['d','lamp','score','A','B','C','D','c1','c2','c','L','S','RP','etf','etf5','be','ne','pb'], rows=[[o['d'],o['lamp'],o['score'],o['A'],o['B'],o['C'],o['D'],int(o['c1']),int(o['c2']),o['c'],o['L'],o['S'],o['RP'],EF.get(o['d']),E5.get(o['d']),o['be'],o['ne'],o['pb']] for o in out]), open('bear_hist.json','w'), separators=(',',':'))
print('歷史', len(out), '天')
