# WeatherCast ML 2.0

College machine learning project: historical weather backtesting and future weather forecasting using **Random Forest Regression**. This is an upgrade of the original WeatherCast ML project; the same feature engineering, three Random Forest regressors (120 trees each), Seattle data and base Python stack are retained.

## Quick start — Windows / VS Code PowerShell

1. Extract the ZIP into a new folder. Open the inner `weathercast_ml` folder in VS Code (the folder containing `app.py`). Stop the original application with Ctrl+C before starting v2 on the same port.
2. Python 3.12.10 is compatible with the intended setup. Check `py -3.12 --version`.
3. Run the following commands, one at a time:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Alternatively double-click `run_windows.bat`. Keep the terminal open. Visit http://127.0.0.1:8501. If port 8501 is already occupied, stop the old process or run `app.py --port 8502` and open http://127.0.0.1:8502.

The app automatically opens an **offline Seattle 2012 backtest** on startup. No internet connection is necessary after installing dependencies. Do not copy `.venv` between folders; create a new one. You can copy your existing `data/indore.csv` (or other city CSV) from the original folder to the new `data/` directory, then refresh it from the dashboard.

## Use the dashboard

| Control | Meaning |
|---|---|
| City | Seattle offline sample, Indore, Delhi, Mumbai or Bengaluru. First use of an Indian city without a saved CSV downloads history. |
| Mode | Past (backtest) or Future (forecast). |
| Duration | 1, 3 or 7 days. |
| Date reference | Calendar dates (today) or Latest available period. Seattle is restricted to the latter. |
| Generate prediction | Train / use cached results for current selections. |
| Update historical data & predict | Fetch newer archive data for selected Indian city and retrain. Requires internet. |
| Download CSV | Export selected dates, model lead, predictions, available actuals and persistence baseline. Missing actuals are blank. |

### Past weather (backtesting)

Select Indore → Past → 7 days → Calendar dates (today) → Update historical data & predict. Calendar backtesting means the seven complete days before today (not including today). Only dates before the requested period are used for training. The model produces the whole requested period from one origin, then joins actual values by date. If actuals are not available, the cells show a dash / Actual pending. MAE and RMSE use only matched dates, and the matched count is visible. If none are available, metrics show a dash, not zero. This is retrospective evaluation against the current archive, not a reconstruction of its exact publication state on each past day.

For a fully comparable backtest, select **Latest available period** and Generate prediction. This uses the last N complete observations as the held-out period. It is especially useful during a college demo. For Seattle's sample, the latest seven-day period is 2012-12-25 through 2012-12-31.

### Future weather (forecasting)

Select Indore → Future → 7 days → Calendar dates (today) → Update historical data & predict. This predicts tomorrow through seven days after today using India Standard Time. The displayed dates do not shift if the archive is delayed. Today is excluded as a target and as a potentially incomplete observation. If today is 2026-12-02 and the last record is 2026-11-25, the target dates are 2026-12-03 through 2026-12-09 (leads 8–14). The app trains a direct multi-output model covering all required leads and displays only the target dates. The maximum supported lead is 21 days; a longer gap produces a clear error, not misleading output. Select Latest available period to forecast immediately after the last observation instead, which may be historical rather than future relative to today. A cache can become stale: refresh before live demonstrations. The app refuses to extrapolate indefinitely.

### Historical data

The downloader uses Open-Meteo Historical Weather API, model ERA5, daily maximum/minimum temperature and precipitation, from 2020-01-01. It tries yesterday first, trims incomplete trailing rows, retries dates five and seven days earlier on failure, and validates the consecutive complete data before replacing the CSV atomically. ERA5 is reanalysis, not necessarily station observations. It has a publication delay (commonly several days); no external forecast is used to fill the gap. An unsuccessful refresh retains a valid local cache and displays a warning. If no cache exists, select Seattle or try again with internet. Source documentation: https://open-meteo.com/en/docs/historical-weather-api. See `data/SOURCES.md` for attribution and sample-data limitations.

Optional terminal commands:

```powershell
.\.venv\Scripts\python.exe fetch_data.py --city indore
.\.venv\Scripts\python.exe app.py --city indore
```

An existing custom file can be passed as `app.py --city indore --data data/indore.csv`. A refresh will update the selected path; keep a separate copy if you want to retain the original CSV.

## ML implementation

- Input: daily CSV (`date,temp_max,temp_min,precipitation`). At least 120 consecutive days are required before the prediction period. Invalid or missing internal rows are rejected.
- Features: five lags (0,1,2,3,6), two rolling means (3,7) for each of the three weather variables, and sine/cosine seasonal phase. Total: 23.
- Training: filter all rows to dates before the first requested target; then build input features and multi-horizon labels exclusively inside that prefix. Each model learns all leads directly (not iterative predictions). The horizon is dynamically selected up to 21 days. For each requested date, select the matching model output by the date difference from the last usable observation.
- Output: max/min °C and precipitation mm. Enforce max >= min, precipitation >= 0. Actual values are joined only after fitting. MAE/RMSE and persistence baseline are computed on the matched subset; no invented accuracy percentage. Feature importance shows model associations, not causation.
- `fit_forecast()` from v1 remains in `model.py` for chronological 80:20 holdout evaluation. Run `evaluate.py` for the broader held-out MAE, RMSE and R² report. The v2 dashboard instead emphasizes selected-period backtesting. Longer-horizon predictions are less reliable and historical reanalysis may be revised. Not a substitute for official weather forecasts.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluate.py
```

See `docs/TEST_RESULTS.md` for the actual test results and limitations. See `docs/TEACHER_DEMO.md` for a demonstration and viva guide.

## GitHub

If you want to preserve your original repository history, copy the v2 source files into your original project directory **without replacing `.git`, `.venv` or your saved city CSVs**. Back up original source first. Then from that repository:

```powershell
git status
git add .
git commit -m "Upgrade WeatherCast ML with backtesting and calendar forecasts"
git push
```

If you have not created a repository yet, create an empty GitHub repository named `weathercast-ml` (no generated README), then run in the new project folder:

```powershell
git init
git add .
git commit -m "WeatherCast ML v2: past and future predictions"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/weathercast-ml.git
git push -u origin main
```

Replace YOUR_USERNAME with your actual GitHub username. The `.gitignore` excludes virtual environments and Python caches. Keep source attribution when publishing datasets. GitHub stores source code; GitHub Pages cannot run this Python server. Use your laptop for the demo.
