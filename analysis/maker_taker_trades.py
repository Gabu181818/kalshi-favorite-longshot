"""Test 3: who actually makes money, the side taking the quote or the resting order?

Every trade on Kalshi reports which side was the taker. The maker is the other side.
Trades were pre-aggregated per market by taker side, price and time to close
(see download/kalshi_trades.py).
"""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from common import fee, cluster_se, PRICE_BINS, PRICE_LABELS

tr = pd.read_csv('data/trades_agg.csv', on_bad_lines='skip')
mk = pd.read_csv('data/markets.csv', on_bad_lines='skip', low_memory=False).drop_duplicates('ticker')
j = tr.merge(mk[['ticker', 'event_ticker', 'category', 'result', 'fee_type']], on='ticker')
j = j[j.result.isin(['yes', 'no']) & (j.tbucket != 'depois')].copy()   # 'depois' = printed after close
y = (j.result == 'yes').astype(int)

p_yes = j.yes_price_c / 100
j['price'] = np.where(j.taker_side == 'yes', p_yes, 1 - p_yes)    # what the taker paid for his side
j['win'] = np.where(j.taker_side == 'yes', y, 1 - y)
maker_fee = np.where(j.fee_type == 'quadratic', 0, fee(j.price, .0175))
j['taker_pnl'] = (j.win - j.price - fee(j.price)) * j.contracts
j['maker_pnl'] = (j.price - j.win - maker_fee) * j.contracts
j['bucket'] = pd.cut(j.price, PRICE_BINS, labels=PRICE_LABELS)

print('markets', j.ticker.nunique(), '| trades', int(j.ntrades.sum()), '| contracts', int(j.contracts.sum()))

# Crypto is 70% of all contracts traded here and would swamp everything else.
# Markets cut off at 5000 trades only have their last trades, so I leave them out too.
main = j[(j.category != 'Crypto') & (j.truncated == 0)]


def table(g):
    n = g.contracts.sum()
    return pd.Series({'markets': g.ticker.nunique(), 'contracts_k': n / 1000,
                      'taker_c': 100 * g.taker_pnl.sum() / n,
                      'maker_c': 100 * g.maker_pnl.sum() / n,
                      'se_c': 100 * cluster_se(g.maker_pnl, n, g.event_ticker)})


by_price = main.groupby('bucket', observed=True).apply(table).round(2)
print('\nper contract, by the price the taker paid')
print(by_price)
by_price.to_csv('results/maker_taker_by_price.csv')

longshot = j[(j.price <= .15) & (j.truncated == 0)]
by_cat = longshot.groupby('category').apply(table)
by_cat = by_cat[by_cat.markets >= 100].sort_values('maker_c', ascending=False).round(2)
print('\nmaker on the other side of longshot buys (taker paid 1-15c), by category')
print(by_cat)
by_cat.to_csv('results/maker_vs_longshot_by_category.csv')

mk['week'] = pd.to_datetime(mk.close_ts, unit='s').dt.to_period('W').astype(str)
wk = main[main.price <= .15].merge(mk[['ticker', 'week']], on='ticker').groupby('week').apply(table)
print('\nsame thing week by week (no crypto)')
print(wk[wk.markets >= 100].round(2))

fig, ax = plt.subplots(figsize=(7, 4))
x = np.arange(len(by_price))
ax.bar(x - .2, by_price.taker_c, .4, label='taker', color='#c0504d')
ax.bar(x + .2, by_price.maker_c, .4, label='maker', color='#4f81bd')
ax.axhline(0, color='k', lw=.8)
ax.set_xticks(x)
ax.set_xticklabels(by_price.index)
ax.set_xlabel('price the taker paid (cents)')
ax.set_ylabel('profit per contract (cents)')
ax.set_title('Kalshi, Nov 3 to Dec 22 2026, ex crypto')
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig('figures/maker_vs_taker.png', dpi=160)

fig, ax = plt.subplots(figsize=(7, 4))
c = by_cat.sort_values('maker_c')
ax.barh(c.index, c.maker_c, xerr=c.se_c, color='#4f81bd', ecolor='gray')
ax.axvline(0, color='k', lw=.8)
ax.set_xlabel('maker profit per contract (cents), taker paid 1-15c')
fig.tight_layout()
fig.savefig('figures/maker_by_category.png', dpi=160)
