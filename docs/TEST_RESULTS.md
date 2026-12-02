# Verification report — WeatherCast ML v2

## Executed automated tests
Command: `python -m unittest discover -s tests -v`

Result: **15 tests passed** (16.432 seconds in the preparation environment). Python 3.13.5, pandas 2.2.3, NumPy 2.3.5, scikit-learn 1.8.0 on Linux.

- Original data integrity, invalid date gaps, future feature independence, seven-day predictions / chronological evaluation, and HTTP routes (5 tests).
- All durations (1, 3, 7 days) in both modes; exact future dates despite a six-day missing archive gap; partial past actuals and MAE; target-value leakage test; stale cache rejection; exclusion of current-day data; trailing incomplete archive rows; archive retries; four city selections with simulated downloads and cache fallback; HTTP config/options/error handling (10 tests).

## Browser checks
Chromium: rendered original bundled sample, seven-row backtest, one-day future mode, city switching, calendar dates with an archive gap, missing-actual warning, CSV download (header + 7 rows) and no JavaScript errors. Browser policy blocked direct navigation to the local server, so a test bridge passed actual Python HTTP server responses into the page. The four-city network/download cases used the original dataset as an explicit test fixture, never shipped as city data. The offline preview depicts the Seattle sample, with a simulated test reference date of January 7, 2013.

## Limitations
- Live Open-Meteo requests could not be tested: DNS resolution for archive-api.open-meteo.com failed in the preparation environment. Archive parsing, fallback dates and cache behavior were tested with fixtures. First-time Indian city download and refresh need internet on the user's device.
- Windows execution and Python 3.12 dependency installation were not directly tested here. The requirements and commands target Python 3.12. Test on your Windows machine before the college demonstration.
- Original bundled Seattle data was transcribed from published NOAA/Vega data in v1; its numeric validity and consecutive dates are tested, but no independent byte-for-byte upstream comparison was possible.
- Forecast accuracy is not guaranteed. The 21-day ceiling is an engineering guardrail, not a claim of useful accuracy at that lead. Backtests are retrospective, not historical as-issued simulations. Reported metrics reflect matched target dates only.

## Additional check
`python evaluate.py` ran successfully on the bundled dataset and produced the original chronological rolling 80:20 evaluation. This is separate from the selected-period backtest shown by the v2 dashboard.
