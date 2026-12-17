// Chart.js rendering from the backend's neutral chart spec.
// Colours come from CSS variables so charts follow the light/dark theme.

import { axisLabel, fmt } from "./util.js";

const live = new Map(); // canvas -> { chart, spec, opts }

function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function theme() {
  return {
    text: css("--ink"), muted: css("--ink-3"), soft: css("--ink-2"), neutral: css("--neutral"), line: css("--line"), panel: css("--surface"),
    series: ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5"].map(css),
    font: css("--font") || "system-ui",
  };
}

function alpha(color, a) {
  if (color.startsWith("#")) {
    const n = color.length === 4 ? color.slice(1).split("").map((c) => c + c).join("") : color.slice(1, 7);
    const v = parseInt(n, 16);
    return `rgba(${(v >> 16) & 255}, ${(v >> 8) & 255}, ${v & 255}, ${a})`;
  }
  return color;
}

function axis(t, unit, extra = {}) {
  return {
    grid: { color: t.line, drawTicks: false },
    border: { display: false },
    ticks: {
      color: t.muted, padding: 8, font: { family: t.font, size: 12 },
      callback: (value) => (typeof value === "number" ? axisLabel(value, unit) : value),
    },
    ...extra,
  };
}

function baseOptions(t, compact, count = 0) {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // First draw only: bars and points arrive one after another (about 0.6 s across the chart), then updates are immediate.
  const stepMs = count > 1 ? Math.min(55, 600 / count) : 0;
  let drawn = false;
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: {
      duration: reduced ? 0 : 750, easing: "easeOutQuart",
      onComplete: () => { drawn = true; },
      delay: (c) => (!reduced && !drawn && c.type === "data" && c.mode === "default" ? c.dataIndex * stepMs + c.datasetIndex * 90 : 0),
    },
    interaction: { mode: "index", intersect: false },
    layout: { padding: compact ? 2 : 6 },
    plugins: {
      legend: { display: false, labels: { color: t.text, usePointStyle: true, boxWidth: 8, font: { family: t.font, size: 12 } } },
      tooltip: {
        backgroundColor: t.panel, titleColor: t.text, bodyColor: t.text, borderColor: t.line, borderWidth: 1,
        padding: 10, cornerRadius: 8, titleFont: { family: t.font, weight: "600" }, bodyFont: { family: t.font, size: 12.5 },
        boxPadding: 4, usePointStyle: true,
      },
    },
  };
}

function gradient(ctx, area, color) {
  const g = ctx.createLinearGradient(0, area.top, 0, area.bottom);
  g.addColorStop(0, alpha(color, 0.14));
  g.addColorStop(1, alpha(color, 0));
  return g;
}

export function buildConfig(spec, { compact = false } = {}) {
  const t = theme();
  const opts = baseOptions(t, compact, spec.type === "scatter" ? 0 : (spec.labels || []).length);
  const series = spec.series || [];
  const colors = t.series; // fixed order, validated for colour-vision deficiency in both themes

  if (spec.type === "doughnut") {
    const s = series[0];
    return {
      type: "doughnut",
      data: { labels: spec.labels, datasets: [{ data: s.data, backgroundColor: colors, borderColor: t.panel, borderWidth: 3, hoverOffset: 8 }] },
      options: {
        ...opts, cutout: "68%", interaction: { mode: "nearest", intersect: true },
        plugins: {
          ...opts.plugins,
          legend: { ...opts.plugins.legend, display: true, position: compact ? "bottom" : "right" },
          tooltip: { ...opts.plugins.tooltip, callbacks: { label: (c) => ` ${c.label}: ${fmt(c.parsed, s.unit)}` } },
        },
      },
    };
  }

  if (spec.type === "scatter") {
    const pts = spec.points || [];
    const datasets = [{
      type: "scatter", label: spec.y_label, data: pts.map((p) => ({ x: p.x, y: p.y, label: p.label })),
      backgroundColor: alpha(colors[0], pts.length > 300 ? 0.35 : 0.6), borderColor: "transparent", pointRadius: pts.length > 300 ? 2.5 : 4,
      pointHoverRadius: 6,
    }];
    if (spec.fit) {
      datasets.push({ type: "line", label: "Linear fit", data: [{ x: spec.fit.x0, y: spec.fit.y0 }, { x: spec.fit.x1, y: spec.fit.y1 }],
        borderColor: t.soft, borderWidth: 2, borderDash: [6, 5], pointRadius: 0, fill: false });
    }
    return {
      type: "scatter",
      data: { datasets },
      options: {
        ...opts, interaction: { mode: "nearest", intersect: true },
        scales: {
          x: { ...axis(t, "number"), type: "linear", title: { display: !compact, text: spec.x_label, color: t.muted, font: { family: t.font } } },
          y: { ...axis(t, "number"), title: { display: !compact, text: spec.y_label, color: t.muted, font: { family: t.font } } },
        },
        plugins: {
          ...opts.plugins,
          tooltip: { ...opts.plugins.tooltip, callbacks: {
            title: (items) => items[0]?.raw?.label ? String(items[0].raw.label).slice(0, 12) : "",
            label: (c) => ` ${spec.x_label}: ${c.parsed.x.toFixed(2)}, ${spec.y_label}: ${c.parsed.y.toFixed(2)}`,
          } },
        },
      },
    };
  }

  const horizontal = spec.type === "hbar";
  const isLine = spec.type === "line";
  const highlight = new Set(spec.highlight || []);
  const datasets = series.map((s, i) => {
    const color = colors[i % colors.length];
    const ds = { label: s.label, data: s.data, yAxisID: horizontal ? undefined : (s.axis === "y2" ? "y2" : "y"), unit: s.unit };
    if (isLine) {
      Object.assign(ds, {
        type: "line", borderColor: color, borderWidth: 2, tension: 0.3, pointRadius: (c) => (highlight.has(c.dataIndex) && i === 0 ? 5 : 0),
        pointHoverRadius: 5, pointBackgroundColor: color, pointBorderColor: t.panel, pointBorderWidth: 2, spanGaps: true,
        fill: i === 0 ? { target: "origin" } : false,
        backgroundColor: (c) => (c.chart.chartArea ? gradient(c.chart.ctx, c.chart.chartArea, color) : alpha(color, 0.1)),
      });
    } else {
      // one series: a soft fade along the bar (towards the baseline) in the series colour; highlighted bars stay solid
      const fade = (c) => {
        const area = c.chart.chartArea;
        if (!area) return color;
        const g = horizontal ? c.chart.ctx.createLinearGradient(area.right, 0, area.left, 0) : c.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
        g.addColorStop(0, color); g.addColorStop(1, alpha(color, 0.45));
        return g;
      };
      let bg = series.length === 1 ? (highlight.size ? s.data.map((_, j) => (highlight.has(j) ? color : alpha(color, 0.4))) : fade) : color;
      if (spec.palette === "diverging") bg = s.data.map((v) => (v >= 0 ? colors[0] : colors[1]));
      if (spec.palette === "score") {
        const ramp = [colors[1], alpha(colors[1], 0.6), t.neutral, alpha(colors[0], 0.6), colors[0]];
        bg = spec.labels.map((l) => ramp[(parseInt(l, 10) || 1) - 1]);
      }
      Object.assign(ds, { type: "bar", backgroundColor: bg, hoverBackgroundColor: color, borderRadius: 4, borderSkipped: false,
        maxBarThickness: horizontal ? 22 : 46, categoryPercentage: 0.78, barPercentage: 0.9 });
      if (horizontal) ds.xAxisID = "x";
    }
    return ds;
  });

  const unit1 = series[0]?.unit;
  const y2 = series.find((s) => s.axis === "y2");
  const extra = spec.extra || [];
  const scales = horizontal
    ? {
        x: (() => {
          const a = axis(t, unit1);
          return { ...a, position: "top", ticks: { ...a.ticks, maxRotation: 0, autoSkipPadding: 12, maxTicksLimit: compact ? 4 : 7 } };
        })(),
        y: { grid: { display: false }, border: { display: false }, ticks: { color: t.text, font: { family: t.font, size: compact ? 11 : 12 }, autoSkip: false,
          callback(v) { const s = this.getLabelForValue(v); const n = compact ? 20 : 26; return s.length > n ? s.slice(0, n - 1) + "…" : s; } } },
      }
    : {
        x: { grid: { display: false }, border: { color: t.line }, ticks: { color: t.muted, font: { family: t.font, size: 12 }, maxRotation: 0, autoSkipPadding: 14 } },
        y: { ...axis(t, unit1), beginAtZero: !isLine || ["count", "brl"].includes(unit1) },
        ...(y2 ? { y2: { ...axis(t, y2.unit), position: "right", grid: { display: false } } } : {}),
      };

  return {
    type: horizontal ? "bar" : (isLine ? "line" : "bar"),
    data: { labels: spec.labels, datasets },
    options: {
      ...opts,
      indexAxis: horizontal ? "y" : "x",
      scales,
      plugins: {
        ...opts.plugins,
        legend: { ...opts.plugins.legend, display: series.length > 1, position: "top", align: "end" },
        tooltip: { ...opts.plugins.tooltip, callbacks: {
          label: (c) => ` ${c.dataset.label}: ${fmt(horizontal ? c.parsed.x : c.parsed.y, c.dataset.unit)}`,
          afterBody: (items) => {
            const j = items[0]?.dataIndex;
            return extra.map((e) => `${e.label}: ${fmt(e.data[j], e.unit)}`);
          },
        } },
      },
    },
  };
}

export function renderChart(canvas, spec, opts = {}) {
  destroyChart(canvas);
  if (!window.Chart || !spec) return null;
  const config = buildConfig(spec, opts);
  if (opts.still) config.options.animation = false;
  const chart = new window.Chart(canvas, config);
  live.set(canvas, { chart, spec, opts: { ...opts, still: false } });
  return chart;
}

export function destroyChart(canvas) {
  const e = live.get(canvas);
  if (e) { e.chart.destroy(); live.delete(canvas); }
}

export function destroyWithin(root) {
  for (const canvas of [...live.keys()]) if (root.contains(canvas)) destroyChart(canvas);
}

export function rethemeAll() {
  for (const [canvas, { spec, opts }] of [...live.entries()]) {
    if (!canvas.isConnected) { destroyChart(canvas); continue; }
    renderChart(canvas, spec, { ...opts, still: true }); // recolour instantly, no replayed animation
  }
}

export function chartImage(canvas) {
  const e = live.get(canvas);
  if (!e) return null;
  const out = document.createElement("canvas");
  out.width = canvas.width;
  out.height = canvas.height;
  const ctx = out.getContext("2d");
  ctx.fillStyle = css("--surface") || "#fff";
  ctx.fillRect(0, 0, out.width, out.height);
  ctx.drawImage(canvas, 0, 0);
  return out.toDataURL("image/png");
}
