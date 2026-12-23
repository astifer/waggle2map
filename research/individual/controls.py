"""Post-hoc diagnostics and export. Independent of the evaluation pipeline."""
import json
import numpy as np

from analyze import HERE, context, fit, groups, heading, load, prior, vector, wrap, SHRINK


def shuffle_profiles(d, ctx, repeats=1000):
    rng = np.random.default_rng(727)
    real_and_shuffled = np.full((2, len(d['id']), repeats+1), np.nan)
    for (hive, site, day), test in groups(d['hive'], d['site'], d['day']):
        b0, b1 = fit(d, hive, site)
        radius = np.maximum(0, b0 + b1*d['t'])
        tr = prior(d, test[0], site)
        tags = sorted(set(d['bee'][tr]))
        bias = np.zeros((len(tags)+1, 2))
        for idx, tag in enumerate(tags):
            mask = tr & (d['bee'] == tag)
            bias[idx] = [wrap(d['angle'][mask] - heading(d['truth'][mask])).sum(),
                         (radius[mask] - abs(d['truth'][mask])).sum()]
            bias[idx] /= mask.sum()+SHRINK
        # Row zero is the actual assignment. Missing profiles always map to zero.
        order = np.tile(np.arange(len(tags)+1), (repeats+1, 1))
        order[1:, :-1] = rng.permuted(order[1:, :-1], axis=1)
        look = {tag: k for k, tag in enumerate(tags)}
        predictions = {}
        for j in np.unique(np.concatenate([ctx[0][i] for i in test])):
            a, r = bias[order[:, look.get(d['bee'][j], -1)]].T
            predictions[j] = vector(np.maximum(0, radius[j]-r), d['angle'][j]-a)
        for i in test:
            history = np.mean([predictions[j] for j in ctx[0][i]], axis=0)
            real_and_shuffled[0, i] = abs(predictions[i]-d['truth'][i])
            real_and_shuffled[1, i] = abs(history-d['truth'][i])
    result = {}
    for mode, values in zip(['personal', 'personal_history'], real_and_shuffled):
        score = np.median(values, axis=0)
        result[mode] = dict(actual=score[0], shuffled_median=np.median(score[1:]),
                            shuffled_interval=np.percentile(score[1:], [2.5, 97.5]).tolist(),
                            as_good=int(sum(score[1:] <= score[0])), draws=repeats)
    return result


def profiles(d, ctx):
    # Fit after all held-out evaluation. These are terminal profiles for future use.
    proxy = ctx[3]
    result = {}
    for (tag,), ix in groups(d['bee']):
        mask = ix[np.isfinite(proxy[ix, 0])]
        corrections = proxy[mask].sum(axis=0)/(len(mask)+SHRINK)
        result[tag] = dict(hive=d['hive'][ix[0]], n=len(mask), dances=len(ix),
                           subtract_degrees=corrections[0], subtract_seconds=corrections[1])
    return result


if __name__ == '__main__':
    data = load()
    ctx = context(data)
    for file, output in [('shuffle', shuffle_profiles(data, ctx)), ('profiles', profiles(data, ctx))]:
        (HERE/(file+'.json')).write_text(json.dumps(output, indent=2, allow_nan=False)+'\n')
