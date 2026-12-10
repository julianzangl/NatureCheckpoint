// Sensor history chart (#53): Chart.js line chart fed by GET /api/stations/<id>/history.
"use strict";

(function () {
  const stationId = window.NC_STATION_ID;
  const status = document.getElementById("history-status");
  const buttons = document.querySelectorAll("#range button");
  let chart = null;

  function label(iso, hours) {
    const time = new Date(iso);
    const options = hours > 24
      ? { weekday: "short", hour: "2-digit", minute: "2-digit" }
      : { hour: "2-digit", minute: "2-digit" };
    return time.toLocaleString([], options);
  }

  function draw(data) {
    const labels = data.points.map((p) => label(p.time, data.hours));
    const series = (field) => data.points.map((p) => p[field]);
    const datasets = [
      { label: "Temperature (°C)", data: series("temperature"), borderColor: "#c62828", yAxisID: "y" },
      { label: "Humidity (%)", data: series("humidity"), borderColor: "#1565c0", yAxisID: "y" },
      { label: "Light (relative)", data: series("light"), borderColor: "#f9a825", yAxisID: "light" },
    ].map((d) => ({ ...d, backgroundColor: d.borderColor, pointRadius: 0, borderWidth: 2, spanGaps: false }));

    if (chart) chart.destroy();
    chart = new Chart(document.getElementById("chart"), {
      type: "line",
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { ticks: { maxTicksLimit: 8, autoSkip: true } },
          y: { position: "left", title: { display: true, text: "°C / %" } },
          light: { position: "right", min: 0, max: 1000, grid: { drawOnChartArea: false }, title: { display: true, text: "Light" } },
        },
      },
    });
  }

  async function load(hours) {
    buttons.forEach((b) => b.classList.toggle("outline", Number(b.dataset.hours) !== hours));
    status.textContent = "Loading…";
    try {
      const response = await fetch(`/api/stations/${encodeURIComponent(stationId)}/history?hours=${hours}`);
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      draw(data);
      status.textContent = data.points.length
        ? `Last ${hours} h, one point per ${data.bucket_minutes} min.`
        : `No readings in the last ${hours} h.`;
    } catch (error) {
      status.textContent = "Could not load the history. Please try again later.";
    }
  }

  buttons.forEach((b) => b.addEventListener("click", () => load(Number(b.dataset.hours))));
  load(24);
})();
