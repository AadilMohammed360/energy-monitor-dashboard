import os
from pathlib import Path
from typing import Any

from flask import Flask

from energy_dashboard.data import load_dashboard_data
from energy_dashboard.routes import dashboard


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__)
    assets_root = Path(__file__).resolve().parent / "assets"

    app.config.from_mapping(
        ENERGY_DATA_PATH=os.environ.get(
            "ENERGY_DATA_PATH",
            str(assets_root / "data" / "energydata_complete.csv"),
        ),
        ENERGY_MODEL_PATH=os.environ.get(
            "ENERGY_MODEL_PATH",
            str(assets_root / "models" / "appliance_energy_forecaster.joblib"),
        ),
    )
    if test_config:
        app.config.update(test_config)

    app.extensions["energy_dashboard"] = load_dashboard_data(
        Path(app.config["ENERGY_DATA_PATH"]),
        Path(app.config["ENERGY_MODEL_PATH"]),
    )
    app.register_blueprint(dashboard)
    return app
