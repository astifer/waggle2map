"""Check the direction of wagglefit's conversion using primary-source files.
Run from any directory. Only downloads public data if --download is supplied.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pymupdf
import rdata

HERE = Path(__file__).resolve().parent
SOURCES = {
    "predict.R": (
        "https://ndownloader.figshare.com/files/26604179",
        "56591beae2e32b65357ef73216637860441eff189f24e82d18d7bd5e5a4154cf",
    ),
    "boot.RData": (
        "https://ndownloader.figshare.com/files/26604203",
        "45e1996252c358073d422816a30ae6dd5c333573dec541195c32e0a6cb1d1f08",
    ),
    "germany.csv": (
        "https://pmc-oa-opendata.s3.amazonaws.com/PMC8029670.1/peerj-09-11187-s001.csv",
        "190ebfb41ed3aedb0921bf92927412a7d206790ff9ee2685485937fe82cac666",
    ),
    "wg.zip": (
        "https://zenodo.org/records/13736476/files/wagglefit-v1.0.0.zip?download=1",
        "63f94f6a2af689b150e85bfd5cdafb9ecc14b87fdba712f508a9a1b1243275ea",
    ),
    "palmer2.pdf": (
        "https://pmc-oa-opendata.s3.amazonaws.com/PMC11470012.1/42003_2024_6987_MOESM2_ESM.pdf",
        "ab0f3b3b1eb678fd15d07216f7c24783c00c7daf8de1c631de7c67728703385a",
    ),
    "calibration.csv": (
        "https://ndownloader.figshare.com/files/26604200",
        "d8ebd8dad67bc2ed205b900332e4de851a1f33dc5316e11c132aa759e9badf8d",
    ),
}


def inputs(cache, download):
    paths = {}
    for name, (url, digest) in SOURCES.items():
        p = cache / name
        if name == "calibration.csv" and not p.exists():
            local = HERE.parents[1] / "data" / name
            if (
                local.is_file()
                and hashlib.sha256(local.read_bytes()).hexdigest() == digest
            ):
                p = local
        if not p.exists() and download:
            cache.mkdir(parents=True, exist_ok=True)
            with urlopen(url, timeout=150) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Unexpected download: " + name)
            p.write_bytes(data)
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Check {p} or use --download in a fresh cache")
        paths[name] = p
    return paths


def from_r(paths):
    # Decode numeric fields only. Do not run R code in the serialized boot object.
    script = paths["predict.R"].read_text()
    assert "sim.distances <- seq(0, 15, 0.001)" in script
    assert "freq = colSums(rounded.sim.dances.threshold)" in script
    obj = rdata.parser.parse_file(paths["boot.RData"]).object.value[0].value
    conv = dict(rdata.conversion.DEFAULT_CLASS_MAP)
    conv["data.frame"] = lambda cols, attrs: pd.DataFrame(
        {k: np.asarray(v).ravel() for k, v in cols.items()}
    )
    frame, estimates, sim = [
        rdata.conversion.convert(obj[i], constructor_dict=conv) for i in (3, 9, 1)
    ]
    frame.columns = ["sec", "z", "bee", "sample"]
    assert len(frame) == 1893 and sim.shape == (1000, 15001)
    va = pd.read_csv(paths["calibration.csv"])
    subset = frame[frame["sample"] == "Virginia"]
    assert len(va) == len(subset) == 859
    np.testing.assert_allclose(subset.sec, va.MeanDuration, atol=1e-10)
    assert (subset.bee.to_numpy() == ("VA:" + va.BeeID).to_numpy()).all()
    # Use the compound key for marked bees. Follow scripts/verify.py.
    frame.loc[subset.index, "bee"] = ("VA:" + va.HiveID + "-" + va.BeeID).to_numpy()
    assert frame.loc[subset.index, "bee"].nunique() == 73
    scale, origin = np.polyfit(subset.z, va["true.distance"], 1)
    z = frame.z.to_numpy()
    metres = z * scale + origin
    np.testing.assert_allclose(
        metres[subset.index], va["true.distance"], rtol=0, atol=1e-8
    )
    frame["m"] = np.round(metres, 8)
    b0, b1 = estimates["beta"]
    intercept, slope = b0 - b1 * origin / scale, b1 * 1000 / scale
    means = np.mean(sim, axis=0)
    sim_slope, sim_intercept = np.polyfit(np.arange(15001) / 1000, means, 1)
    assert round(intercept, 2) == round(sim_intercept, 2) == 0.17
    assert round(slope, 2) == round(sim_slope, 2) == 1.38
    info = {
        "beta": [b0, b1],
        "scale_m": scale,
        "origin_m": origin,
        "seconds_intercept": intercept,
        "seconds_per_km": slope,
        "simulation_intercept": sim_intercept,
        "simulation_slope": sim_slope,
        "mean_at_1km": means[1000],
    }
    de = pd.read_csv(paths["germany.csv"], sep=";")
    assert len(de) == de["bee ID"].nunique() == 56
    germany = pd.DataFrame(
        {
            "sec": de.waggle_duration,
            "m": de.distance,
            "bee": "DE:" + de["bee ID"],
            "sample": "Germany",
        }
    )
    return pd.concat([frame.drop(columns="z"), germany], ignore_index=True), info, sim


def lookup(sim, durations):
    # predictDances.R lines 116-126: equal duration bins on the 0..15000 metre grid.
    # Report weighted distance quantiles instead of drawing another random sample.
    bins = np.rint(sim * 100).astype("int32")
    rows = []
    for t in sorted(set(np.rint(np.asarray(durations) * 100).astype(int))):
        count = (bins == t).sum(axis=0)
        cdf = count.cumsum()
        if not cdf[-1]:
            continue
        q = np.searchsorted(cdf, cdf[-1] * np.array([0.05, 0.5, 0.95]))
        rows.append([t / 100, int(cdf[-1]), *q])
    return pd.DataFrame(rows, columns=["sec", "count", "p05_m", "median_m", "p95_m"])


def clustered(y, groups):
    # Paired relative win rate, clustered by bee. No extrapolation to countries.
    _, idx = np.unique(groups, return_inverse=True)
    n = np.bincount(idx)
    wins = np.bincount(idx, weights=y)
    choice = np.random.default_rng(1401).integers(len(n), size=(10000, len(n)))
    return np.quantile(wins[choice].sum(axis=1) / n[choice].sum(axis=1), [0.025, 0.975])


def bench(frame, info, table, out, public):
    rows = []
    va = frame[frame["sample"] == "Virginia"]
    a, b = np.polyfit(va.m, va.sec, 1)
    dec = table.set_index("sec").median_m.to_dict()
    for site in ["Virginia", "Sussex2012", "Sussex2013", "Wenner", "Germany", "Sussex"]:
        g = frame[frame["sample"].str.startswith(site)]
        t, m = g.sec.to_numpy(), g.m.to_numpy()
        pred = (t - b) / a
        if site == "Virginia":
            for bee in g.bee.unique():
                mask = (g.bee == bee).to_numpy()
                av, bv = np.polyfit(m[~mask], t[~mask], 1)
                pred[mask] = (t[mask] - bv) / av
        models = {
            "wagglefit": 1000 * (0.17 + 1.38 * t),
            "swap_only": 1000 * (1.38 + 0.17 * t),
            "inverse": 1000 * (t - 0.17) / 1.38,
            "inverse_exact": 1000
            * (t - info["seconds_intercept"])
            / info["seconds_per_km"],
            "simulation_median": np.array([dec[x] for x in np.rint(t * 100) / 100]),
            "virginia": pred,
        }
        err0 = abs(models["wagglefit"] - m)
        for model, v in models.items():
            err = abs(v - m)
            lo, hi = clustered(err < err0, g.bee.to_numpy())
            rows.append(
                {
                    "sample": site,
                    "model": model,
                    "n": len(g),
                    "bees": g.bee.nunique(),
                    "min_m": m.min(),
                    "max_m": m.max(),
                    "median_abs_m": np.median(err),
                    "mean_abs_m": err.mean(),
                    "signed_median_m": np.median(v - m),
                    "within100_pct": 100 * np.mean(err <= 100),
                    "negative": int((v < 0).sum()),
                    "median_abs_nonnegative_m": np.median(abs(v.clip(min=0) - m)),
                    "wins_vs_code": int((err < err0).sum()),
                    "win_ci_lo": lo,
                    "win_ci_hi": hi,
                }
            )
    df = pd.DataFrame(rows)
    # Check each German feeder distance separately, keeping all parameters fixed.
    de = frame[frame["sample"] == "Germany"]
    by_distance = []
    for d, g in de.groupby("m"):
        t = g.sec.to_numpy()
        by_distance.append(
            {
                "distance_m": d,
                "n": len(t),
                "mean_seconds": t.mean(),
                "code_median_abs_m": np.median(abs(170 + 1380 * t - d)),
                "inverse_median_abs_m": np.median(abs(1000 * (t - 0.17) / 1.38 - d)),
                "simulation_median_abs_m": np.median(
                    abs(np.array([dec[x] for x in np.rint(t * 100) / 100]) - d)
                ),
            }
        )
    by_distance = pd.DataFrame(by_distance)
    assert (
        len(by_distance) == 9
        and (by_distance.code_median_abs_m > by_distance.inverse_median_abs_m).all()
    )
    by_distance.to_csv(
        out / "germany_by_distance.csv", index=False, float_format="%.6f"
    )
    df.to_csv(public / "benchmark.csv", index=False, float_format="%.8f")
    print(
        df.pivot(index="sample", columns="model", values="median_abs_m")
        .round(1)
        .to_string()
    )


def ll(row, x):
    # Same operation order as the C++ densities. Use -inf for negligible density.
    from math import erf, exp, log, pi, sqrt

    p, bs, br, a, b = [
        float(row[k]) if row[k] != "NA" else 0 for k in ("p", "bs", "br", "as", "ar")
    ]
    m = min(x)

    def scout(t):
        return a * (
            bs
            * exp(-bs * a * (t - m))
            * max(0, 1 - a * t)
            / ((1 - a * m) - (1 / bs) * (1 - exp(-bs * (1 - a * m))))
        )

    def recruit(t):
        return (
            max(0, 1 - b * t)
            * 2
            * pi
            * b**2
            * br
            * t
            * exp(-pi * br * (b * t) ** 2)
            / (
                (1 - b * m) * exp(-pi * br * (b * m) ** 2)
                + (erf(b * sqrt(pi * br) * m) - erf(sqrt(pi * br))) / (2 * sqrt(br))
            )
        )

    total = 0
    for t in x:
        f = (
            scout(t)
            if row["model"] == "individual"
            else p * scout(t) + (1 - p) * recruit(t)
        )
        if f < 1e-99:
            return float("-inf")
        total += log(f)
    return total


def archive(paths, public):
    with ZipFile(paths["wg.zip"]) as z:
        name = next(n for n in z.namelist() if n.endswith("/inst/publication.tar.gz"))
        plain = z.read(name)
        code = z.read(name.split("inst/")[0] + "R/utils.R").decode()
        assert "return(intercept + (slope * duration))" in code
        tests = z.read(name.split("inst/")[0] + "tests/testthat/test-utils.R").decode()
        assert "expect_equal(calc_dist(1.8), 2.654)" in tests
        assert "intercept <- 0.17" in code and "slope <- 1.38" in code
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:gz") as tar:

        def read(name):
            return tar.extractfile("publication/" + name).read().decode()

        notebook = read("Code/fit_models_durations.Rmd")
        assert "rename(foraging_distance = duration.seconds)" in notebook
        assert "filter(foraging_distance < 6)" in notebook
        fits = list(csv.DictReader(io.StringIO(read("Results/modelfits_allsites.csv"))))
        obs = pd.read_csv(io.StringIO(read("Data/FullHBForagingData.csv")))
    with pymupdf.open(paths["palmer2.pdf"]) as doc:
        text = "\n".join(page.get_text() for page in doc)
    published = re.findall(
        r"\n([A-Z]{3})\n(?:urban|agri-rural)\n(\d+)\n(collective|individual)\n(-[\d.]+)\n([\d.]+)",
        text,
    )
    assert len(published) == len(fits) == 40
    site_rows = obs[obs.Year == 2017].copy()
    assert len(site_rows) == 2827
    np.testing.assert_allclose(
        site_rows.ForagingDistance_km, 1.17 + 1.38 * site_rows["duration.seconds"]
    )
    result = []
    for r, (site, n, model, like, aic) in zip(fits, published):
        assert r["site"] == site and model == r["model"]
        x = site_rows[site_rows.site == site]["duration.seconds"].to_numpy()
        if site == "SOM":
            x = x[x < 6]
        x = list(map(float, x))
        y = float(r["loglikelihood"])
        assert (
            abs(y - float(like)) <= 0.00501
            and abs(float(r["AIC"]) - float(aic)) <= 0.00501
        )
        rll = ll(r, x)
        result.append(
            {
                "site": site,
                "model": model,
                "n_input": len(x),
                "n_in_paper": int(n),
                "paper_ll": float(like),
                "paper_aic": float(aic),
                "saved_ll": y,
                "duration_ll": rll,
                "abs_diff": abs(rll - y),
                "duration_aic": 2 * int(r["k"]) - 2 * rll,
                "calc_dist_ll": ll(r, [0.17 + 1.38 * t for t in x]),
                "archived_km_ll": ll(r, [1.17 + 1.38 * t for t in x]),
            }
        )
    df = pd.DataFrame(result)
    for key in ["duration_aic", "paper_aic"]:
        df[key + "_winner"] = df[key] == df.groupby("site")[key].transform("min")
    assert (df.duration_aic_winner == df.paper_aic_winner).all()
    assert df.n_input.sum() == 2 * 2826
    assert len(df[(df.model == "collective") & df.duration_aic_winner]) == 16
    assert df.abs_diff.max() < 0.04
    assert ((df.calc_dist_ll - df.saved_ll).abs() > 1).all()
    df.to_csv(public / "likelihood.csv", index=False, float_format="%.10f")
    print(
        "n differences",
        df.loc[df.n_input != df.n_in_paper, ["site", "n_input", "n_in_paper"]],
    )
    print("N within 1e-5:", (df.abs_diff < 1e-5).sum(), "max error", df.abs_diff.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=HERE / "cache")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--out", type=Path, default=HERE)
    args = ap.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    paths = inputs(args.cache, args.download)
    public = HERE.parents[1] / "docs/research/calibration" if out == HERE else out
    archive(paths, public)
    frame, info, sim = from_r(paths)
    print(info)
    (out / "coefficients.json").write_text(json.dumps(info, indent=2) + "\n")
    t = frame.sec.to_list() + [0.17, 0.5, 1.0, 1.55, 1.8, 2.0]
    observations = HERE.parents[1] / "docs/data/observations.csv"
    if observations.exists():
        t += pd.read_csv(observations).seconds.to_list()
    lookup_table = lookup(sim, t)
    lookup_table.to_csv(out / "decoder.csv", index=False)
    bench(frame, info, lookup_table, out, public)


if __name__ == "__main__":
    main()
