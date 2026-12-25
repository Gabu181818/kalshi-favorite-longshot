"""Public trade history for a random sample of settled markets (up to 1000 per category).

Raw trades would be a few GB, so each market is aggregated on the fly by
(taker side, yes price in cents, time to close bucket).

    python download/kalshi_trades.py     # needs data/markets.csv from kalshi_markets.py
"""
import csv
import os
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from kalshi_api import get, to_ts

PER_CATEGORY = 1000
MIN_VOL = 200
MAX_PAGES = 5      # 5000 trades per market, flagged as truncated beyond that
random.seed(11)


def bucket(hours):
    if hours < 0:
        return 'depois'
    if hours < 1:
        return '<1h'
    if hours < 6:
        return '1-6h'
    if hours < 24:
        return '6-24h'
    return '>24h'


def one_market(m):
    ticker, close_ts = m
    agg = defaultdict(lambda: [0.0, 0])
    cursor, truncated = None, 0
    for page in range(MAX_PAGES + 1):
        if page == MAX_PAGES:
            truncated = 1
            break
        j = get('/markets/trades', {'ticker': ticker, 'limit': 1000, 'cursor': cursor})
        if not j or not j.get('trades'):
            break
        for t in j['trades']:
            side = t.get('taker_outcome_side') or t.get('taker_side')
            if side not in ('yes', 'no'):
                continue
            price = round(float(t['yes_price_dollars']) * 100)
            k = (side, price, bucket((close_ts - to_ts(t['created_time'])) / 3600))
            agg[k][0] += float(t['count_fp'])
            agg[k][1] += 1
        cursor = j.get('cursor')
        if not cursor:
            break
    return ticker, [[ticker, s, p, b, round(v[0], 2), v[1], truncated] for (s, p, b), v in agg.items()]


by_cat = {}
for r in csv.DictReader(open('data/markets.csv')):
    try:
        if r['result'] in ('yes', 'no') and float(r['volume'] or 0) >= MIN_VOL:
            by_cat.setdefault(r['category'], {})[r['ticker']] = int(r['close_ts'])
    except ValueError:
        pass
picked = []
for cat, d in sorted(by_cat.items()):
    items = sorted(d.items())
    picked += random.sample(items, PER_CATEGORY) if len(items) > PER_CATEGORY else items

done = set(open('data/trades_done.txt').read().split()) if os.path.exists('data/trades_done.txt') else set()
todo = [x for x in picked if x[0] not in done]
new = not os.path.exists('data/trades_agg.csv')
with open('data/trades_agg.csv', 'a', newline='') as f, open('data/trades_done.txt', 'a') as fd, ThreadPoolExecutor(4) as ex:
    w = csv.writer(f)
    if new:
        w.writerow(['ticker', 'taker_side', 'yes_price_c', 'tbucket', 'contracts', 'ntrades', 'truncated'])
    for i, (ticker, rows) in enumerate(ex.map(one_market, todo)):
        w.writerows(rows)
        fd.write(ticker + '\n')
        if i % 250 == 0:
            print(i, '/', len(todo), flush=True)
