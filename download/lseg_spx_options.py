"""5 minute bid/ask for same day SPX calls (SPXW), one file per trading day.

This one runs inside LSEG Workspace CodeBook, not on a normal machine: paste it
in a notebook cell. CodeBook blocks `os`, so there is no folder handling here.
Download the merged lseg_opt.csv.gz from the CodeBook file browser afterwards.

RIC format: SPXW + month letter (a-l for calls) + DD + YY + strike*10 + .U
Options that expired more than a few days ago also need ^ + month letter + YY.
"""
import time

import lseg.data as ld
import pandas as pd

ld.open_session()
spx = ld.get_history('.SPX', fields=['OPEN_PRC', 'HIGH_1', 'LOW_1', 'TRDPRC_1'], interval='1D',
                     start='2026-09-11', end='2026-12-22')
CALL = 'abcdefghijkl'
EXPIRED = 'ABCDEFGHIJKL'


def bars(ric, d):
    day = d.strftime('%Y-%m-%d')
    return ld.get_history(ric, fields=['BID', 'ASK'], interval='5min', start=day + 'T13:25:00', end=day + 'T21:10:00')


def have(fn):
    try:
        return len(pd.read_csv(fn, nrows=2)) > 0
    except Exception:
        return False


t0 = time.time()
for d, row in spx.iterrows():
    fn = 'opt_%s.csv' % d.strftime('%Y%m%d')
    if have(fn):
        continue
    # every strike the index got near that day, plus 40 points each side
    lo = int((row['LOW_1'] - 40) // 5 * 5)
    hi = int((row['HIGH_1'] + 40) // 5 * 5 + 5)
    base = 'SPXW' + CALL[d.month - 1] + d.strftime('%d%y')
    suffix = '^' + EXPIRED[d.month - 1] + d.strftime('%y')
    use, out = None, []
    for k in range(lo, hi + 1, 5):
        ric = base + str(k * 10).zfill(5) + '.U'
        for cand in ([ric + suffix, ric] if use is None else [ric + use]):
            try:
                h = bars(cand, d)
            except Exception:
                continue
            if len(h):
                use = suffix if cand.endswith(suffix) else ''
                h = h.reset_index()
                h.columns = ['ts'] + list(h.columns[1:])
                h['strike'] = k
                out.append(h.reindex(columns=['ts', 'strike', 'BID', 'ASK']))
                break
    if out:
        pd.concat(out).to_csv(fn, index=False)
    print(d.date(), len(out), 'strikes', round(time.time() - t0), 's', flush=True)

files = ['opt_%s.csv' % d.strftime('%Y%m%d') for d in spx.index]
pd.concat([pd.read_csv(f) for f in files if have(f)]).to_csv('lseg_opt.csv.gz', index=False, compression='gzip')
