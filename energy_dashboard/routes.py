from collections.abc import Callable
from typing import Any

import pandas as pd
from flask import Blueprint, current_app, jsonify, render_template, request

from energy_dashboard.data import DashboardData
from energy_dashboard.services import (
    build_forecast,
    build_overview,
    build_patterns,
    filter_readings,
    parse_date_filters,
)


dashboard = Blueprint("dashboard", __name__)


def get_dashboard_data() -> DashboardData:
    return current_app.extensions["energy_dashboard"]


def get_filtered_readings() -> tuple[DashboardData, pd.DataFrame, str, str]:
    data = get_dashboard_data()
    start, end = parse_date_filters(request.args, data.readings)
    return data, filter_readings(data.readings, start, end), start, end


def render_page(
    template: str,
    page: str,
    builder: Callable[[DashboardData, pd.DataFrame], dict[str, Any]],
) -> str | tuple[str, int]:
    try:
        data, readings, start, end = get_filtered_readings()
    except ValueError as exc:
        data = get_dashboard_data()
        return render_template(
            "error.html",
            message=str(exc),
            page=page,
            start_date=data.readings["date"].min().date().isoformat(),
            end_date=data.readings["date"].max().date().isoformat(),
            source_min=data.readings["date"].min().date().isoformat(),
            source_max=data.readings["date"].max().date().isoformat(),
            chart_data={},
        ), 400
    return render_template(
        template,
        page=page,
        start_date=start,
        end_date=end,
        source_min=data.readings["date"].min().date().isoformat(),
        source_max=data.readings["date"].max().date().isoformat(),
        row_count=len(readings),
        chart_data=builder(data, readings),
        metadata=data.metadata,
    )


@dashboard.get("/")
def overview():
    return render_page(
        "overview.html",
        "overview",
        lambda _data, readings: build_overview(readings),
    )


@dashboard.get("/patterns")
def patterns():
    return render_page(
        "patterns.html",
        "patterns",
        lambda _data, readings: build_patterns(readings),
    )


@dashboard.get("/forecast")
def forecast():
    return render_page(
        "forecast.html",
        "forecast",
        build_forecast,
    )


@dashboard.get("/readings")
def readings():
    return render_page(
        "readings.html",
        "readings",
        lambda _data, _readings: {},
    )


@dashboard.get("/api/readings")
def readings_api():
    data = get_dashboard_data()
    try:
        start_date, end_date = parse_date_filters(request.args, data.readings)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    draw = request.args.get("draw", default="0")
    try:
        draw_number = max(0, int(draw))
    except ValueError:
        return jsonify(error="Invalid table draw value."), 400

    selected = filter_readings(data.readings, start_date, end_date)
    records_total = len(selected)
    search = request.args.get("search[value]", "").strip()
    columns = [
        "date",
        "Appliances",
        "predicted_Wh",
        "residual_Wh",
        "lights",
        "T_out",
        "is_anomaly",
    ]
    if search:
        matches = pd.Series(False, index=selected.index)
        for column in columns:
            matches |= selected[column].astype("string").str.contains(
                search, case=False, regex=False, na=False
            )
        selected = selected.loc[matches]
    records_filtered = len(selected)

    order_column = request.args.get("order[0][column]", default="0")
    try:
        order_index = int(order_column)
    except ValueError:
        order_index = 0
    if not 0 <= order_index < len(columns):
        order_index = 0
    ascending = request.args.get("order[0][dir]", "asc") != "desc"
    selected = selected.sort_values(columns[order_index], ascending=ascending, na_position="last")

    try:
        offset = max(0, int(request.args.get("start", "0")))
        requested_length = int(request.args.get("length", "25"))
    except ValueError:
        return jsonify(error="Invalid table pagination value."), 400
    length = min(max(requested_length, 1), 100)
    page_rows = selected.iloc[offset : offset + length]
    table_rows = [
        {
            "date": row.date.strftime("%Y-%m-%d %H:%M"),
            "Appliances": round(float(row.Appliances), 2),
            "predicted_Wh": _number_or_none(row.predicted_Wh),
            "residual_Wh": _number_or_none(row.residual_Wh),
            "lights": round(float(row.lights), 2),
            "T_out": round(float(row.T_out), 2),
            "is_anomaly": bool(row.is_anomaly),
        }
        for row in page_rows.itertuples()
    ]
    return jsonify(
        draw=draw_number,
        recordsTotal=records_total,
        recordsFiltered=records_filtered,
        data=table_rows,
    )


@dashboard.get("/health")
def health():
    data = get_dashboard_data()
    return jsonify(
        status="ok",
        rows=len(data.readings),
        data_start=data.readings["date"].min().isoformat(),
        data_end=data.readings["date"].max().isoformat(),
    )


@dashboard.app_errorhandler(404)
def not_found(_error):
    data = get_dashboard_data()
    return render_template(
        "error.html",
        message="That page could not be found.",
        page="",
        start_date=data.readings["date"].min().date().isoformat(),
        end_date=data.readings["date"].max().date().isoformat(),
        source_min=data.readings["date"].min().date().isoformat(),
        source_max=data.readings["date"].max().date().isoformat(),
        chart_data={},
    ), 404


def _number_or_none(value: Any) -> float | None:
    if pd.isna(value):
        return None
    return round(float(value), 2)
