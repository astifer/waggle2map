# Is the calibration in `calc_dist()` applied in the intended direction?

[Reproduction script](audit.py) · [Feeder comparisons](../../docs/research/calibration/benchmark.csv) · [Site likelihoods](../../docs/research/calibration/likelihood.csv) · [Full audit in Russian](README.md)

The [v1.0.0 helper](https://github.com/joseph-palmer/wagglefit/blob/8036a7b3f50d969b5faec215c24e9c059a53bd95/R/utils.R#L33-L50) documents a duration in seconds and a distance in kilometres. Its [unit tests](https://github.com/joseph-palmer/wagglefit/blob/8036a7b3f50d969b5faec215c24e9c059a53bd95/tests/testthat/test-utils.R#L1-L11) expect 2.654 km for 1.8 s.

I checked the [Schürch et al. model object and prediction script](https://doi.org/10.7294/tnm4-9123). After restoring the distance scale from the Virginia data, the fixed effects give

```
duration_s = 0.16973856 + 1.37955611 * distance_km
```

A quick round trip illustrates the issue. One kilometre gives about 1.55 s. The current helper maps that back to 2.309 km. The algebraic inverse of the rounded line gives 1 km. The median of the distance weights in the authors’ simulation grid gives 1.075 km.

On [independent German feeder observations](https://doi.org/10.7717/peerj.11187) at nine distances, the inverse reduced absolute error for all 56 bees. Median absolute error fell from 1,323 m to 146 m. The simulation median scored 116 m. These are observations along one route and do not establish a universally optimal decoder.

**Scope.** In the [publication archive](https://zenodo.org/records/13736476), `fit_models_durations.Rmd` uses raw seconds for the site fits. Evaluating the stored parameters with those inputs recovered the same AIC winner at all 20 sites in [Palmer et al.](https://www.nature.com/articles/s42003-024-06987-9). This is a fixed-parameter check. The helper still matters for callers of `get_data()` and anyone mapping individual dances.

Could you confirm whether a different calibration was intended? If this is the Schürch line, a simple point estimate would be `(duration_s - 0.17) / 1.38`, with an explicit policy for short durations and a round-trip test. For spatial work, the [original prediction code](https://ndownloader.figshare.com/files/26604179) retains the uncertainty in distance. An inverse of the mean line is generally different from a conditional estimate of distance.
