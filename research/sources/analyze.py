"""Run Research 05 locally. Feeder IDs are used by the case builder and scorer only."""
import csv
from datetime import datetime
from pathlib import Path
from itertools import combinations
import json
import hashlib
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from models import Batch, infer, temporal

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / 'docs/research/sources'
DATA = HERE.parent/'targets'
PREDICTIONS = PUBLIC.parent/'targets/predictions.csv'
SEED = 502621


def read_data():
    checks = {DATA/'raw/cal.csv':'d8ebd8dad67bc2ed205b900332e4de851a1f33dc5316e11c132aa759e9badf8d',
              PREDICTIONS:'40d49663e2d22fc20be2148ba8010b070bbfd2c5667e6e5b60fe7ff58fa88dcb'}
    for name,sha in checks.items():
        if hashlib.sha256(name.read_bytes()).hexdigest()!=sha:
            raise ValueError(f'Expected Research 04 input {name}')
    with (DATA/'raw/cal.csv').open() as f:
        va = list(csv.DictReader(f))
    with PREDICTIONS.open() as f:
        de = [a for a in csv.DictReader(f) if a['study']=='DE' and a['station']!='F6']
    assert len(va)==859 and len(de)==1590
    rows = []
    for a in va:
        dt = datetime.strptime(a['DateTime'],'%Y-%m-%d %H:%M:%S')
        rows.append((a['HiveID'],dt.date().isoformat(),(dt-datetime(2017,1,1)).total_seconds()/60,
                     a['BeeID'],float(a['MeanDuration']),float(a['MeanAngle'])+float(a['azimuth']),
                     a['FeederID'],float(a['FeederEasting'])-float(a['HiveEasting']),
                     float(a['FeederNorthing'])-float(a['HiveNorthing']),a['DanceID']))
    for a in de:
        rows.append(('D','',0.,'',float(a['signal']),np.radians(float(a['bearing_deg'])),
                     a['station'],float(a['target_e']),float(a['target_n']),a['record']))
    return {k:np.array(col) for k,col in zip('hive day minute bee signal angle station east north record'.split(),zip(*rows))}


def case(d, idx, times, alt=False):
    # No station, coordinate, record number, day, file order or K passed into models.
    va = d['hive'][idx[0]]!='D'
    v = d['signal'][idx]
    if va:
        r = 750*v if alt else np.maximum(0,(v-.17)/1.38)*1000
    else:
        r = v*(70 if alt else 60)
    t = d['angle'][idx]
    xy = r[:,None]*np.column_stack((np.sin(t),np.cos(t)))
    return Batch(xy,times-times.min(),d['bee'][idx] if va else None)


def targets(d, idx):
    names = np.unique(d['station'][idx])
    coords = []
    for s in names:
        j = idx[d['station'][idx]==s]
        xy = np.column_stack((d['east'][j],d['north'][j]))
        assert np.ptp(xy,axis=0).max()<1e-5
        coords.append(xy[0])
    return np.array(coords)


def build(d):
    rng = np.random.default_rng(SEED)
    for hive in 'ABC':
        sel = d['hive']==hive
        for day in sorted(set(d['day'][sel])):
            idx = np.flatnonzero(sel & (d['day']==day))
            idx = idx[np.argsort(d['minute'][idx],kind='stable')]
            yield 'days',f'{hive} {day}',idx,d['minute'][idx]
            yield 'shuffle',f'{hive} {day}',rng.permutation(idx),d['minute'][idx]
        idx = np.flatnonzero(sel)
        idx = idx[np.argsort(d['minute'][idx],kind='stable')]
        yield 'campaign',hive,idx,d['minute'][idx]
    for suite,hives,n,mx in [('mix18','ABC',18,4),('mix60','AC',60,4),('germany','D',60,3)]:
        for h in hives:
            idx = np.flatnonzero(d['hive']==h)
            s = d['station'][idx]
            for k in range(1,mx+1):
                groups = [idx[np.isin(s,subset)] for subset in combinations(np.unique(s),k)
                          if np.isin(s,subset).sum()>=n]
                for _ in range(20):
                    pool = groups[rng.integers(len(groups))]
                    for _ in range(10000):
                        subset = rng.choice(pool,n,replace=False)
                        counts = np.unique(d['station'][subset],return_counts=True)[1]
                        if len(counts)==k and counts.min()>=3:
                            break
                    else:
                        raise ValueError('cannot draw case')
                    yield suite,h,subset,np.sort(rng.uniform(0,60,n))


def score(true, points):
    dist = cdist(true,points)
    k,l = dist.shape
    # Unmatched estimates and misses incur a 200 m penalty. One-to-one assignment.
    cost = np.minimum(dist,200.)
    i,j = linear_sum_assignment(cost)
    result = dict(k=k,found=l,exact=int(k==l),abs_k=abs(k-l),
                  ospa=(cost[i,j].sum()+200*abs(k-l))/max(k,l))
    for gate in [50,100]:
        # A valid match always takes precedence over reducing within-gate distance.
        c = np.where(dist<=gate,dist,(max(k,l)+1)*gate)
        a,b = linear_sum_assignment(c)
        good = dist[a,b]<=gate
        hits = int(sum(good))
        result['hits'+str(gate)] = hits
        result['all'+str(gate)] = int(k==l==hits)
        if gate==100:
            pairs = list(zip(a[good].tolist(),b[good].tolist()))
    return result,pairs


def aggregate(rows):
    m = {k:float(np.mean([r[k] for r in rows])) for k in ('exact','abs_k','ospa','all50','all100','found','k')}
    m.update(n=len(rows),correct=sum(r['exact'] for r in rows),complete=sum(r['all100'] for r in rows))
    for g in ('50','100'):
        h = sum(r['hits'+g] for r in rows)
        m['precision'+g] = h/sum(r['found'] for r in rows)
        m['recall'+g] = h/sum(r['k'] for r in rows)
    return m


def summarise(data):
    out = {}
    for suite in dict.fromkeys(r['suite'] for r in data):
        part = [r for r in data if r['suite']==suite]
        out[suite] = {}
        for model in dict.fromkeys(r['model'] for r in part):
            rows = [r for r in part if r['model']==model]
            multi = [r for r in rows if r['k']>1]
            out[suite][model] = dict(aggregate(rows),multi=aggregate(multi),by_k={int(k):aggregate([r for r in rows if r['k']==k])
                                                   for k in sorted(set(r['k'] for r in rows))})
    return out


def main():
    d = read_data()
    results,charts,members,coords = [],[],[],[]
    cases = list(build(d))
    extra = [('rotated',tag,idx,t) for suite,tag,idx,t in cases if suite=='mix18']
    rng = np.random.default_rng(SEED+1)
    for num,(suite,tag,idx,t) in enumerate(cases+extra,1):
        name = f'{num:03d}'
        batch = case(d,idx,t)
        truth = targets(d,idx)
        if suite=='rotated':
            xy = batch.xy.copy()
            for j,station in enumerate(np.unique(d['station'][idx])):
                angle = rng.uniform(0,2*np.pi)
                co,si = np.cos(angle),np.sin(angle)
                mat = np.array([[co,-si],[si,co]])
                mask = d['station'][idx]==station
                xy[mask] = xy[mask]@mat
                truth[j] = truth[j]@mat
            batch = Batch(xy,batch.time,batch.bee)
        pred = infer(batch,12 if suite=='campaign' else 8)
        chart = dict(code=name,suite=suite,tag=tag,xy=batch.xy.round(2).tolist(),
                     time=batch.time.round(2).tolist(),truth=truth.round(2).tolist(),models={})
        for i,j in enumerate(idx):
            members.append((name,d['record'][j],round(float(batch.time[i]),7)))
        if suite in ('days','shuffle'):
            pred.update({'gap'+str(g):temporal(batch,g) for g in [10,30,45]})
        for key,points in pred.items():
            metrics,pairs = score(truth,points)
            results.append(dict(suite=suite,code=name,tag=tag,n=len(idx),model=key,**metrics))
            if key in ('gap10','gap45'):
                continue
            for kind,arr in [('known',truth),('estimate',points)]:
                for j,(x,y) in enumerate(arr):
                    coords.append((name,suite,key,kind,j,round(x,5),round(y,5)))
            chart['models'][key] = dict(p=points.round(2).tolist(),pairs=pairs,loss=round(metrics['ospa'],1))
        if suite in ('days','mix18','germany'):
            alt = infer(case(d,idx,t,True))
            for key,points in alt.items():
                metrics,_ = score(truth,points)
                results.append(dict(suite=suite+'_alt',code=name,tag=tag,n=len(idx),model=key,**metrics))
        charts.append(chart)
    for file,head,body in [('scores',list(results[0]),[list(r.values()) for r in results]),
                           ('members',['code','record','minutes'],members),
                           ('coordinates',['code','suite','model','kind','index','east_m','north_m'],coords)]:
        dest = HERE if file == 'members' else PUBLIC
        with (dest/(file+'.csv')).open('w',newline='') as f:
            w = csv.writer(f,lineterminator='\n')
            w.writerow(head)
            w.writerows(body)
    summary = summarise(results)
    (HERE/'results.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    (PUBLIC/'scenes.js').write_text('const SCENES='+json.dumps(charts,separators=(',',':'),allow_nan=False)+';\n')
    for suite,s in summary.items():
        print(suite,'count/full/all50/loss')
        for model,m in s.items():
            print(model,m['correct'],m['complete'],round(m['all50']*100,1),round(m['ospa'],1))


if __name__=='__main__':
    main()
