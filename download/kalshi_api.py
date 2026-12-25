import random
import time
from datetime import datetime, timezone

import requests

BASE = 'https://external-api.kalshi.com/trade-api/v2'   # public market data, no login
_s = requests.Session()


def get(path, params=None, tries=7):
    for i in range(tries):
        try:
            r = _s.get(BASE + path, params=params, timeout=40)
        except requests.RequestException:
            time.sleep(1 + i)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(1.5 * (i + 1) + random.random())
            continue
        return None
    return None


def to_ts(s):
    return int(datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()) if s else None


def px(candle_side):
    # live candles use close_dollars, the historical endpoint uses close
    if not isinstance(candle_side, dict):
        return ''
    v = candle_side.get('close_dollars', candle_side.get('close'))
    return '' if v is None else v


def utc(y, m, d):
    return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())
