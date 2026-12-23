"""Recompute the existing spatial test, with identical masks and two extra decoders."""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import verify as v


def main():
    report = json.loads((v.SAT / "report.json").read_text())
    with (HERE / "decoder.csv").open() as f:
        lookup = {float(r["sec"]): int(r["median_m"]) for r in csv.DictReader(f)}
    methods = {
        "wagglefit": lambda t: 170 + 1380 * t,
        "feeder": lambda t: (
            report["params"]["feeder"][0] + t * report["params"]["feeder"][1]
        ),
        "inverse": lambda t: (t - 0.17) * 1000 / 1.38,
        "simulation_median": lambda t: lookup[round(t, 2)],
    }
    values = {k: {} for k in methods}
    scores = {k: {} for k in methods}
    table = []
    for s in report["sites"]:
        name = s["site"]
        raw = np.load(v.RAW / "satellite" / (name + ".npz"))
        clear, yellow, _ = v.masks(
            np.stack([raw["scene_" + b] for b in v.BANDS]), raw["scene_SCL"]
        )
        edge = distance_transform_edt(clear) * 20
        target = v.distances(yellow)
        for k, decode in methods.items():
            pairs = []
            for obs in s["models"]["feeder"]:
                metres = decode(obs["seconds"])
                row = {
                    "site": name,
                    "id": obs["id"],
                    "model": k,
                    "distance_m": round(metres, 3),
                    "status": "range",
                }
                table.append(row)
                if not 0 <= metres <= 4500:
                    continue
                lon, lat, _ = v.WGS84.fwd(
                    np.full(360, s["lon"]),
                    np.full(360, s["lat"]),
                    obs["bearing"] + v.ANGLES,
                    np.full(360, float(metres)),
                )
                x, y = v.pixels(s, lon, lat)
                i, j = y.astype(int), x.astype(int)
                quality = edge[i, j]
                near = target[i, j]
                pairs.append((quality, near, metres))
                row["status"] = "masked"
                if quality[0] > 200:
                    hit = bool(near[0] <= 200)
                    scores[k][obs["id"]] = hit
                    row["status"] = "hit" if hit else "miss"
            values[k][name] = pairs
    results = {k: v.compare(values[k], 200) for k in methods}
    for k in ("feeder", "wagglefit"):
        assert results[k] == report["summary"][k][0]
    common = set.intersection(*(set(x) for x in scores.values()))
    matched = {k: sum(x[i] for i in common) for k, x in scores.items()}
    out = {"summary": results, "common_n": len(common), "common_hits": matched}
    (HERE / "satellite_check.json").write_text(json.dumps(out, indent=2) + "\n")
    with (HERE / "redecoded.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    print(out)


if __name__ == "__main__":
    main()
