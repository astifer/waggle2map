"""Research 04: leave one feeder out, evaluate the endpoint in local metres."""
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import numpy as np
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / 'docs/research/targets'
RAW = HERE / 'raw'
FILES = {
    'cal.csv': 'd8ebd8dad67bc2ed205b900332e4de851a1f33dc5316e11c132aa759e9badf8d',
    'wang.xlsx': '35a8857addfdf2c6d04b28cfb775ab873e57b27121d3266416b17f7544699362'
}
# Coordinates and nominal vectors from Wang et al., Methods.
HIVES = [(50.813910, 8.872658), (50.815156, 8.913284)]
STATIONS = {
    'F1': (50.817761, 8.870755, 431, 344, 'Fig_S1_F1_dance_60', 'Fig_S1_F1_dance_65', 60, 65),
    'F2': (50.815673, 8.877301, 387, 65, 'Fig_S1_F2_dance_55', 'Fig_S1_F2_dance_70', 55, 70),
    'F3': (50.815384, 8.883226, 773, 81, 'Fig_S1_F3_dance_60', 'Fig_S1_F3_dance_65', 60, 65),
    'F6': (50.814054, 8.878770, 2300, 270, 'Fig_S1_F6_dance_60','Fig_S1_F6dance_65',60,65)
}


def local(hive, target):
    # WGS84 local east/north (midpoint radii of curvature).
    lat, lon = np.radians(hive)
    y, x = np.radians(target)
    mid = (lat + y) / 2
    e2 = 0.00669437999014
    w = np.sqrt(1 - e2*np.sin(mid)**2)
    return 6378137 * (np.cos(mid)*(x-lon)/w + 1j*(1-e2)*(y-lat)/w**3)


def vector(deg):
    return 1j * np.exp(-1j*np.radians(deg))


def virginia():
    with (RAW/'cal.csv').open() as f:
        rows = list(csv.DictReader(f))
    def num(k):
        return np.array([float(r[k]) for r in rows])
    theta = num('azimuth') + num('MeanAngle')
    unit = 1j*np.exp(-1j*theta)
    src = num('HiveEasting') + 1j*num('HiveNorthing')
    dst = num('FeederEasting') + 1j*num('FeederNorthing')
    np.testing.assert_allclose(unit, 1j*np.exp(-1j*num('heading')), atol=1e-10)
    np.testing.assert_allclose(abs(dst-src), num('true.distance'), atol=1)
    assert len({r['DanceID'] for r in rows}) == len(rows) == 859
    return dict(site=np.array(['V'+r['FeederID'] for r in rows]), hive=np.array([r['HiveID'] for r in rows]),
                bee=np.array([r['BeeID'] for r in rows]), key=np.array([r['DanceID'] for r in rows]),
                time=np.array([(datetime.strptime(r['DateTime'], '%Y-%m-%d %H:%M:%S')-datetime(2017,1,1)).total_seconds() for r in rows]),
                x=num('MeanDuration'), u=unit, truth=dst-src)


def germany(nominal=False, subset=False):
    wb = load_workbook(RAW/'wang.xlsx', data_only=True, read_only=True)
    def sheet(name):
        return np.array([r[:3] for r in list(wb[name].values)[1:] if r[0] is not None], float)
    rows = []
    for name, (lat, lon, d, angle, a, b, s, t) in STATIONS.items():
        h = int(name == 'F6')
        target = d * vector(angle) if nominal else local(HIVES[h], (lat, lon))
        first, second = sheet(a), sheet(b)
        np.testing.assert_array_equal(first[:,0],second[:,0])
        # s and t are arbitrary projections. Differencing removes the radar offset.
        delta = (second[:,1:] - first[:,1:]) / (t-s)
        origin = first[:,1:] - s*delta
        assert np.ptp(origin, axis=0).max() < 1e-6
        z = delta[:,0] + 1j*delta[:,1]
        assert np.max(abs(abs(z)-first[:,0])) <= .501
        keep = np.arange(len(first))
        if subset and h:
            # Map the shorter 80m sheet to the original rows, preserving multiplicities.
            lookup = {}
            for j, p in enumerate(origin+80*delta):
                lookup.setdefault(tuple(p.round(5)),[]).append(j)
            keep = [lookup[tuple(p.round(5))].pop() for p in sheet('Fig_S1_F6_dance_80')[:,1:]]
            assert len(keep) == len(set(keep)) == 680
        rows.extend((name, str(h+1), '', f'{name}-{i+2}', first[i,0], z[i]/abs(z[i]), target) for i in keep)
    wb.close()
    return {k:np.array(v) for k,v in zip(('site','hive','bee','key','x','u','truth'),zip(*rows))}


def folds(data, guard=None):
    for s in np.unique(data['site']):
        held = data['site']==s
        for block in np.unique(data['hive'][held]) if guard=='hive' else [None]:
            test = held if block is None else held & (data['hive']==block)
            train = ~held
            if guard:
                train &= ~np.isin(data[guard],data[guard][test])
            assert train.any() and not np.any(train & test)
            yield train, test


def fit(x, y, test, va):
    # Penalise curvature only. Fixed penalty, no test-based hyperparameter search.
    scale = np.mean(x)
    def design(v):
        if va:
            hinges = np.maximum(0,v[:,None]-np.quantile(x,[.25,.50,.75]))
            return np.column_stack((np.ones(len(v)), v, hinges))/scale
        return np.column_stack((v/scale,(v/scale)**2))
    a,b = design(x),design(test)
    p = 2 if va else 1
    plain = b[:,:p] @ np.linalg.lstsq(a[:,:p], y, rcond=None)[0]
    penalty = np.diag([0]*p+[.01]*(a.shape[1]-p))
    smooth = b @ np.linalg.solve(a.T@a/len(x)+penalty,a.T@y/len(x))
    return np.maximum(plain,0),np.maximum(smooth,0)


def predict(data, va, guard=None):
    x,u,v = (data[k] for k in ('x','u','truth'))
    pred = {'reference':u*(np.maximum(0,(x-.17)/1.38)*1000 if va else x*60)}
    for name in ['linear','curve','fixed_direction','no_dance']:
        pred[name] = np.full_like(u, np.nan)
    for tr, ts in folds(data,guard):
        r, c = fit(x[tr],abs(v[tr]),x[ts],va)
        pred['linear'][ts] = u[ts]*r
        pred['curve'][ts] = u[ts]*c
        other = np.array([np.mean(v[tr & (data['site']==i)]) for i in np.unique(data['site'][tr])])
        pred['fixed_direction'][ts] = r*np.exp(1j*np.angle(np.mean(other/abs(other))))
        pred['no_dance'][ts] = np.mean(other)
    assert all(np.isfinite(z).all() for z in pred.values())
    return pred


def stats(err):
    return dict(median=float(np.median(err)),mean=float(np.mean(err)),p90=float(np.quantile(err,.9)),
                **{f'hit{d}':float(np.mean(err<=d)) for d in (50,100,200)})


def score(data,pred):
    v,s = data['truth'],data['site']
    res = {}
    for k,z in pred.items():
        err = abs(z-v)
        by = {i:stats(err[s==i]) for i in np.unique(s)}
        res[k] = dict(**stats(err),by=by,macro_mean=float(np.mean([a['mean'] for a in by.values()])),
                      median_range=float(np.median(abs(abs(z)-abs(v)))))
    return res


def grouped(data, z, va):
    # Paired samples: compare first observation with a group including that observation.
    rng = np.random.default_rng(4026)
    err = z-data['truth']
    out = []
    for s in np.unique(data['site']):
        idx = np.flatnonzero(data['site']==s)
        pool = [idx[data['bee'][idx]==b] for b in np.unique(data['bee'][idx])] if va else [idx]
        if va:
            ids = np.argsort(rng.random((5000,len(pool))),axis=1)[:,:5]
            draw = np.array([[g[int(u*len(g))] for g,u in zip((pool[j] for j in row),us)]
                             for row,us in zip(ids,rng.random(ids.shape))])
        else:
            draw = idx[np.argsort(rng.random((5000,len(idx))),axis=1)[:,:5]]
        out.append(err[draw])
    e = np.vstack(out)
    return dict(one=stats(abs(e[:,0])),five=stats(abs(e.mean(axis=1))))


def evaluate(data,va):
    pred = predict(data,va)
    v,u,s = (data[k] for k in ('truth','u','site'))
    meta = dict(n=len(v),models=score(data,pred),averaging=grouped(data,pred['linear'],va),
                angle_median=float(np.median(abs(np.degrees(np.angle(u/v))))),
                ranges={k:float(np.mean(abs(v[s==k]))) for k in np.unique(s)})
    if va:
        for guard in ('bee','hive'):
            meta[guard] = score(data,predict(data,va,guard))
    return meta,pred


def past(data, minutes):
    # The current dance is always first. Ties are never counted as history.
    for i,t in enumerate(data['time']):
        lag = t - data['time']
        choices = np.flatnonzero((lag>0)&(lag<=60*minutes)&(data['hive']==data['hive'][i]))
        yield np.r_[i,choices[np.argsort(lag[choices],kind='stable')[:4]]]


def temporal(data, minutes):
    x,u,v = (data[k] for k in ('x','u','truth'))
    singles = np.full_like(u,np.nan)
    smooth = np.full_like(u,np.nan)
    history = list(past(data,minutes))
    for train,test in folds(data,'hive'):
        idx = np.flatnonzero(test)
        # Decode all neighbours with the current fold, never their own labels or folds.
        xy = u*fit(x[train],abs(v[train]),x,True)[0]
        singles[idx] = xy[idx]
        for i in idx:
            smooth[i] = xy[history[i]].mean()
    mixed = np.array([len(set(data['site'][a]))>1 for a in history])
    counts = np.array([len(a) for a in history])
    report = dict(window=minutes,cold=int(sum(counts==1)),mixed=int(mixed.sum()),
                  full=int(sum(counts==5)),models=score(data,dict(single=singles,recent=smooth)))
    for key,mask in [('mixed_windows',mixed),('pure_windows',~mixed)]:
        report[key] = [stats(abs(z-v)[mask]) for z in (singles,smooth)] if mask.any() else None
    return report,singles,smooth,counts


def main():
    for name, digest in FILES.items():
        assert hashlib.sha256((RAW/name).read_bytes()).hexdigest()==digest
    report,chart = {},{}
    with (PUBLIC/'predictions.csv').open('w',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        for va,region,data in ((True,'VA',virginia()),(False,'DE',germany())):
            report[region],pr = evaluate(data,va)
            if va:
                writer.writerow(['study','station','record','signal','bearing_deg','target_e','target_n']+
                                [k+'_'+j for k in pr for j in ('east','north','miss')])
                report[region]['history'] = {str(w):temporal(data,w)[0] for w in [5,20]}
                hist, single, smooth, counts = temporal(data,10)
                report[region]['history']['10'] = hist
                with (PUBLIC/'history.csv').open('w',newline='') as out:
                    h = csv.writer(out,lineterminator='\n')
                    h.writerow(['dance','n','single_e','single_n','recent_e','recent_n','single_miss','recent_miss'])
                    for key,n,a,b,v in zip(data['key'],counts,single,smooth,data['truth']):
                        h.writerow([key,n]+[round(float(c),7) for c in [a.real,a.imag,b.real,b.imag,abs(a-v),abs(b-v)]])
            for i,s in enumerate(data['site']):
                v = data['truth'][i]
                points = [p[i] for p in pr.values()]
                row = [data['x'][i], np.degrees(np.angle(1j/data['u'][i]))%360,v.real,v.imag]
                row += [c for z in points for c in (z.real,z.imag,abs(z-v))]
                writer.writerow([region,s,data['key'][i]]+[round(float(c),7) for c in row])
                chart.setdefault(s,[]).append([round(float(c),3) for c in row[:4]+[c for z in (points[:4]+([single[i],smooth[i]] if va else [])) for c in (z.real,z.imag)]])
    for flag in ['nominal','subset']:
        d = germany(**{flag:True})
        report['DE'][flag] = score(d,predict(d,False))
    (HERE/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    (PUBLIC/'points.js').write_text('const TARGETS='+json.dumps(chart,separators=(',',':'),allow_nan=False)+';\n')
    for r,d in report.items():
        print(r,'angle',d['angle_median'],'ranges',d['ranges'])
        for k,m in d['models'].items():
            print(k,' '.join(f'{x}={m[x]:.3f}' for x in ['median','mean','p90','hit50','hit100','hit200','macro_mean','median_range']))
        print(d['averaging'])
        for test in ('bee','hive','nominal','subset'):
            if test in d:print(test,[round(m['median'],2) for m in d[test].values()])


if __name__=='__main__':
    main()
