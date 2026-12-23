"""Build the BeeMaps observation table and two reproducible permutation tests."""
import datetime as dt
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import median, mean
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "docs/data"
SEED = 2017
REPEATS = 9999


def extract(path):
    with ZipFile(path) as book:
        def xml(file):
            return ET.fromstring(book.read("xl/" + file + ".xml").decode().replace("xmlns=", "ns="))
        strings = ["".join(x.itertext()) for x in xml("sharedStrings")]
        assert xml("workbook").find("sheets")[0].get("name") == "2017"
        sheet = xml("worksheets/sheet1").find("sheetData")
        for row in sheet[1:]:
            values = {}
            for c in row:
                v = c.findtext("v")
                values[c.get("r").rstrip("0123456789")] = strings[int(v)] if c.get("t") == "s" else v
            day = dt.date(1899,12,30) + dt.timedelta(days=int(values["A"]))
            angle = float(values["Q"])
            sun = None if values["S"] == "NA" else float(values["S"])
            bearing = None if sun is None else (angle + sun) % 360
            if bearing is not None:
                assert abs(bearing - float(values["T"])) < 0.001
            yield dict(id=int(row.get("r")), site=values["B"], area=values["I"],
                       lat=float(values["C"]), lon=float(values["D"]), date=day.isoformat(),
                       seconds=float(values["O"]), angle=round(angle,5), sun=sun,
                       bearing=round(bearing,5) if bearing is not None else None,
                       pollen=int(values["U"]))


def by_site(rows):
    return {s:[r for r in rows if r["site"] == s] for s in sorted({r["site"] for r in rows})}


def landscape(groups):
    # Use milliseconds * 2 for exact comparisons, even with even-sized groups.
    sites = {s:dict(area=g[0]["area"], n=len(g),
                    duration=median(r["seconds"] for r in g)) for s,g in groups.items()}
    vals = [round(s["duration"]*2000) for s in sites.values()]
    rural = [v for v,s in zip(vals,sites.values()) if s["area"] == "Rural"]
    urban = [v for v,s in zip(vals,sites.values()) if s["area"] == "Urban"]
    assert len(urban) == len(rural) == 10
    delta = sum(rural) - sum(urban)
    total = sum(vals)
    extreme = sum(abs(2*sum(sub)-total) >= abs(delta)
                  for sub in itertools.combinations(vals,10))
    n = math.comb(len(vals),10)
    return dict(sites=sites, urban=mean(urban)/2000, rural=mean(rural)/2000,
                delta=delta/20000, extreme=extreme, draws=n, p=extreme/n)


def alignment(groups, monthly=False):
    """Mean pair cosine within site and date. Permute date labels within each site."""
    rng = np.random.default_rng(SEED)
    per_site = {}
    for s,g in groups.items():
        g = sorted([r for r in g if r["bearing"] is not None],key=lambda r:r["date"])
        sizes = np.array([len(list(items)) for _,items in itertools.groupby(g,lambda r:r["date"])])
        offsets = np.cumsum(sizes)-sizes
        vectors = np.exp(1j*np.deg2rad([r["bearing"] for r in g]))
        # |sum of unit vectors|^2 - n = sum of cosines over ordered distinct pairs.
        def scores(x):
            totals = np.add.reduceat(x,offsets,axis=-1)
            return (np.sum(np.abs(totals)**2,axis=-1)-len(g))/sum(sizes*(sizes-1))
        months = np.array([len(list(items)) for _,items in itertools.groupby(g,lambda r:r["date"][:7])])
        blocks = np.split(vectors,np.cumsum(months)[:-1]) if monthly else [vectors]
        null = np.empty(REPEATS)
        for start in range(0,REPEATS,500):
            batch = null[start:start+500]
            shuffles = np.concatenate([
                rng.permuted(np.broadcast_to(block,(len(batch),len(block))),axis=1)
                for block in blocks
            ],axis=1)
            batch[:] = scores(shuffles)
        per_site[s] = np.r_[scores(vectors),null]
    combined = np.mean(list(per_site.values()),axis=0)
    actual, null = combined[0],combined[1:]
    extreme = int(np.sum(null >= actual-1e-12))
    return dict(actual=float(actual), expected=float(null.mean()), seed=SEED, draws=REPEATS,
                extreme=extreme, p=(extreme+1)/(REPEATS+1),
                sites={s:[float(v[0]),float(v[1:].mean())] for s,v in per_site.items()})


def main():
    path = DATA/"source.xlsx"
    assert hashlib.md5(path.read_bytes()).hexdigest() == "d7420c55b84abc4f96310ef520ed4ccf"
    rows = list(extract(path))
    assert len(rows)==2827 and sum(r["bearing"] is not None for r in rows)==2824
    assert all(r["date"].startswith("2017") and r["seconds"] > 0 for r in rows)
    with (DATA/"observations.csv").open("w",newline="") as out:
        w = csv.DictWriter(out,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    groups = by_site(rows)
    results = dict(landscape=landscape(groups),alignment=alignment(groups),monthly=alignment(groups,monthly=True))
    (DATA/"results.json").write_text(json.dumps(results,indent=2)+"\n")
    (DATA/"study.js").write_text("const STUDY="+json.dumps(dict(rows=rows,**results),separators=(",",":"))+";\n")
    for result in results.values():
        print({k:v for k,v in result.items() if k!="sites"})

if __name__ == "__main__":
    main()
