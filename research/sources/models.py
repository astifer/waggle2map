"""Inference only. One batch = one hive. Inputs never include target metadata."""
from dataclasses import dataclass
import numpy as np
from scipy.cluster.hierarchy import linkage, cut_tree
from scipy.special import gammaln
from scipy.linalg import cho_factor, cho_solve
from scipy.ndimage import maximum_filter


@dataclass(frozen=True)
class Batch:
    xy: np.ndarray       # east, north in metres from one hive
    time: np.ndarray     # elapsed minutes
    bee: np.ndarray | None


def partitions(x,limit=8):
    """Data-dependent candidate partitions for the finite hierarchical model and EM seeds."""
    n = len(x)
    if n < 6:
        return [np.zeros(n, dtype=int)]
    tree = linkage(x,method='ward')
    return list(cut_tree(tree,n_clusters=np.arange(1,min(limit,n//3)+1)).T)


def gaussian_mixture(x, candidates):
    """Full covariance EM with a 20 m std floor and a Ward initialisation for each K."""
    best, answer = np.inf, None
    for labels in candidates:
        k = int(labels.max())+1
        resp = np.eye(k)[labels]
        prev = -np.inf
        for _ in range(60):
            count = resp.sum(0)
            if count.min()<1e-6:
                break
            means = (resp.T@x)/count[:,None]
            delta = x[:,None,:]-means
            cov = np.einsum('nk,nki,nkj->kij',resp,delta,delta)/count[:,None,None]
            ev,rot = np.linalg.eigh(cov)
            ev = np.maximum(ev,400.)
            dif = np.einsum('nki,kij->nkj',delta,rot)
            ll = np.log(count/len(x)) - .5*(np.log(ev).sum(1)+(dif**2/ev).sum(2))
            offset = ll.max(1,keepdims=True)
            prob = np.exp(ll-offset)
            total = prob.sum(1,keepdims=True)
            loglike = float(np.sum(offset+np.log(total)))
            if abs(loglike-prev)<1e-5:
                break
            resp = prob/total
            prev = loglike
        if count.min()<1e-6:
            continue
        bic = -2*loglike+(6*k-1)*np.log(len(x))
        if bic < best:
            answer,best = means,bic
    return answer


def hierarchy(batch,candidates):
    """Marginalise per-axis Gaussian effects. MAP among Ward cuts; posterior mean centres."""
    x = batch.xy
    n = len(x)
    # y_i = centre[z_i] + hive offset + bee offset + error_i
    # One batch contains one hive. Integrate out the offsets without fitting to labels.
    base = np.diag(45.**2+.20**2*(x*x).sum(1)) + 25.**2
    if batch.bee is not None:
        base += 35.**2*(batch.bee[:,None] == batch.bee[None,:])
    factor = cho_factor(base)
    precision_x = cho_solve(factor,x)
    best,answer = -np.inf,None
    for z in candidates:
        k = int(z.max())+1
        h = np.eye(k)[z]
        # Gaussian target centre prior N(0,600^2 I). Common likelihood terms cancel.
        power = h.T@cho_solve(factor,h)
        linear = h.T@precision_x
        mu = np.linalg.solve(power+np.eye(k)/600**2,linear)
        gain = .5*np.sum(mu*linear)-np.linalg.slogdet(np.eye(k)+600**2*power)[1]
        # Symmetric Dirichlet(1) on weights; k! equivalent label permutations.
        alloc = gammaln(k)-gammaln(n+k)+gammaln(1+h.sum(0)).sum()+gammaln(k+1)
        score = gain+alloc-(k-1)*np.log(2)
        if score > best:
            best,answer = score,mu
    return answer


def temporal(batch, gap=20):
    order = np.argsort(batch.time,kind='stable')
    breaks = np.flatnonzero(np.diff(batch.time[order])>gap)+1
    return np.array([g.mean(0) for g in np.split(batch.xy[order],breaks)])


def fusion(x):
    """Equal mass per observation. Use the local tangent/radial axes of its vector."""
    step = 10.
    lo = np.floor(x.min(0)/step).astype(int)-2
    hi = np.ceil(x.max(0)/step).astype(int)+3
    xx,yy = [np.arange(a,b)*step for a,b in zip(lo,hi)]
    density = np.zeros((len(xx),len(yy)))
    for (a,b) in x:
        r = np.hypot(a,b)
        co,si = (a/r,b/r) if r>0 else (1.,0.)
        sr,st = np.hypot(40,.20*r),np.hypot(30,.25*r)
        pad = 4*max(sr,st)
        ix = slice(*xx.searchsorted([a-pad,a+pad]))
        iy = slice(*yy.searchsorted([b-pad,b+pad]))
        dx,dy = xx[ix,None]-a, yy[None,iy]-b
        q = ((co*dx+si*dy)/sr)**2+((si*dx-co*dy)/st)**2
        density[ix,iy] += np.exp(-.5*q)/(sr*st)
    peaks = np.argwhere((density==maximum_filter(density,size=7)) & (density>=.15*density.max()))
    keep = []
    for i,j in sorted(peaks,key=lambda ij:-density[tuple(ij)]):
        p = np.array([xx[i],yy[j]])
        if all(np.linalg.norm(p-v)>=60 for v in keep):
            keep.append(p)
    return np.array(keep)


def infer(batch,limit=8):
    x = batch.xy
    cuts = partitions(x,limit)
    return {'one':x.mean(0,keepdims=True), 'bayes':hierarchy(batch,cuts),
            'gmm':gaussian_mixture(x,cuts),'time':temporal(batch),'fusion':fusion(x)}
