"""Verify the public archive, restore the owner's copy, or audit extracted CSVs."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
M = json.loads((DATA/'manifest.json').read_text(encoding='utf-8'))


def read(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inventory():
    u = read(ROOT/'config/universe.csv')
    c = read(DATA/'coverage.csv')
    check(len({r['symbol'] for r in u}) == len(u) == M['symbols'], 'Universe mismatch')
    check(Counter(r['group'] for r in u) == {'A': 15, 'B': 10, 'C': 3}, 'Group sizes')
    check([(r['symbol'],r['group'],r['start']) for r in u] ==
          [(r['symbol'],r['group'],r['first']) for r in c], 'Universe and coverage disagree')
    check(sum(int(r['rows']) for r in c) == M['rows'], 'Coverage total')
    return c


def archive():
    raw = (DATA/M['archive']).read_bytes()
    check(len(raw)==M['archive_bytes'] and digest(raw)==M['archive_sha256'], 'Archive mismatch')
    return raw


def validate(folder):
    coverage = inventory()
    path = folder/'calendar.csv'
    check(digest(path.read_bytes()) == M['calendar_sha256'], 'Calendar checksum')
    dates = [r['date'] for r in read(path)]
    check(len(dates)==M['sessions'] and dates==sorted(set(dates)) and
          (dates[0], dates[-1]) == (M['first'],M['last']), 'Calendar')
    common = max(x['first'] for x in coverage)
    check(common==M['common_start'] and sum(d>=common for d in dates)==M['common_sessions'], 'Common window')
    groups = Counter()
    for item in coverage:
        t = item['symbol']
        path = folder/'daily'/f'{t}.csv'
        check(digest(path.read_bytes())==item['sha256'], f'{t} checksum')
        bars = read(path)
        check([b['date'] for b in bars]==[d for d in dates if d>=item['first']], f'{t} calendar mismatch')
        check(len(bars)==int(item['rows']) and bars[-1]['date']==item['last'], f'{t} count')
        groups[item['group']] += len(bars)
        factor = 1.
        for bar in reversed(bars):
            label = f"{t} {bar['date']}"
            check(bar['symbol']==t and bar['group']==item['group'],label)
            x = {k:float(v) for k,v in bar.items() if k not in ('date','symbol','group')}
            check(all(map(math.isfinite,x.values())) and x['split_ratio']>0, label)
            for prefix in ('','raw_'):
                op,hi,lo,cl,vol = (x[prefix+k] for k in ('open','high','low','close','volume'))
                check(0<lo<=min(op,cl)<=max(op,cl)<=hi and vol>0, label)
            check(math.isclose(factor,x['shares_factor']),label)
            for k in ('open','high','low','close','dividend'):
                check(math.isclose(x[k], x['raw_'+k]/factor,abs_tol=1e-8), label)
            check(math.isclose(x['volume'],x['raw_volume']*factor),label)
            factor *= x['split_ratio']
    check(dict(groups)==M['group_rows'],'Group row counts')
    print('Verified daily bars:',dict(groups),'total',sum(groups.values()))


def restore(key_path):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = bytes.fromhex(key_path.read_text(encoding='ascii').strip())
    raw = archive()
    plain = AESGCM(key).decrypt(raw[:12],raw[12:],b'equity-reversal/v1')
    check(digest(plain)==M['zip_sha256'], 'ZIP checksum')
    dest = DATA/'local'
    if dest.exists():
        validate(dest)
        return
    names = {'calendar.csv'} | {'daily/'+r['symbol']+'.csv' for r in inventory()}
    with tempfile.TemporaryDirectory(dir=DATA) as tmp, zipfile.ZipFile(io.BytesIO(plain)) as z:
        check(len(z.namelist())==len(names) and set(z.namelist())==names,'Unexpected archive members')
        stage = Path(tmp)/'extracted'
        for name in names:
            path = stage/name
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(z.read(name))
        validate(stage)
        stage.rename(dest)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    actions = ap.add_mutually_exclusive_group()
    actions.add_argument('--key',type=Path,help='Private .key file outside the repository')
    actions.add_argument('--verify',action='store_true',help='Verify the local CSV files')
    args = ap.parse_args()
    if args.key:
        restore(args.key)
    elif args.verify:
        validate(DATA/'local')
    else:
        inventory()
        archive()
        print("Archive checksum and universe verified.", M['symbols'], 'symbols,', M['rows'], 'rows')
