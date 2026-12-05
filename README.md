# Energy Use & Anomaly Monitor

A Flask dashboard prototype for exploring the UCI Appliances Energy Prediction data. It does not retrain the model or present historical data as a live feed. The fitted model and CSV are included under `energy_dashboard/assets/` so the app can be deployed as a self-contained repository.

## Live deployment

[Open the Energy Use & Anomaly Monitor](https://energy-monitor-dashboard.onrender.com/).

The app runs on a free tier and may take about a minute to load when waking up after inactivity.

## What the prototype includes

- **Overview:** date-filtered total energy (kWh), average and peak 10-minute readings, flagged-reading count, and daily charts.
- **Usage patterns:** average use by hour and weekday, plus daily average use versus daily outdoor temperature.
- **Forecast review:** held-out test-period forecast metrics, observed-versus-predicted chart, hourly residuals, and unusually large forecast errors.
- **Readings explorer:** searchable, sortable, server-paginated DataTable using the same date range as the dashboard.
- **Health endpoint:** `/health` reports whether the local data and model loaded.

The model was trained offline in the notebook. The app loads the trusted local `.joblib` artifact once when it starts and scores only the chronological test dates recorded in the artifact metadata. A flagged reading is an unusually large forecast error, not a diagnosis of equipment failure.

Chart.js, DataTables, jQuery, and fonts load from CDNs, so the browser needs internet access to display charts and the interactive table.

The included dataset is from the [UCI Appliances Energy Prediction dataset](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction). Preserve the dataset citation and follow its terms if you publish this repository.

## Run locally

The existing notebook environment can still be used for local development; virtual environments should not be copied because their interpreter paths are environment-specific.

From PowerShell:

```powershell
Set-Location C:\Users\%username%\Documents\DjangoProjects\energy-monitor-dashboard
..\notebooks\.venv\Scripts\python.exe app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Stop the development server with `Ctrl+C`.

To turn on Flask's local development reloader/debugger for your own development session:

```powershell
$env:FLASK_DEBUG = "1"
..\notebooks\.venv\Scripts\python.exe app.py
```

The app's local dependencies are pinned in `requirements.txt`. To recreate the environment in a new virtual environment, run `python -m pip install -r requirements.txt` from this folder. In the existing notebook environment, install any missing app dependencies with:

```powershell
..\notebooks\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Data and model locations

By default, the app reads the bundled files:

- `energy_dashboard\assets\data\energydata_complete.csv`
- `energy_dashboard\assets\models\appliance_energy_forecaster.joblib`

Override either path with `ENERGY_DATA_PATH` or `ENERGY_MODEL_PATH` environment variables. The original notebook remains the source for training and evaluation; the copies in `assets` are the files the deployed app uses.

The app validates required fields, unique timestamps, and regular 10-minute intervals at startup. Startup errors identify the missing file or invalid data rather than rendering a partial dashboard.

## Run tests

```powershell
..\notebooks\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Metric definitions and limitations

- Each source row represents an observed appliance-energy value in **Wh per 10-minute interval**.
- Total kWh is the sum of the selected observed readings divided by 1,000. It is not instantaneous power.
- The displayed average and peak are calculated from observed readings in the selected date range.
- The forecast is a one-step-ahead estimate. The model was selected using validation MAE and evaluated on a later chronological holdout period.
- The anomaly cutoff is the 99th percentile of absolute validation-period forecast errors (about 293.94 Wh). Flags are generated only for the test-period rows.
- This is historical data from one building over about 4.5 months, not a live building-management system or a general model for other buildings.

The `.joblib` file is a Python pickle-based artifact. Load only the artifact produced and controlled by this project; do not load untrusted model files.

## Deploy on Render

The app is configured to run as a Render Web Service from this repository:

1. Push this project folder to a GitHub repository. The bundled CSV and model must be included in the repository.
2. In Render, create a **New + > Web Service** and connect that GitHub repository. Use the repository root as the service's root directory.
3. Use these commands:
   - **Build Command:** `pip install -r requirements-render.txt`
   - **Start Command:** `gunicorn app:app`
4. Deploy. The `.python-version` file selects Python 3.11.9. No data/model environment variables or persistent disk are needed for the bundled, read-only files.

Render runs the production server with Gunicorn; `app.py`'s built-in Flask server is only for local development. The service loads the CSV and model into memory at startup.

## Architecture

```text
energy-monitor-dashboard/
├── app.py
├── .python-version
├── requirements-render.txt
├── energy_dashboard/
│   ├── data.py                 # CSV checks, feature construction, model scoring
│   ├── routes.py               # Flask pages and the server-side table endpoint
│   ├── services.py             # Date filters and dashboard aggregations
│   ├── assets/
│   │   ├── data/
│   │   │   └── energydata_complete.csv
│   │   └── models/
│   │       └── appliance_energy_forecaster.joblib
│   ├── templates/
│   └── static/
├── tests/
├── requirements.txt
├── requirements-render.txt
└── README.md
```
