"""Daily S&P 500 above/below contracts (series KXINXU, the 4pm ET close).
One row per market every 5 minutes: best bid, best ask, last price, volume.

    python download/kalshi_spx.py
"""
import csv
import gzip
import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from kalshi_api import get, px

START, END = date(2026, 9, 14), date(2026, 12, 22)
NY = ZoneInfo('America/New_York')
MONTHS = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
OUT = 'data/kalshi_spx.csv.gz'


def markets_for(event):
    # recent events are on /markets, older ones moved to /historical/markets
    for path in ('/markets', '/historical/markets'):
        out, cursor = [], None
        while True:
            j = get(path, {'event_ticker': event, 'limit': 1000, 'cursor': cursor})
            if not j or not j.get('markets'):
                break
            out += j['markets']
            cursor = j.get('cursor')
            if not cursor:
                break
        if out:
            return out, path
    return [], None


def candles(ticker, t0, t1, path):
    if path == '/markets':
        j = get('/markets/candlesticks', {'market_tickers': ticker, 'start_ts': t0, 'end_ts': t1, 'period_interval': 1})
        ms = (j or {}).get('markets') or [{}]
        return ms[0].get('candlesticks') or []
    j = get('/historical/markets/%s/candlesticks' % ticker, {'start_ts': t0, 'end_ts': t1, 'period_interval': 1})
    return (j or {}).get('candlesticks') or []


os.makedirs('data', exist_ok=True)
with gzip.open(OUT, 'wt', newline='') as f:
    w = csv.writer(f)
    w.writerow(['date', 'event_ticker', 'market_ticker', 'strike', 'ts_utc', 'yes_bid', 'yes_ask',
                'last_price', 'volume', 'result', 'expiration_value'])
    d = START
    while d <= END:
        if d.weekday() < 5:
            event = 'KXINXU-%s%s%02dH1600' % (d.strftime('%y'), MONTHS[d.month - 1], d.day)
            mkts, path = markets_for(event)
            t0 = int(datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).timestamp())
            t1 = int(datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY).timestamp())
            n = 0
            for m in mkts:
                for c in candles(m['ticker'], t0, t1, path):
                    ts = c.get('end_period_ts')
                    if ts is None or ts % 300:
                        continue
                    w.writerow([d, event, m['ticker'], m.get('floor_strike'),
                                datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
                                px(c.get('yes_bid')), px(c.get('yes_ask')), px(c.get('price')),
                                c.get('volume_fp', c.get('volume', '')), m.get('result'), m.get('expiration_value')])
                    n += 1
                time.sleep(0.05)
            print(d, len(mkts), 'markets', n, 'rows', flush=True)
        d += timedelta(days=1)
