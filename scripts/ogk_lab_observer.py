"""Read-only OGK lab observer. Python 3.13, standard library only."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sqlite3
import statistics
import time
from contextlib import closing

FIELDS = ('connectivity', 'applied_policy_version', 'dns_active',
          'measured_active_seconds', 'service_pid', 'helper_pid')


def sample(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    age = time.time() - path.stat().st_mtime
    if not 0 <= age < 5:
        raise ValueError('Stale status: %.2fs' % age)
    return [data.get(field) for field in FIELDS]


def watch(state, output):
    path = state / 'status.json'
    if not path.is_file():
        raise SystemExit(f'No Agent status: {path}')
    with output.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['utc', 'elapsed_s', *FIELDS])
        start = time.monotonic()
        while True:
            try:
                values = sample(path)
            except (ValueError, OSError) as error:
                values = ['unavailable'] + [None] * (len(FIELDS)-1)
                print(error)
            elapsed = round(time.monotonic()-start, 3)
            writer.writerow([datetime.now(timezone.utc).isoformat(), elapsed, *values])
            stream.flush()
            print(f'{elapsed:9.3f}s', *values, flush=True)
            time.sleep(.25)


def stats(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    values = []
    seen = set()
    for row in rows:
        version = int(row['version'])
        start, end = float(row['click_s']), float(row['applied_s'])
        if version in seen or not (0 <= start <= end < math.inf):
            raise SystemExit(f'Invalid sample for version {version}')
        seen.add(version)
        values.append(end-start)
    if not values:
        raise SystemExit('No samples')
    print('n=%d mean=%.3fs p50=%.3fs p95=%.3fs max=%.3fs over60=%d' % (
        len(values), statistics.mean(values), statistics.median(values),
        sorted(values)[math.ceil(.95*len(values))-1], max(values),
        sum(t > 60 for t in values)))
    if len(values) < 30:
        print('Need at least 30 completed samples. Report timeouts separately.')


def connect(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=2)


def pending(state):
    with closing(connect(state/'events.sqlite')) as db:
        return {row[0] for row in db.execute('SELECT event_id FROM events')}


def verify(ids, server):
    counts = dict.fromkeys(ids, 0)
    with closing(connect(server)) as db:
        for table in ('usage_intervals', 'device_events'):
            for offset in range(0, len(ids), 100):
                batch = ids[offset:offset+100]
                marks = ','.join('?' for _ in batch)
                query = (f'SELECT event_id,COUNT(*) FROM {table} '
                         f'WHERE event_id IN ({marks}) GROUP BY event_id')
                for event, count in db.execute(query, batch):
                    counts[event] += count
    print('expected=', len(ids), 'missing=', sum(v==0 for v in counts.values()),
          'duplicate=', sum(v>1 for v in counts.values()))
    return bool(ids) and all(v==1 for v in counts.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['watch', 'stats', 'snapshot', 'verify'])
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    base = Path(os.environ.get('ProgramData', r'C:\ProgramData'))
    state = base/'OpenGuardKidsB05'
    if args.mode == 'watch':
        watch(state, args.file)
    elif args.mode == 'stats':
        stats(args.file)
    elif args.mode == 'snapshot':
        ids = sorted(pending(state))
        if not ids:
            raise SystemExit('Empty backlog. Generate lab activity while offline and retry.')
        with args.file.open('x', encoding='utf-8') as stream:
            json.dump(ids, stream)
        print('pending=', len(ids), 'Keep this UUID file private.')
    else:
        ids = json.loads(args.file.read_text(encoding='utf-8'))
        left = len(set(ids) & pending(state))
        print('still_pending=', left)
        if not verify(ids, base/'OpenGuardKidsProjectLab'/'server.db') or left:
            raise SystemExit('Not confirmed')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Stopped')

