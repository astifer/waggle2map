"""Research 07. All angles in degrees clockwise from north, offsets in metres."""
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / 'docs/research/individual'
SOURCE = HERE.parent / 'targets/raw/cal.csv'
MODELS = ('single', 'history', 'peer_angle', 'peer_range', 'peer', 'peer_history',
          'pooled', 'pooled_history', 'angle', 'range', 'personal', 'personal_history',
          'clock', 'clock_range')
SHRINK = 5


def wrap(x):
    return (x + 180) % 360 - 180


def heading(z):
    return np.degrees(np.angle(1j * np.conj(z))) % 360


def vector(distance, degrees):
    return 1j * distance * np.exp(-1j * np.radians(degrees))


def load():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == (
        'd8ebd8dad67bc2ed205b900332e4de851a1f33dc5316e11c132aa759e9badf8d')
    with SOURCE.open() as f:
        rows = list(csv.DictReader(f))

    def col(k, dtype=str):
        return np.array([r[k] for r in rows], dtype=dtype)

    times = [datetime.strptime(s, '%Y-%m-%d %H:%M:%S') for s in col('DateTime')]
    sec = np.array([(s - datetime(2017, 1, 1)).total_seconds() for s in times])
    sun = np.degrees(col('azimuth', float))
    raw = np.degrees(col('MeanAngle', float))
    angle = (sun + raw) % 360
    assert np.max(abs(wrap(angle - np.degrees(col('heading', float))))) < 1e-7
    truth = (col('FeederEasting', float) - col('HiveEasting', float)
             + 1j * (col('FeederNorthing', float) - col('HiveNorthing', float)))
    return dict(id=col('DanceID', int), bee=col('BeeID'), hive=col('HiveID'),
                day=np.array([s.date().isoformat() for s in times]), sec=sec,
                time=np.array([s.time().isoformat() for s in times]), site=col('FeederID'),
                t=col('MeanDuration', float), raw=raw, sun=sun, angle=angle, truth=truth)


def groups(*cols):
    bins = {}
    for i, key in enumerate(zip(*cols)):
        bins.setdefault(key, []).append(i)
    for k, values in sorted(bins.items()):
        yield k, np.array(values)


def pairs(d):
    rows = []
    for (bee, site, day), ix in groups(d['bee'], d['site'], d['day']):
        if len(ix) < 2:
            continue
        i, j = ix[np.lexsort((d['id'][ix], d['sec'][ix]))][[0, -1]]
        sun = wrap(d['sun'][j] - d['sun'][i])
        shift = wrap(d['raw'][j] - d['raw'][i])
        rows.append(dict(bee=bee, feeder=site, day=day, first=int(d['id'][i]),
                         last=int(d['id'][j]), minutes=(d['sec'][j]-d['sec'][i])/60,
                         sun=sun, shift=shift, residual=wrap(sun + shift)))
    return rows


def compensation(rows, minimum):
    valid = [r for r in rows if abs(r['sun']) >= minimum]
    x, y, z = [np.array([r[k] for r in valid]) for k in ('sun', 'shift', 'residual')]
    return dict(n=len(x), bees=len(set(r['bee'] for r in valid)),
                slope=float(-x @ y / (x @ x)), median_sun=np.median(abs(x)),
                median_raw=np.median(abs(y)), median_error=np.median(abs(z)),
                improvement=int(np.sum(abs(z) < abs(y))), opposite=int(np.sum(x*y < 0)))


def context(d):
    """Strictly prior observations only. Ties in the archive keep input order."""
    past, peers = [], []
    rate = np.full(len(d['id']), np.nan)
    proxy = np.full((len(rate), 2), np.nan)
    for i, t in enumerate(d['sec']):
        lag = t - d['sec']
        ix = np.flatnonzero((lag > 0) & (lag <= 600) & (d['hive'] == d['hive'][i]))
        ix = ix[np.argsort(lag[ix], kind='stable')]
        past.append(np.r_[i, ix[:4]])
        # Use the longest available baseline in the window to reduce rounding noise.
        if len(ix) and lag[ix[-1]] >= 60:
            j = ix[-1]
            rate[i] = wrap(d['sun'][i] - d['sun'][j]) * 60 / lag[j]
        seen = {d['bee'][i]}
        keep = []
        for j in ix:
            if d['bee'][j] not in seen:
                seen.add(d['bee'][j])
                keep.append(j)
            if len(keep) == 4:
                break
        peers.append(keep)
        if len(keep) >= 2:
            centre = heading(vector(1, d['angle'][keep]).mean())
            proxy[i] = (wrap(d['angle'][i] - centre), d['t'][i] - d['t'][keep].mean())
    return past, peers, rate, proxy


def slope(speed, residual):
    ok = np.isfinite(speed)
    x = speed[ok]
    if len(x) < 4 or np.ptp(x) < .15:
        return np.nan, np.nan
    dx = x - x.mean()
    return float(dx @ residual[ok] / (dx @ dx + .25)), x.mean()


def prior(d, i, site):
    return ((d['hive'] == d['hive'][i]) & (d['day'] < d['day'][i]) & (d['site'] != site))


def fit(d, hive, site, cutoff=None):
    tr = (d['hive'] != hive) & (d['site'] != site)
    if cutoff is not None:
        tr &= d['day'] < cutoff
    if len(set(d['site'][tr])) < 2:
        return None
    x = np.column_stack((np.ones(tr.sum()), d['t'][tr]))
    return np.linalg.lstsq(x, abs(d['truth'][tr]), rcond=None)[0]


def predict(d, ctx, forward=False):
    past, _, rate, proxy = ctx
    n = len(rate)
    out = {k: np.full(n, complex(np.nan, np.nan)) for k in MODELS}
    detail = {k: np.full(n, np.nan) for k in (
        'n_peer', 'n_label', 'bias_deg', 'bias_m', 'peer_deg', 'peer_m', 'lag_min', 'clock_deg')}
    for (hive, site, day), test in groups(d['hive'], d['site'], d['day']):
        beta = fit(d, hive, site, day if forward else None)
        if beta is None:
            continue
        radius = np.maximum(0, beta[0] + beta[1] * d['t'])
        # Past records in a history window share the query's fold and its distance line.
        known = prior(d, test[0], site)
        angle_err = wrap(d['angle'] - heading(d['truth']))
        range_err = radius - abs(d['truth'])

        def bias(mask):
            return np.array([angle_err[mask].sum(), range_err[mask].sum()]) / (mask.sum()+SHRINK)

        pooled = bias(known)
        cache = {}
        for j in np.unique(np.concatenate([past[i] for i in test])):
            tag = d['bee'] == d['bee'][j]
            history = tag & (d['sec'] < d['sec'][j]) & np.isfinite(proxy[:, 0])
            # Proxy distance residual is the difference in decoded duration-based ranges.
            peer = proxy[history].sum(axis=0) * [1, beta[1]] / (history.sum()+SHRINK)
            labelled = known & tag
            individual = bias(labelled)
            minutes, speed = slope(rate[labelled], angle_err[labelled])
            clock = individual[0]
            if np.isfinite(minutes) and np.isfinite(rate[j]):
                clock += minutes * (rate[j] - speed)
            else:
                minutes = np.nan

            def corrected(a=0., r=0.):
                return vector(max(0, radius[j]-r), d['angle'][j]-a)

            cache[j] = dict(single=corrected(), peer_angle=corrected(peer[0]),
                            peer_range=corrected(r=peer[1]), peer=corrected(*peer),
                            pooled=corrected(*pooled), angle=corrected(individual[0]),
                            range=corrected(r=individual[1]), personal=corrected(*individual),
                            clock=corrected(clock), clock_range=corrected(clock, individual[1]))
            if j in test:
                fields = [history.sum(), labelled.sum(), *individual, *peer, minutes, clock]
                for key, value in zip(detail, fields, strict=True):
                    detail[key][j] = value
        for i in test:
            for key, v in cache[i].items():
                out[key][i] = v
            for key in ('single', 'peer', 'pooled', 'personal'):
                name = 'history' if key == 'single' else key+'_history'
                out[name][i] = np.mean([cache[j][key] for j in past[i]])
    return out, detail


def metrics(a):
    return dict(n=len(a), median=np.median(a), mean=a.mean(), p90=np.percentile(a, 90),
                within100=int(np.sum(a <= 100)), pct100=100*np.mean(a <= 100))


def paired(d, a, b, mask):
    """Change in the median. Keep every row of a sampled day together."""
    rng = np.random.default_rng(701)
    days = [ix[mask[ix]] for _, ix in groups(d['day']) if mask[ix].any()]
    delta = []
    for draw in rng.integers(len(days), size=(2000, len(days))):
        ids = np.concatenate([days[k] for k in draw])
        delta.append(np.median(b[ids]) - np.median(a[ids]))
    diff = b - a

    def macro(key):
        return np.mean([diff[ix][mask[ix]].mean() for _, ix in groups(d[key]) if mask[ix].any()])

    return dict(n=int(mask.sum()), days=len(days), bees=len(set(d['bee'][mask])),
                baseline=np.median(a[mask]), candidate=np.median(b[mask]),
                change=np.median(b[mask])-np.median(a[mask]), mean_change=np.mean(diff[mask]),
                interval=np.percentile(delta, [2.5, 97.5]).tolist(),
                better=int(np.sum(diff[mask] < -1e-6)), worse=int(np.sum(diff[mask] > 1e-6)),
                bee_mean=macro('bee'), feeder_mean=macro('site'))


def csv_out(file, rows):
    with file.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (round(v, 7) if np.isfinite(v) else '')
                             if isinstance(v, (float, np.floating)) else v for k, v in row.items()})


def summary(d, ctx, out, detail, forward, samples):
    masks = dict(all=np.ones(len(d['id']), dtype=bool), peer=detail['n_peer'] > 0,
                 trained=detail['n_label'] > 0, clock=np.isfinite(detail['lag_min']),
                 forward=np.isfinite(forward['single']))
    miss = {k: abs(v-d['truth']) for k, v in out.items()}
    angle = {k: abs(wrap(heading(v)-heading(d['truth']))) for k, v in out.items()}
    radial = {k: abs(abs(v)-abs(d['truth'])) for k, v in out.items()}
    result = {'solar': {n: compensation(samples, n) for n in [5, 10, 20]}}
    result['metrics'] = {k: metrics(v) for k, v in miss.items()}
    result['forward'] = {k: metrics(abs(v-d['truth'])[masks['forward']]) for k, v in forward.items()}
    result['comparisons'] = {k: paired(d, miss[a], miss[b], masks[mask]) for k, a, b, mask in [
        ('primary', 'history', 'peer_history', 'all'), ('label_free', 'single', 'peer', 'all'),
        ('label_free_warm', 'single', 'peer', 'peer'), ('supervised', 'single', 'personal', 'all'),
        ('warm', 'single', 'personal', 'trained'), ('warm_vs_hive', 'pooled', 'personal', 'trained'),
        ('supervised_history', 'history', 'personal_history', 'all')]}
    for key, base, alt, kind, subset in [
            ('clock', 'angle', 'clock', angle, 'clock'),
            ('peer_angle', 'single', 'peer_angle', angle, 'peer'),
            ('peer_range', 'single', 'peer_range', radial, 'peer'),
            ('trained_angle', 'single', 'angle', angle, 'trained'),
            ('trained_range', 'single', 'range', radial, 'trained')]:
        result['comparisons'][key] = paired(d, kind[base], kind[alt], masks[subset])
    errors = wrap(d['angle'] - heading(d['truth']))
    slopes = []
    for (bee, day), ix in groups(d['bee'], d['day']):
        value, _ = slope(ctx[2][ix], errors[ix])
        if np.isfinite(value):
            slopes.append(dict(bee=bee, day=day, apparent_minutes=value, n=len(ix)))
    csv_out(HERE/'clock.csv', slopes)
    by_bee = {}
    for r in slopes:
        by_bee.setdefault(r['bee'], []).append(r['apparent_minutes'])
    repeat = [v for v in by_bee.values() if len(v) > 1]
    result['clock_days'] = dict(fits=len(slopes), bees=len(by_bee), repeated=len(repeat),
                                sign_agreement=sum(bool(v[0]*v[-1] > 0) for v in repeat))
    result['groups'] = {key: {str(code): {k: metrics(v[ix]) for k, v in miss.items()}
                              for (code,), ix in groups(d[key])} for key in ('hive', 'site')}
    result['coverage'] = {k: dict(n=int(mask.sum()), bees=len(set(d['bee'][mask])))
                          for k, mask in masks.items()}
    result['counts'] = dict(days=len(set(d['day'])), sites=len(set(d['site'])),
                            hives=len(set(d['hive'])), tags=len(set(d['bee'])))
    return result


def export(d, ctx, out, detail, samples):
    rows, bees, view = [], [], {}
    for (tag,), ix in groups(d['bee']):
        ix = ix[np.argsort(d['sec'][ix], kind='stable')]
        pair = [abs(p['residual']) for p in samples if p['bee'] == tag and abs(p['sun']) >= 10]
        row = dict(bee=tag, hive=d['hive'][ix[0]], dances=len(ix), days=len(set(d['day'][ix])),
                   feeders=len(set(d['site'][ix])), pairs=len(pair),
                   median_solar_residual=np.median(pair) if pair else None,
                   with_peer=int(sum(detail['n_peer'][ix] > 0)),
                   with_labels=int(sum(detail['n_label'][ix] > 0)),
                   with_clock=int(sum(np.isfinite(detail['lag_min'][ix]))))
        for k, z in out.items():
            row[k+'_median'] = np.median(abs(z[ix] - d['truth'][ix]))
        bees.append(row)
        view[tag] = []
        for i in ix:
            record = {k: d[k][i] for k in ['bee', 'hive', 'day', 'time', 'id', 'site', 'sun', 'raw', 'angle']}
            record.update(rate=ctx[2][i], east=d['truth'][i].real, north=d['truth'][i].imag,
                          history_ids=' '.join(map(str, d['id'][ctx[0][i]])),
                          peer_ids=' '.join(map(str, d['id'][ctx[1][i]])))
            record.update({k: v[i] for k, v in detail.items()})
            for k, z in out.items():
                record[k+'_east'], record[k+'_north'] = z[i].real, z[i].imag
                record[k+'_miss'] = abs(z[i]-d['truth'][i])
            rows.append(record)
            def point(v):
                return [round(v.real, 2), round(v.imag, 2), float(abs(v-d['truth'][i]))]
            item = dict(hive=d['hive'][i], day=d['day'][i], time=d['time'][i], id=int(d['id'][i]),
                        site=d['site'][i], target=point(d['truth'][i]), n=int(detail['n_peer'][i]),
                        labels=int(detail['n_label'][i]), sun=round(d['sun'][i], 2),
                        raw=round(d['raw'][i], 2), angle=round(d['angle'][i], 2))
            for k in ('single', 'peer', 'personal', 'history', 'peer_history', 'personal_history'):
                item[k] = point(out[k][i])
            view[tag].append(item)
    csv_out(PUBLIC/'bees.csv', bees)
    csv_out(PUBLIC/'predictions.csv', rows)
    csv_out(HERE/'pairs.csv', samples)
    (PUBLIC/'view.js').write_text('const BEES7=' + json.dumps(view, allow_nan=False, separators=(',', ':')) + ';\n')


def main():
    d = load()
    ctx = context(d)
    samples = pairs(d)
    out, detail = predict(d, ctx)
    forward, _ = predict(d, ctx, forward=True)
    result = summary(d, ctx, out, detail, forward, samples)
    export(d, ctx, out, detail, samples)
    (HERE/'results.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    for k, v in result['metrics'].items():
        print(f"{k:18s} {v['median']:6.2f} {v['mean']:6.2f} {v['p90']:6.2f} {v['pct100']:5.1f}%")


if __name__ == '__main__':
    main()
