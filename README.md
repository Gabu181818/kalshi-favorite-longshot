# Favorite-longshot bias on Kalshi: takers vs makers

I wanted to know if there is any pricing inefficiency on Kalshi that someone without
a speed advantage could realistically go after. I ran three tests on public data.
Short version: taking the quote on screen loses money at every price, but resting
orders on the favorite side of cheap contracts made money on real trades.

Data is Nov 3 to Dec 22 2026 for the cross-category tests and Sep 14 to Dec 22 2026
for the S&P test. Everything comes from Kalshi's public API (no account needed) and,
for the option prices, LSEG Workspace.

## 1. Kalshi S&P contracts vs SPX options

Kalshi lists "S&P 500 closes above K" contracts every day. The same probability can
be read off SPX options that expire that day, using a tight call spread:

    P(close > K) ≈ [C(K-5) - C(K+5)] / 10

Across 134,878 matched 5 minute observations (2,388 contracts, 70 days) the Kalshi
mid was on average 1.6c away from the option-implied probability, with a median
Kalshi spread of 3c. About 7% of observations looked like more than 2c of edge
after fees, but trading them once per contract and holding to settlement made
nothing:

| rule | trades | expected | realized |
|---|---|---|---|
| edge > 2c | 1,643 | 5.8c | -0.5c |
| edge > 5c | 1,105 | 9.8c | 1.4c |
| outside the option bid/ask | 1,787 | 2.8c | -3.6c |

Standard error is around 2c. So the gaps were measurement noise (5 minute bars, wide
quotes on in the money calls), not mispricing. This market is well arbitraged.

## 2. Taking the quote, by price

For about 45,000 settled markets in 12 categories I took the quote 6 hours before
close, bought at the ask (yes or no side) and held to the end, net of the taker fee.

| price paid | win rate | profit per contract |
|---|---|---|
| 1-5c | 0.6% | -1.5c |
| 5-15c | 7% | -2.7c |
| 30-50c | 39% | -3.1c |
| 70-85c | 75% | -4.4c |
| 85-95c | 89% | -2.8c |
| 95-99c | 97.7% | -0.7c |

Longshots are the worst deal: a 2c contract needs to hit 2% of the time and hits 0.6%.
You can't just sell them though. 75% of the longshots had no bid at all, and when
there was a bid the event happened 2.8% of the time, so hitting it loses too. The
longshot is expensive at the ask, not at the bid.

## 3. Makers vs takers on real trades

Kalshi's trade feed says which side was the taker. I pulled 7.6M trades from 10,882
sampled markets and computed the profit of each side at settlement. Excluding crypto
(70% of the volume) and markets with more than 5,000 trades:

![maker vs taker](figures/maker_vs_taker.png)

| price the taker paid | taker | maker |
|---|---|---|
| 1-5c | -1.2c | +1.1c |
| 5-15c | -4.4c | +3.8c |
| 15-30c | -4.6c | +3.4c |
| 30-50c | -3.1c | +1.4c (not significant) |
| 70-85c | +2.1c (not significant) | -3.3c |

So the bias is real and it is collected by whoever sits on the favorite side waiting
for someone to buy the longshot. It is strongest in sports and entertainment and
missing in economics, which fits the idea that it comes from people buying lottery
tickets for fun.

![by category](figures/maker_by_category.png)

## What this does not show

- It is seven weeks of data and one of them is the US midterms.
- The maker number is the average over everyone with a resting order, mostly
  professional market makers who are ahead in the queue and cancel faster. A slow
  participant gets filled more often in the bad cases.
- The payoff is very skewed. You lock up 85 to 98c to make 1 to 4c, and one longshot
  that hits wipes out dozens of wins.
- Contracts in the same event or week are correlated, so the real error bars are
  wider than the clustered ones here.

## Next

I'm going to start tracking this live: log the orders I would post on the favorite
side in sports and entertainment markets, then check against the trade feed whether
they would have been filled and how they settled. If the edge survives for someone
who is not first in the queue, the plan is to use it in the quant fund I'm building
at TAMID at Brown.

## Running it

    pip install -r requirements.txt
    python download/kalshi_spx.py
    python download/kalshi_markets.py
    python download/kalshi_trades.py
    python analysis/spx_vs_options.py
    python analysis/taker_snapshots.py
    python analysis/maker_taker_trades.py

`download/lseg_spx_options.py` runs inside LSEG CodeBook and needs a Workspace
license. The option data itself is not in this repo because of that license.
