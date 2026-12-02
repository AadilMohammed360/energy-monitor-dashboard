(() => {
  const dataNode = document.getElementById("chart-data");
  if (!dataNode || typeof Chart === "undefined") return;
  const data = JSON.parse(dataNode.textContent);

  Chart.defaults.font.family = '"DM Sans", "Segoe UI", sans-serif';
  Chart.defaults.font.size = 10;
  Chart.defaults.color = "#78878d";
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxWidth = 7;

  const makeChart = (id, config) => {
    const canvas = document.getElementById(id);
    if (canvas) new Chart(canvas, config);
  };
  const lineOptions = (unit) => ({
    responsive: true,
    maintainAspectRatio: false,
    interaction: { intersect: false, mode: "index" },
    plugins: {
      legend: { position: "bottom", labels: { padding: 15 } },
      tooltip: { callbacks: { label: (context) => `${context.dataset.label}: ${context.parsed.y.toFixed(2)} ${unit}` } },
    },
    scales: {
      x: { grid: { display: false }, ticks: { maxTicksLimit: 9, maxRotation: 0 } },
      y: { beginAtZero: true, grid: { color: "#edf1f0" }, title: { display: true, text: unit } },
    },
  });
  const tealLine = {
    borderColor: "#188b7b",
    backgroundColor: "rgba(24, 139, 123, 0.10)",
    borderWidth: 2,
    pointRadius: 0,
    pointHoverRadius: 3,
    tension: 0.25,
    fill: true,
  };

  if (document.body.dataset.page === "overview") {
    makeChart("dailyEnergyChart", {
      type: "line",
      data: { labels: data.daily_labels, datasets: [{ label: "Daily energy", data: data.daily_kwh, ...tealLine }] },
      options: lineOptions("kWh"),
    });
    makeChart("anomalyCountChart", {
      type: "bar",
      data: {
        labels: data.daily_labels,
        datasets: [{
          label: "Flagged readings",
          data: data.daily_anomaly_counts,
          backgroundColor: "rgba(200, 92, 84, 0.72)",
          borderRadius: 3,
          maxBarThickness: 15,
        }],
      },
      options: {
        ...lineOptions("readings"),
        scales: {
          ...lineOptions("readings").scales,
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#edf1f0" }, title: { display: true, text: "Flagged intervals" } },
        },
      },
    });
  }

  if (document.body.dataset.page === "patterns") {
    makeChart("hourChart", {
      type: "bar",
      data: {
        labels: data.hour_labels,
        datasets: [{ label: "Average use", data: data.hour_means, backgroundColor: "rgba(24, 139, 123, 0.76)", borderRadius: 4, maxBarThickness: 21 }],
      },
      options: { ...lineOptions("Wh / 10 min"), plugins: { ...lineOptions("Wh / 10 min").plugins, legend: { display: false } } },
    });
    makeChart("weekdayChart", {
      type: "bar",
      data: {
        labels: data.weekday_labels,
        datasets: [{ label: "Average use", data: data.weekday_means, backgroundColor: "rgba(83, 132, 190, 0.73)", borderRadius: 4, maxBarThickness: 34 }],
      },
      options: { ...lineOptions("Wh / 10 min"), plugins: { ...lineOptions("Wh / 10 min").plugins, legend: { display: false } } },
    });
    makeChart("temperatureChart", {
      type: "scatter",
      data: {
        datasets: [{
          label: "Daily average",
          data: data.temperature_points,
          backgroundColor: "rgba(24, 139, 123, 0.62)",
          pointRadius: 4,
          pointHoverRadius: 6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (context) => `${context.raw.day}: ${context.raw.x.toFixed(1)} °C, ${context.raw.y.toFixed(1)} Wh / 10 min`,
            },
          },
        },
        scales: {
          x: { title: { display: true, text: "Daily average outdoor temperature (°C)" }, grid: { color: "#edf1f0" } },
          y: { title: { display: true, text: "Daily average appliance use (Wh / 10 min)" }, grid: { color: "#edf1f0" } },
        },
      },
    });
  }

  if (document.body.dataset.page === "forecast") {
    makeChart("forecastChart", {
      type: "line",
      data: {
        labels: data.hourly_labels,
        datasets: [
          { label: "Observed", data: data.hourly_actual, borderColor: "#263d49", borderWidth: 1.5, pointRadius: 0, tension: 0.2 },
          { label: "Forecast", data: data.hourly_predicted, borderColor: "#188b7b", borderWidth: 1.7, pointRadius: 0, tension: 0.2 },
          { label: "Baseline", data: data.hourly_baseline, borderColor: "#d39343", borderWidth: 1.3, pointRadius: 0, tension: 0.2 },
        ],
      },
      options: lineOptions("Wh / 10 min"),
    });
    makeChart("residualChart", {
      type: "line",
      data: {
        labels: data.hourly_labels,
        datasets: [
          { label: "Hourly mean residual", data: data.hourly_residuals, borderColor: "#8061a9", borderWidth: 1.5, pointRadius: 0, tension: 0.15 },
          { label: "Zero", data: data.hourly_residuals.map(() => 0), borderColor: "#9ba6aa", borderDash: [4, 4], borderWidth: 1, pointRadius: 0 },
        ],
      },
      options: {
        ...lineOptions("Wh"),
        scales: {
          ...lineOptions("Wh").scales,
          y: { grid: { color: "#edf1f0" }, title: { display: true, text: "Residual (Wh)" } },
        },
      },
    });
  }
})();
