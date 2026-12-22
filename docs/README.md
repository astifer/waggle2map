# Working on waggle2map

Open [index.html](../index.html) for the overview or [demo.html](../demo.html) to guess a feeder location. The second tab, [Compare the fields](../demo.html#fields), shows the April and June images. Both modes work offline with the repository unpacked. Select RU in the header for Russian.

## Where things live

| Path | Contents |
| --- | --- |
| Root HTML files | Public entry points for GitHub Pages and local browsing. Keep these URLs stable. |
| `web/shared/` | Navigation, fonts, article styles and the interactive layouts shared by studies 04–06 |
| `web/demo/` | Feeder challenge and field comparison |
| `web/studies/` | Individual research page scripts and styles |
| `web/tools/` | Hive map and satellite viewer |
| `web/images/` | Illustrations and study covers |
| `research/` | Study code, results and reproduction notes by experiment |
| `scripts/` | Original analysis, satellite pipeline and site checks |
| `data/` and `figures/` | Shared datasets, satellite imagery and report figures |
| `docs/` | [Map guide](GUIDE_RU.md) and [satellite protocol](SATELLITE.md) in Russian |

The feeder challenge reads the same [observations and predictions](../research/landscape/view.js) as [Research 06](../research-06.html). The field comparison uses the [satellite report](../data/satellite/report.js). Update the corresponding study outputs when the underlying data changes.

## Adding a study

1. Put the analysis and its reproduction notes in a subdirectory of `research/`.
2. Add a root page named `research-NN.html`. Reuse the shared styles and keep page-specific files in `web/studies/`.
3. Add its English and Russian titles to [the menu](../web/shared/menu.js), add the study to the overview and update both README link lists in menu order.
4. From the repository root, run `python3 -B scripts/test_pages.py`. This checks the local links and demo inputs without installing packages. Open the page in both languages and try the mobile menu.

For the satellite analysis commands, see the [main README](../README.md#explore-the-evidence).
