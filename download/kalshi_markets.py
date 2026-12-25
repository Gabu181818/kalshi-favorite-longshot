"""Settled markets across every Kalshi category since Nov 3 2026, plus the quote
1, 3, 6, 12 and 24 hours before each one closed.

    python download/kalshi_markets.py

Writes data/markets.csv and data/snap.csv. Safe to stop and rerun.
"""
import csv
import os
import random
from concurrent.futures import ThreadPoolExecutor

from kalshi_api import get, px, to_ts, utc

T0, T1 = utc(2026, 11, 3), utc(2026, 12, 22)   # the live API only goes back to the historical cutoff
MIN_VOL = 200
MAX_PAGES = 4
PER_CATEGORY = 8000
HORIZONS = [1, 3, 6, 12, 24]
STALE_H = 6
SKIP = ('Sports', 'Crypto')    # thousands of series each, and the first ~900 already give more than enough markets
random.seed(7)


def settled_markets(args):
    series, info = args
    rows, cursor = [], None
    for _ in range(MAX_PAGES):
        j = get('/markets', {'series_ticker': series, 'status': 'settled', 'min_settled_ts': T0,
                             'max_settled_ts': T1, 'limit': 1000, 'cursor': cursor})
        if not j or not j.get('markets'):
            break
        for m in j['markets']:
            rows.append([m['ticker'], m['event_ticker'], series, info['category'], info['fee_type'],
                         to_ts(m.get('open_time')), to_ts(m.get('close_time')), m.get('result'), m.get('volume_fp')])
        cursor = j.get('cursor')
        if not cursor:
            break
    return series, rows


def snapshots(group):
    # group = markets closing in the same hour, so one candle request covers all of them
    end = (max(c for _, _, c in group) // 3600 + 1) * 3600
    start = end - (max(HORIZONS) + STALE_H + 1) * 3600
    j = get('/markets/candlesticks', {'market_tickers': ','.join(t for t, _, _ in group),
                                     'start_ts': start, 'end_ts': end, 'period_interval': 60})
    by_ticker = {m['market_ticker']: m.get('candlesticks') or [] for m in (j or {}).get('markets') or []}
    rows = []
    for ticker, opened, closed in group:
        cs = sorted(by_ticker.get(ticker, []), key=lambda c: c['end_period_ts'])
        for h in HORIZONS:
            target = closed - h * 3600
            if target < opened:
                continue
            ok = [c for c in cs if target - STALE_H * 3600 <= c['end_period_ts'] <= target]
            if ok:
                c = ok[-1]
                rows.append([ticker, h, px(c.get('yes_bid')), px(c.get('yes_ask')), px(c.get('price')),
                             (target - c['end_period_ts']) // 60])
    return [t for t, _, _ in group], rows


def done_set(path):
    return set(open(path).read().split()) if os.path.exists(path) else set()


def append_csv(path, header):
    new = not os.path.exists(path)
    f = open(path, 'a', newline='')
    w = csv.writer(f)
    if new:
        w.writerow(header)
    return f, w


os.makedirs('data', exist_ok=True)
series = {s['ticker']: s for s in get('/series')['series']}
print(len(series), 'series')

done = done_set('data/series_done.txt')
todo = [(k, v) for k, v in series.items() if k not in done and v['category'] not in SKIP]
f, w = append_csv('data/markets.csv', ['ticker', 'event_ticker', 'series', 'category', 'fee_type',
                                      'open_ts', 'close_ts', 'result', 'volume'])
with open('data/series_done.txt', 'a') as fd, ThreadPoolExecutor(4) as ex:
    for i, (s, rows) in enumerate(ex.map(settled_markets, todo)):
        w.writerows(rows)
        fd.write(s + '\n')
        if i % 500 == 0:
            print('series', i, '/', len(todo), flush=True)
f.close()

# sample markets per category and fetch their quotes
by_cat = {}
for r in csv.DictReader(open('data/markets.csv')):
    try:
        ok = r['result'] in ('yes', 'no') and float(r['volume'] or 0) >= MIN_VOL and int(r['close_ts']) - int(r['open_ts']) >= 7200
    except ValueError:
        continue
    if ok:
        by_cat.setdefault(r['category'], {})[r['ticker']] = (int(r['open_ts']), int(r['close_ts']))
picked = []
for cat, d in sorted(by_cat.items()):
    items = sorted(d.items())
    if len(items) > PER_CATEGORY:
        items = random.sample(items, PER_CATEGORY)
    picked += [(t, o, c) for t, (o, c) in items]
    print(cat, len(items))

done = done_set('data/snap_done.txt')
picked = sorted([x for x in picked if x[0] not in done], key=lambda x: x[2])
groups, cur = [], []
for x in picked:
    if cur and (len(cur) == 100 or x[2] // 3600 != cur[0][2] // 3600):
        groups.append(cur)
        cur = []
    cur.append(x)
if cur:
    groups.append(cur)

f, w = append_csv('data/snap.csv', ['ticker', 'horizon_h', 'yes_bid', 'yes_ask', 'last_price', 'age_min'])
with open('data/snap_done.txt', 'a') as fd, ThreadPoolExecutor(4) as ex:
    for i, (tickers, rows) in enumerate(ex.map(snapshots, groups)):
        w.writerows(rows)
        fd.write('\n'.join(tickers) + '\n')
        if i % 200 == 0:
            print('requests', i, '/', len(groups), flush=True)
f.close()
