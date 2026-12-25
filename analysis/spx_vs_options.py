"""Test 1: are Kalshi's daily S&P 500 contracts priced in line with SPX options?

P(S&P closes above K) is backed out from a call spread:
    [C(K-5) - C(K+5)] / 10
which pays 0 below K-5 and 10 above K+5, so its price / 10 is roughly that probability.
"""
import pandas as pd
import numpy as np
from common import fee, cluster_se

opt = pd.read_csv('data/lseg_opt.csv.gz', parse_dates=['ts'])
kal = pd.read_csv('data/kalshi_spx.csv.gz', parse_dates=['ts_utc'])

opt = opt[(opt.ASK > 0) & (opt.ASK >= opt.BID)].copy()
opt['mid'] = (opt.BID + opt.ASK) / 2
# LSEG stamps a 5 min bar with its start time, Kalshi with the end. Shifting by
# 5 min cut the mean abs difference from 4.3c to 1.6c, so the bars line up this way.
opt['t'] = opt.ts + pd.Timedelta(minutes=5)

lo = opt[['t', 'strike', 'BID', 'ASK', 'mid']].copy()
lo['strike'] += 5
lo.columns = ['t', 'strike', 'bid_lo', 'ask_lo', 'mid_lo']
hi = opt[['t', 'strike', 'BID', 'ASK', 'mid']].copy()
hi['strike'] -= 5
hi.columns = ['t', 'strike', 'bid_hi', 'ask_hi', 'mid_hi']
spread = lo.merge(hi, on=['t', 'strike'])
spread['p'] = ((spread.mid_lo - spread.mid_hi) / 10).clip(0, 1)
spread['p_lo'] = (spread.bid_lo - spread.ask_hi) / 10   # what you get selling the spread
spread['p_hi'] = (spread.ask_lo - spread.bid_hi) / 10   # what you pay buying it

kal = kal[kal.result.isin(['yes', 'no'])].copy()
kal['y'] = (kal.result == 'yes').astype(int)
j = kal.merge(spread, left_on=['ts_utc', 'strike'], right_on=['t', 'strike'])
j['date'] = pd.to_datetime(j.date)
close = j.groupby('date').ts_utc.transform('max')
j = j[j.ts_utc < close].copy()          # drop the last print of the day
j['kmid'] = (j.yes_bid + j.yes_ask) / 2

d = j.kmid - j.p
print('observations', len(j), '| days', j.date.nunique(), '| contracts', j.market_ticker.nunique())
print('kalshi mid - option prob: mean %.4f, mean abs %.4f' % (d.mean(), d.abs().mean()))
print('median kalshi spread: %.2f' % (j.yes_ask - j.yes_bid).median())
print('option prob inside kalshi bid/ask: %.1f%%' % (100 * ((j.p >= j.yes_bid) & (j.p <= j.yes_ask)).mean()))

# edge after fees if you take the kalshi quote and treat the option prob as fair value
j['edge_buy'] = j.p - j.yes_ask - fee(j.yes_ask)
j['edge_sell'] = j.yes_bid - j.p - fee(j.yes_bid)
j['pnl_buy'] = j.y - j.yes_ask - fee(j.yes_ask)
j['pnl_sell'] = j.yes_bid - j.y - fee(j.yes_bid)
# stricter version: the kalshi quote has to be outside the option bid/ask band
j['hard_buy'] = j.p_lo - j.yes_ask - fee(j.yes_ask)
j['hard_sell'] = j.yes_bid - j.p_hi - fee(j.yes_bid)
print('share of observations with edge > 2c: %.1f%%' % (100 * (j[['edge_buy', 'edge_sell']].max(axis=1) > .02).mean()))


def first_signal(th, buy='edge_buy', sell='edge_sell'):
    # one trade per contract, at the first signal, held to settlement
    b = j[j[buy] > th].assign(pnl=lambda x: x.pnl_buy, exp=lambda x: x[buy])
    s = j[j[sell] > th].assign(pnl=lambda x: x.pnl_sell, exp=lambda x: x[sell])
    return pd.concat([b, s]).sort_values('ts_utc').groupby('market_ticker').first()


rows = []
for name, th, cols in [('edge > 2c', .02, ('edge_buy', 'edge_sell')),
                       ('edge > 5c', .05, ('edge_buy', 'edge_sell')),
                       ('outside option bid/ask', 0, ('hard_buy', 'hard_sell'))]:
    t = first_signal(th, *cols)
    rows.append({'rule': name, 'trades': len(t),
                 'expected_c': 100 * t.exp.mean(), 'realized_c': 100 * t.pnl.mean(),
                 'se_c': 100 * cluster_se(t.pnl, len(t), t.date)})
out = pd.DataFrame(rows).round(2)
print(out.to_string(index=False))
out.to_csv('results/spx_vs_options.csv', index=False)
