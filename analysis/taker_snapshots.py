"""Test 2: what happens if you just take the quote on screen and hold to settlement?

Uses one quote per market at a fixed number of hours before close, so every market
counts once and nothing about the future decides which price I look at.
"""
import pandas as pd
import numpy as np
from common import fee, cluster_se, PRICE_BINS, PRICE_LABELS

mk = pd.read_csv('data/markets.csv', on_bad_lines='skip', low_memory=False).drop_duplicates('ticker')
snap = pd.read_csv('data/snap.csv', on_bad_lines='skip').drop_duplicates(['ticker', 'horizon_h'])
j = snap.merge(mk, on='ticker')
j = j[j.result.isin(['yes', 'no'])].copy()
j['y'] = (j.result == 'yes').astype(int)

# keep quotes that look like a real two sided book
sp = j.yes_ask - j.yes_bid
j = j[(sp >= 0) & (sp <= .10) & (j.age_min <= 120) & (j.yes_ask > 0) & (j.yes_ask < 1)]

# two possible taker trades per quote: buy yes at the ask, or buy no at 1 - bid
yes = j.assign(price=j.yes_ask, win=j.y)
no = j[j.yes_bid > 0].assign(price=1 - j.yes_bid, win=1 - j.y)
t = pd.concat([yes, no])
t = t[(t.price > 0) & (t.price < 1)]
t['pnl'] = t.win - t.price - fee(t.price)
t['bucket'] = pd.cut(t.price, PRICE_BINS, labels=PRICE_LABELS)


def table(g):
    return pd.Series({'n': len(g), 'avg_price_c': 100 * g.price.mean(), 'win_pct': 100 * g.win.mean(),
                      'pnl_c': 100 * g.pnl.mean(), 'se_c': 100 * cluster_se(g.pnl, len(g), g.event_ticker)})


for h in (1, 6, 24):
    print('\n%dh before close' % h)
    print(t[t.horizon_h == h].groupby('bucket', observed=True).apply(table).round(2))

six = t[t.horizon_h == 6]
six.groupby('bucket', observed=True).apply(table).round(2).to_csv('results/taker_by_price_6h.csv')

# can you just sell the longshots instead? only if somebody is bidding for them
cheap = j[(j.horizon_h == 6) & (j.yes_ask <= .05)]
print('\nlongshots with ask <= 5c:', len(cheap))
print('share with no bid at all: %.0f%%' % (100 * (cheap.yes_bid == 0).mean()))
print('they happened %.2f%% of the time' % (100 * cheap.y.mean()))
sold = six[(six.win == 1 - six.y) & (six.price >= .95)]
print('selling at the bid when there is one: pnl %.2fc, happened %.2f%%' % (100 * sold.pnl.mean(), 100 * sold.y.mean()))
