# Weather data provenance

## Bundled sample: Seattle, 2012

- Source: NOAA daily weather data as transformed by the Vega Datasets project. https://vega.github.io/vega-datasets/datasets/seattle_weather/
- Original file: https://raw.githubusercontent.com/vega/vega-datasets/main/data/seattle-weather.csv
- The bundled CSV contains the 366 dates in 2012 and the original daily maximum temperature, minimum temperature and precipitation values in °C and mm. The weather and wind columns are omitted. Values were transcribed from the published raw data because direct download was blocked in the preparation environment; the row count, consecutive dates and numeric constraints were validated, but the complete file was not independently compared byte-for-byte with the upstream data. For the authoritative full dataset, download the original CSV and retain the four required columns (the app automatically ignores the extras).
- Original source is US government NOAA weather data; see the Vega dataset page for license/provenance details. The sample is not live data and is not a synthetic dataset.

## Optional city download

Weather data by Open-Meteo.com (https://open-meteo.com/en/docs/historical-weather-api), available under Creative Commons Attribution 4.0 International: https://creativecommons.org/licenses/by/4.0/. The downloader uses the historical archive/reanalysis, requests daily maximum/minimum temperature and precipitation, renames columns and exports to CSV. The coordinates correspond to city centers. Reanalysis is a model-based reconstruction of past weather, not necessarily a measurement from a particular station. Open-Meteo's archive can be delayed; the app trains direct multi-horizon forecasts from the final usable date and selects the requested calendar targets (or dataset-relative dates). No future forecast API is used. Downloaded files are not bundled because network access was blocked during preparation. Retain this attribution if sharing the generated data.
