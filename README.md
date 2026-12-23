<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/figures/cover.png">
  <img src="docs/figures/cover-en.gif" alt="waggle2map — Can we find flowers by watching honeybees dance?" width="100%">
</picture>

On April 18, 2017, honeybees at a hive in southeast England performed five recorded dances. Four pointed toward a strip of farmland about a kilometre south of the hive. The next day, a satellite passed overhead.

**All four locations fell within 60 metres of yellow vegetation visible from space.** Cloud cover and other image gaps left too little of the area around the fifth location to score it.

![The same four estimated destinations over Sentinel-2 imagery from April 19 and June 18, 2017.](docs/figures/map.png)

*The orange dots mark locations decoded from the April dances. The lines show bearings from hive BEL. The June image shows the same coordinates two months later. Contains modified Copernicus Sentinel data (2017).*

## Would a random direction work just as well?

A honeybee's waggle dance carries two clues. The angle of a waggle run indicates a direction relative to the sun. Its duration gives an estimate of distance. **waggle2map** turns those clues into coordinates and checks what a satellite saw nearby.

We started with [2,827 dances from 20 hives](https://zenodo.org/records/13736476). For this first test, we focused on 452 spring dances from rural hives, where large flowering fields might be visible. We found suitable Sentinel-2 images within five days of 125 dances. After filtering out clouds, shadows and missing pixels around each estimated destination, 74 remained.

We counted a match when a destination landed within 200 metres of a patch of yellow vegetation. Then we rotated each hive’s entire set of directions together, keeping the distances and the angles between dances intact.

![Six of 74 dances matched, compared with 2.4% expected under random directions. Without BEL, two of 70 matched, compared with 0.6% expected.](docs/figures/rates.png)

**Six of 74 dances matched.** Random directions yielded an average of 1.76 matches. All six came from just two hives on two days. After removing BEL, the remaining two matches were consistent with chance (one-sided rotation test, *p* = 0.182, up from 0.041).

## A few seconds can move a field

The first version of our map used a published software package to convert seconds into kilometres. We checked that conversion against [859 dances for feeders at known distances](https://doi.org/10.7294/tnm4-9123) in Virginia. The median absolute error was 568 metres.

We fitted a new line to the feeder data. Holding out one bee at a time reduced the median error to 63 metres. Changing the conversion also changed which estimates fell under clouds.

| Distance model | Matches in England | Expected by chance |
| --- | ---: | ---: |
| [Original conversion](https://github.com/joseph-palmer/wagglefit/blob/v1.0.0/R/utils.R) | 2 of 68 | 1.00 |
| Fitted to the Virginia feeders | 6 of 74 | 1.76 |

The farthest feeder was 622 metres away. **Five of our six matches were beyond that range.** We still need to measure how well the conversion works on longer trips in England.

**Why was the original error so large?** The [wagglefit function](https://github.com/joseph-palmer/wagglefit/blob/v1.0.0/R/utils.R#L33-L50) appears to apply a seconds-per-kilometre calibration in the wrong direction. On [independent German feeder data](https://doi.org/10.7717/peerj.11187), inverting the line reduced the median absolute error from 1,323 m to 146 m. Our Virginia fit scored 200 m. The published site-level model selection used durations in seconds. [See the code and evidence](research/calibration/NOTE_EN.md).

## What would convince us?

Satellite colour can help identify [mass flowering in crops such as oilseed rape](https://doi.org/10.1016/j.rse.2020.111660). A yellow patch alone cannot tell us which plant was flowering or whether a bee visited it. Many smaller food sources disappear inside a single 20-metre pixel.

In [Research 03](research/field/README.md), we matched 657 dances in Denmark and Portugal to field surveys. With equal weights for sites and for days within each site, 16.9% of estimated destinations were within 200 m of a flower record versus 16.4% under random rotations. None of three tests showed a clear advantage.

In [Research 04](research/targets/README.md), we tested predictions against known feeder coordinates. Across 859 dances in Virginia, the median miss was 87 m. A nonlinear model saved just 1.4 m. We tested 2,403 individual waggle runs in Germany separately.

In [Research 05](research/sources/README.md), we mixed Virginia dances and withheld both the number and locations of feeders. The best of four methods recovered the full map in 13 of 180 multi-target mixtures with a tolerance of 100 m per target.

In [Research 06](research/landscape/README.md), hive history cut the median miss from 91.5 to 76.7 m. Adding Sentinel-2 greenness brought it to 78.1 m. We measured errors against syrup feeders. Visits to individual flowers remain unverified.

In [Research 07](research/individual/README.md), we tracked 73 marked bees. Adding individual profiles learned from dances to hive history reduced the median miss from 76.7 to 75.8 m. With known feeders from earlier days, we got 72.1 m for personal profiles and 71.1 m for a shared hive correction.

## Explore the evidence

To work offline, download and extract the repository. Try **[docs/demo.html](docs/demo.html)** to guess the feeder location from a dance. Open **[docs/satellite.html](docs/satellite.html)** in a browser to compare April and June, turn off the colour mask, or switch distance models. Open **[docs/map.html](docs/map.html)** to explore all 20 hives.

[Map guide (Russian)](docs/GUIDE_RU.md) · [Study protocol (Russian)](docs/SATELLITE.md) · [Dance-level results](docs/data/satellite/matches.csv) · [Scene selection](docs/data/satellite/scenes.json) · [Analysis code](scripts/verify.py)

To reproduce the satellite analysis from the included image windows, run the following commands with [uv](https://docs.astral.sh/uv/).

```sh
uv run --python 3.13 --with-requirements scripts/requirements.txt python scripts/verify.py
uv run --python 3.13 --with-requirements scripts/requirements.txt python scripts/test_satellite.py
```

### Data and credits

Dance observations from [Samuelson et al.](https://doi.org/10.1111/1365-2664.14011), distributed with [Palmer’s wagglefit archive](https://doi.org/10.5281/zenodo.13736476). Feeder data from [Schürch et al.](https://doi.org/10.7294/tnm4-9123). [Sentinel-2 L2A imagery](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) via Microsoft Planetary Computer.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via [OpenFreeMap](https://openfreemap.org/) and [OpenMapTiles](https://openmaptiles.org/).

## Links

- [Русская версия](README_RU.md)
- [Repository layout and local checks](docs/README.md)
- [Project overview](https://astifer.github.io/waggle2map/)
- [Guess the feeder and compare satellite images](https://astifer.github.io/waggle2map/demo.html)
- [Finding flowering fields from honeybee dances](https://astifer.github.io/waggle2map/research-01.html)
- [Checking the wagglefit distance calibration](https://astifer.github.io/waggle2map/research-02.html)
- [Dances and flower surveys in Denmark and Portugal · 13 maps](https://astifer.github.io/waggle2map/research-03.html)
- [Error in metres · 13 feeder positions](https://astifer.github.io/waggle2map/research-04.html)
- [Counting and locating hidden feeders](https://astifer.github.io/waggle2map/research-05.html)
- [Dances, hive history and Sentinel-2](https://astifer.github.io/waggle2map/research-06.html)
- [Individual bee profiles](https://astifer.github.io/waggle2map/research-07.html)
- [Data and methods](https://astifer.github.io/waggle2map/methods.html)
- [Dance observations (CSV)](docs/data/observations.csv)
- [Map of 20 hives (Russian)](https://astifer.github.io/waggle2map/map.html)
- [Satellite viewer for 8 sites (Russian)](https://astifer.github.io/waggle2map/satellite.html)
