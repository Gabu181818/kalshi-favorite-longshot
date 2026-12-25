import numpy as np

PRICE_BINS = [0, .05, .15, .30, .50, .70, .85, .95, 1]
PRICE_LABELS = ['1-5', '5-15', '15-30', '30-50', '50-70', '70-85', '85-95', '95-99']


def fee(p, k=0.07):
    # kalshi taker fee per contract (ignores the round-up to the next cent)
    return k * p * (1 - p)


def cluster_se(pnl, n, groups):
    # standard error of sum(pnl) / n, letting pnl be correlated inside each group.
    # markets in the same event settle together so I cluster by event.
    g = pnl.groupby(groups).sum()
    if len(g) < 2:
        return np.nan
    return g.std(ddof=1) * np.sqrt(len(g)) / n
