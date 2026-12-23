"""Research 06. Use past hive records and preceding cloud-masked Sentinel-2 pixels."""
import csv
from datetime import datetime
from pathlib import Path
import hashlib
import json
import numpy as np
from scipy.ndimage import binary_dilation
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / 'docs/research/landscape'
SRC = HERE.parent/'targets'
TRANSFORM = Transformer.from_crs(32147,32617,always_xy=True)
BACK = Transformer.from_crs(32617,32147,always_xy=True)
UPPER = (544000.,4119760.)
MODELS = ['single','history','image','combined','weak','strong','yellow','recent15',
          'turn90','turn180','turn270','distinct','distinct_image','published','pub_history','pub_all']


def data():
    path = SRC/'raw/cal.csv'
    assert hashlib.sha256(path.read_bytes()).hexdigest()=='d8ebd8dad67bc2ed205b900332e4de851a1f33dc5316e11c132aa759e9badf8d'
    with path.open() as f:
        rows = list(csv.DictReader(f))
    def field(k):
        return np.array([r[k] for r in rows])
    def number(k):
        return field(k).astype(float)
    times=[datetime.strptime(t,'%Y-%m-%d %H:%M:%S') for t in field('DateTime')]
    sec = np.array([(t-datetime(2017,1,1)).total_seconds() for t in times])
    origin = number('HiveEasting')+1j*number('HiveNorthing')
    return dict(site=field('FeederID'),hive=field('HiveID'),bee=field('BeeID'),id=field('DanceID'),
                day=np.array([t.strftime('%Y%m%d') for t in times]),sec=sec,origin=origin,
                truth=number('FeederEasting')+1j*number('FeederNorthing')-origin,
                t=number('MeanDuration'),u=1j*np.exp(-1j*(number('MeanAngle')+number('azimuth'))))


def history(d,distinct=False):
    for i,t in enumerate(d['sec']):
        lag=t-d['sec']
        ix=np.flatnonzero((d['hive']==d['hive'][i])&(lag>0)&(lag<=600))
        keep=[i]
        for j in ix[np.argsort(lag[ix],kind='stable')]:
            if not distinct or d['bee'][j] not in d['bee'][keep]:
                keep.append(j)
            if len(keep)==5:
                break
        yield keep


def folds(d):
    for site,hive in sorted(set(zip(d['site'],d['hive']))):
        yield ((d['site']!=site)&(d['hive']!=hive)),np.flatnonzero((d['site']==site)&(d['hive']==hive))


def decode(d):
    past=list(history(d))
    other=list(history(d,True))
    out={k:np.full(len(past),np.nan+1j*np.nan) for k in ('single','history','distinct')}
    for tr,ts in folds(d):
        x=np.column_stack([np.ones(len(past)),d['t']])
        beta=np.linalg.lstsq(x[tr],abs(d['truth'][tr]),rcond=None)[0]
        xy=d['u']*np.maximum(x@beta,0)
        for i in ts:
            out['single'][i]=xy[i]
            out['history'][i]=xy[past[i]].mean()
            out['distinct'][i]=xy[other[i]].mean()
    pub=d['u']*np.maximum(0,(d['t']-.17)/1.38)*1000
    out.update(published=pub,pub_history=np.array([pub[a].mean() for a in past]))
    return out,np.array([len(a) for a in past])


def stack():
    scenes=json.loads((HERE/'scenes.json').read_text())
    for r in sorted(scenes,key=lambda v:v['date']):
        if not r.get('saved'):
            continue
        assert tuple(r['ul'])==UPPER
        with np.load(HERE/'images'/(r['date']+'.npz')) as a:
            clear=~binary_dilation(~np.isin(a['SCL'],[4,5,6]),iterations=2)
            values=np.stack([a[k] for k in ['B04','B03','B02','B08']],axis=-1).astype(float)
        valid=clear.repeat(2,0).repeat(2,1)&(values.min(axis=2)>0)
        yield datetime.strptime(r['date'],'%Y%m%d'),values,valid


def compose(layers,day):
    rgbn=np.zeros((260,260,4))
    age=np.zeros((260,260),int)
    for stamp,image,ok in layers:
        days=(datetime.strptime(day,'%Y%m%d')-stamp).days
        if 0<days<=45:
            rgbn[ok]=image[ok]
            age[ok]=days
    red,green,blue,nir=np.moveaxis(rgbn,2,0)
    return dict(rgb=rgbn[:,:,:3],age=age,ndvi=(nir-red)/np.maximum(1,nir+red),
                ndyi=(green-blue)/np.maximum(1,green+blue))


def pixels(absolute):
    x,y=TRANSFORM.transform(absolute.real,absolute.imag)
    return (np.asarray(x)-UPPER[0])/10-.5+1j*((UPPER[1]-np.asarray(y))/10-.5)


def reweight(base,origin,images,beta=2.,field='ndvi',max_age=45,turn=0):
    # Evaluate a symmetric kernel on the satellite grid. Rotations change map alignment only.
    rot=1j**turn
    center=origin+base*rot
    pix=pixels(center)
    cx,cy=round(float(pix.real)),round(float(pix.imag))
    ys,xs=np.mgrid[cy-24:cy+25,cx-24:cx+25]
    z=(xs+1j*ys-pix)*10
    w=np.exp(-.5*(np.abs(z)/75)**2)*(np.abs(z)<=225)
    inside=(xs>=0)&(xs<260)&(ys>=0)&(ys<260)
    xs=xs.clip(0,259)
    ys=ys.clip(0,259)
    age=images['age'][ys,xs]
    valid=inside&(age>0)&(age<=max_age)
    coverage=w[valid].sum()/w.sum()
    if coverage<.70:
        return base,coverage
    def centroid(weights):
        shift=(z[valid]*weights).sum()/weights.sum()
        x,y=TRANSFORM.transform(center.real,center.imag)
        a,b=BACK.transform(x+shift.real,y-shift.imag)
        return complex(a,b)
    adj=centroid(w[valid]*np.exp(beta*images[field][ys[valid],xs[valid]]))-centroid(w[valid])
    return base+adj/rot,coverage


def predict(d):
    out,n=decode(d)
    layers=list(stack())
    maps={day:compose(layers,day) for day in np.unique(d['day'])}
    configs={'image':('single',{}),'combined':('history',{}),'weak':('history',{'beta':1}),
             'strong':('history',{'beta':4}),'yellow':('history',{'field':'ndyi'}),
             'recent15':('history',{'max_age':15}), 'distinct_image':('distinct',{}),
             'pub_all':('pub_history',{})}
    for q in [1,2,3]:
        configs[f'turn{q*90}']=('history',{'turn':q})
    cover={}
    for model,(ref,config) in configs.items():
        points,cov=zip(*(reweight(z,o,maps[day],**config) for z,o,day in zip(out[ref],d['origin'],d['day'])))
        out[model]=np.array(points)
        cover[model]=np.asarray(cov)
    assert set(out)==set(MODELS)
    return out,n,maps,cover


def stats(e):
    return dict(n=len(e),median=float(np.median(e)),mean=float(np.mean(e)),p90=float(np.quantile(e,.9)),
                within50=int(sum(e<=50)),within100=int(sum(e<=100)),within200=int(sum(e<=200)))


def summarise(d,out,cover):
    err={k:abs(z-d['truth']) for k,z in out.items()}
    stations=np.unique(d['site'])
    report={}
    for k in MODELS:
        e=err[k]
        per={s:stats(e[d['site']==s]) for s in stations}
        report[k]=dict(stats(e),macro=float(np.mean([v['mean'] for v in per.values()])),feeders=per)
        if k in cover:
            report[k]['eligible']=int(sum(cover[k]>=.70))
    def paired(mask):
        delta=err['combined'][mask]-err['history'][mask]
        return dict(n=len(delta),change_mean=float(delta.mean()),change_median=float(np.median(delta)),
                    better=int(sum(delta< -1e-6)),worse=int(sum(delta>1e-6)),
                    shift_median=float(np.median(abs(out['combined'][mask]-out['history'][mask]))))
    report['paired']=paired(np.ones(len(d['site']),bool))
    report['by_station']={s:paired(d['site']==s) for s in stations}
    report['by_day']={s:paired(d['day']==s) for s in np.unique(d['day'])}
    return report


def main():
    d=data()
    out,n,maps,cover=predict(d)
    report=summarise(d,out,cover)
    report['coverage']={}
    for day,a in maps.items():
        age=a['age'][30:230,30:230]
        report['coverage'][day]=dict(usable=float(np.mean(age>0)),age_median=float(np.median(age[age>0])),
                                     days=np.unique(age[age>0]).tolist())
    with (PUBLIC/'predictions.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['dance','date','hive','feeder','window','east','north','coverage']+
                   [f'{k}_{col}' for k in MODELS for col in ['east','north','miss']])
        for i,z in enumerate(d['truth']):
            vals=[z.real,z.imag,cover['combined'][i]]
            vals.extend(v for k in MODELS for v in (out[k][i].real,out[k][i].imag,abs(out[k][i]-z)))
            w.writerow([d['id'][i],d['day'][i],d['hive'][i],d['site'][i],n[i]]+[round(v,7) for v in vals])
    (HERE/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for k,m in report.items():
        if k in MODELS:
            print(k,*[round(m[x],2) for x in ('median','mean','p90','within50','within100','within200','macro')],m.get('eligible'))
    print(report['paired'])
    for k,v in report['by_station'].items():
        print(k,v['n'],round(v['change_mean'],2))
    print(report['coverage'])


if __name__=='__main__':
    main()
