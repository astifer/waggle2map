"""Research 03. Fixed-range, site-clustered rotation tests and offline probability grids."""
import csv
import json
from datetime import date
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT.parents[1] / 'docs/research/field'
def read(prefix):
    with next((ROOT/'raw').glob(prefix+'*.csv')).open(encoding='latin1') as f:
        return list(csv.DictReader(f))
def day(row):
    return date(*(int(row['samp'+k]) for k in 'YMD'))
def coord(value):
    zone, hemi, e, n = value.split()
    assert hemi=='N' and zone in ('29','32')
    return complex(float(e),float(n))
sites = {r['siteNo']:r for r in read('01_')}
polys = {r['UniquePolyID']:coord(r['UTMCoordinatesOfCentroid']) for r in read('02_')}
dances=read('Table_VII_')
resources=read('Table_II_')
ROT = np.arange(360)*np.pi/180
def xy(z):
    return np.stack([z.real,z.imag],axis=-1)
def vec(a):
    return np.sin(a)+1j*np.cos(a)
def rho(counts,classes):
    x=rankdata(counts,axis=-1)
    x-=x.mean(axis=-1,keepdims=True)
    y=rankdata(classes)
    y-=y.mean()
    return (x*y).sum(axis=-1)/np.maximum(1e-12,np.linalg.norm(x,axis=-1)*np.linalg.norm(y))
def tail(scores):
    """Full product of up to three 360-angle site nulls, without Monte Carlo error."""
    v=np.array([0.])
    for s in scores[:-1]:
        v=(v[:,None]+s).ravel()
    cutoff=sum(s[0] for s in scores)-1e-10
    last=np.sort(scores[-1])
    return float((len(last)-np.searchsorted(last,cutoff-v)).sum()/(len(v)*len(last)))
def holm(p):
    order=np.argsort(p)
    vals=np.minimum(1,np.maximum.accumulate(np.asarray(p)[order]*np.arange(len(p),0,-1)))
    return vals[np.argsort(order)].tolist()
def writecsv(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def grid(z,seed):
    # 4096 samples per dance, normalized before clipping. Rows start at north.
    rng=np.random.default_rng(seed)
    d=np.abs(z)[:,None]
    az=np.angle(1j*np.conj(z))[:,None]
    sd=np.maximum(75,d*.25)
    r=rng.normal(d,sd,(len(z),4096))
    while (r<=0).any():
        idx=np.where(r<=0)
        r[idx]=rng.normal(d[idx[0],0],sd[idx[0],0])
    draws=vec(az+rng.normal(0,np.deg2rad(15),r.shape))*r
    edges=np.arange(-1500,1501,25)
    h=np.histogram2d(-draws.imag.ravel(),draws.real.ravel(),bins=edges)[0]/draws.size
    ax=edges[:-1]+12.5
    outside=ax[:,None]**2+ax**2>1500**2
    h[outside]=0
    # Keep raw bin probabilities in NPZ, smooth by one cell for display only.
    show=gaussian_filter(h,1.)
    show[outside]=0
    show*=h.sum()/show.sum()
    return h,show
def sessions(lag=7,radius=200,units='seconds',bounds=1500,fixyear=False,shift=0,
             degrees=False,centroids=False,abundant=3,save=False):
    obs=defaultdict(list)
    flowers=defaultdict(lambda:defaultdict(list))
    for row in dances:
        when=day(row)
        if when.year==2018 and fixyear:when=when.replace(year=2019)
        if when.year==2019:obs[row['siteNo'],when].append(row)
    for row in resources:
        if day(row).year==2019 and row['flowering']=='Y':
            flowers[row['siteNo']][day(row)].append(row)
    out=[]; maps=[]; arrays={}; by_dance=[]; by_point=[]
    for (key,when),rows in sorted(obs.items()):
        site=sites[key]; origin=coord(site['UTMCoordinates'])
        label=site['siteName']
        nearest=min(flowers[key],key=lambda d:(abs((d-when).days),d))
        dates=sorted(d for d in flowers[key] if abs((d-nearest).days)<=2 and abs((d-when).days)<=lag)
        if not dates:continue
        loc={}
        for dt in dates:
            for f in flowers[key][dt]:
                pos=(polys[f['polygonId']] if centroids else coord(f['UTMCoordinates']))-origin
                if 0<abs(pos)<=bounds:
                    loc[pos]=max(loc.get(pos,0),int(f['abundanceClass']))
        if not loc:continue
        p=np.array(list(loc)); cls=np.array(list(loc.values()))
        t,a=np.array([(float(r['waggleDuration']),float(r['waggleDirection'])) for r in rows]).T
        d=(t-.17)*1000/1.38
        if units=='km' or units=='mixed' and key=='6':d=t*1000
        if units=='virginia':d=884.317275*t-156.893537
        theta=(np.deg2rad(a) if degrees else a)+np.deg2rad(shift)
        ok=(d>0)&(d<=bounds)
        if not ok.any():continue
        z=d[ok]*vec(theta[ok])
        rotated=z[:,None]*vec(ROT)[None,:]/1j
        distances=cKDTree(xy(p)).query(xy(rotated))[0]
        gap=distances.mean(axis=0)
        hit=(distances<=radius).mean(axis=0)
        strong=p[cls>=abundant]
        heading=None
        if len(strong):
            unit=strong/np.abs(strong)
            chord=cKDTree(xy(unit)).query(xy(rotated/np.abs(rotated)))[0]
            heading=(chord<=2*np.sin(np.pi/16)).mean(axis=0)
        # The nearest source to the hive is available only after observation.
        closest=p[np.argmin(np.abs(p))]
        oracle=float(np.abs(z-closest).mean())
        counts=cKDTree(xy(rotated.ravel())).query_ball_point(xy(p),radius)
        counts=np.stack([np.bincount(np.asarray(v,dtype=int)%360,minlength=360) for v in counts],axis=1)
        rank=radial=proximity=None
        if len(p)>=3 and len(set(cls))>1:
            rank=rho(counts,cls)
            radial=float(rho(counts.mean(axis=0),cls))
            proximity=float(rho(-np.abs(p),cls))
        out.append(dict(site=label,date=when.isoformat(),surveys=','.join(map(str,dates)),
                        n=len(z),total=len(rows),flowers=len(p),high=len(strong),H1=gap,H2=heading,
                        H3=rank,within=hit,nearest=oracle,range_only=radial,near_rank=proximity))
        if not save:continue
        ident=label+'_'+str(when)
        for i,row in enumerate(rows):
            by_dance.append(dict(site=label,date=str(when),id=row['observationId'],raw=t[i],
                         bearing_deg=round(np.rad2deg(theta[i])%360,3),estimate_m=round(d[i],2),
                         in_range=int(ok[i]),nearest_m=round(float(np.min(abs(p-d[i]*vec(theta[i])))),2) if ok[i] else ''))
        for j,point in enumerate(p):
            by_point.append(dict(site=label,date=str(when),east_m=round(point.real,2),north_m=round(point.imag,2),
                                 abundance=int(cls[j]),count=int(counts[0,j]),distance_baseline=round(float(counts[:,j].mean()),4)))
        h,show=grid(z,int(when.strftime('%Y%m%d'))*10+int(key))
        arrays[ident]=h
        points=np.column_stack([xy(p),cls,counts[0]]).round(2)
        maps.append(dict(site=label,date=str(when),survey=list(map(str,dates)),n=len(z),total=len(rows),
                         mass=float(h.sum()),origin=site['UTMCoordinates'],points=points.tolist(),
                         dances=xy(z).round(2).tolist(),grid=np.round(show.ravel()*1e8).astype(int).tolist()))
    if save:
        writecsv(ROOT/'dances.csv',by_dance)
        writecsv(ROOT/'flowers.csv',by_point)
        np.savez_compressed(ROOT/'probability.npz',**arrays)
        (PUBLIC/'maps.js').write_text('const FIELD_MAPS='+json.dumps(maps,separators=(',',':'))+';\n')
    return out
def summarize(items):
    result={'dances':sum(r['n'] for r in items),'sessions':len(items)}
    for k in ['H1','H2','H3','within']:
        valid=[r for r in items if r[k] is not None]
        if not valid:continue
        scores=[]
        for name in sorted({r['site'] for r in valid}):
            scores.append(np.mean([r[k] for r in valid if r['site']==name],axis=0))
        mean=np.mean(scores,axis=0)
        rec=dict(n=sum(r['n'] for r in valid),days=len(valid),sites=len(scores),
                 actual=float(mean[0]),reference=float(mean.mean()),
                 p=tail([-s for s in scores] if k=='H1' else scores))
        for baseline in {'H1':['nearest'],'H3':['near_rank','range_only']}.get(k,[]):
            rec[baseline]=float(np.mean([np.mean([r[baseline] for r in valid if r['site']==s])
                                         for s in sorted({r['site'] for r in valid})]))
        result[k]=rec
    if all(k in result for k in ['H1','H2','H3']):
        for k,q in zip(['H1','H2','H3'],holm([result[k]['p'] for k in ['H1','H2','H3']])):
            result[k]['holm']=q
    return result
def main():
    base=sessions(save=True)
    table=[]
    for r in base:
        row={}
        for k,v in r.items():
            if k in ['H1','H2','H3','within']:
                row[k]=None if v is None else round(float(v[0]),5)
                row[k+'_null']=None if v is None else round(float(v.mean()),5)
            else:row[k]=v
        table.append(row)
    writecsv(PUBLIC/'sessions.csv',table)
    results={'primary':summarize(base)}
    for name in sorted({r['site'] for r in base}):
        results[name]=summarize([r for r in base if r['site']==name])
    results['Denmark']=summarize([r for r in base if r['site']!='Idanha-a-Nova'])
    for label,opts in [('3days',dict(lag=3)),('14days',dict(lag=14)),('2018as2019',dict(fixyear=True)),
                       ('100m',dict(radius=100)),('300m',dict(radius=300)),('km',dict(units='km')),
                       ('PTkm',dict(units='mixed')),('Virginia',dict(units='virginia')),
                       ('minus10',dict(shift=-10)),('plus10',dict(shift=10)),('degrees',dict(degrees=True)),
                       ('centroids',dict(centroids=True)),('class2plus',dict(abundant=2)),('1km',dict(bounds=1000))]:
        results[label]=summarize(sessions(**opts))
    (ROOT/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print(json.dumps(results['primary'],indent=2))
if __name__=='__main__':main()
