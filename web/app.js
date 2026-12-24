/**
 * 3D Indoor Localization Simulation & Research Dashboard
 * Main Application Logic and Controller.
 */

// Application State
const AppState = {
  roomId: "room_a",
  roomLength: 10.0,
  roomWidth: 10.0,
  roomHeight: 2.7432,
  nAnchors: 4,
  strategyId: "corner_based",
  anchors: [],
  targetPos: [5.0, 5.0, 1.2],
  noiseSigma: 0.05,
  seed: 42,
  isNoiseFree: false,
  presetsData: null,
  strategiesData: null,
  currentExperiment: null,
  comparisonData: null,
  activeExcelSheet: "samples",
  excelSearchQuery: "",
  scene: null,
};

// Document Ready Initialization
document.addEventListener("DOMContentLoaded", async () => {
  initTabs();
  initScene();
  await loadPresets();
  setupEventListeners();
  await loadDefaultAnchors();
  await runSingleSimulation();

  // Render initial MathJax typesetting
  if (window.MathJax && window.MathJax.typesetPromise) {
    window.MathJax.typesetPromise().catch((err) => console.warn("MathJax initial render:", err));
  }
});

// Setup Navigation Tabs
function initTabs() {
  const tabs = document.querySelectorAll(".tab-btn");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");

      const targetId = tab.dataset.tab;
      document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
      const targetContent = document.getElementById(targetId);
      if (targetContent) targetContent.classList.add("active");

      if (targetId === "tab-sandbox" && AppState.scene) {
        AppState.scene.onWindowResize();
      } else if (targetId === "tab-theory") {
        if (window.MathJax && window.MathJax.typesetPromise) {
          window.MathJax.typesetPromise().catch((err) => console.warn("MathJax typeset:", err));
        }
      } else if (targetId === "tab-export") {
        updateExportProvenance();
        renderExcelTable();
      } else if (window.Plotly) {
        // Force resize on Plotly charts when switching tabs to prevent 0-width collapse
        setTimeout(() => {
          const charts = ["strategy-benchmark-chart", "experiment-cdf-chart", "optimizer-convergence-chart"];
          charts.forEach((cid) => {
            const el = document.getElementById(cid);
            if (el && el.data) {
              Plotly.Plots.resize(el);
            }
          });
        }, 60);
      }
    });
  });
}

function switchToTab(tabId) {
  const tabBtn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
  if (tabBtn) tabBtn.click();
}

// Initialize Three.js Scene
function initScene() {
  AppState.scene = new RoomThreeScene("threejs-canvas-container");
  AppState.scene.onAnchorMovedCallback = (idx, newPos) => {
    updateAnchorTableRow(idx, newPos);
    runSingleSimulation();
  };
}

// Fetch Room Presets & Metadata from Server
async function loadPresets() {
  try {
    const res = await fetch("/api/presets");
    const data = await res.json();
    AppState.presetsData = data.rooms;
    AppState.strategiesData = data.strategies;

    // Populate Room Selector
    const roomSelect = document.getElementById("room-select");
    roomSelect.innerHTML = "";
    Object.values(data.rooms).forEach((r) => {
      const opt = document.createElement("option");
      opt.value = r.id;
      opt.textContent = `${r.name} (${r.length_m}m × ${r.width_m}m × 9ft)`;
      roomSelect.appendChild(opt);
    });

    // Populate Strategy Selector
    const stratSelect = document.getElementById("strategy-select");
    stratSelect.innerHTML = "";
    Object.values(data.strategies).forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.strategy_id;
      opt.textContent = s.name;
      stratSelect.appendChild(opt);
    });
    stratSelect.value = "corner_based";
  } catch (err) {
    console.error("Failed to load presets:", err);
  }
}

// Load Default Anchor Positions from API
async function loadDefaultAnchors() {
  try {
    const url = `/api/anchors_default?room_id=${AppState.roomId}&strategy_id=${AppState.strategyId}&n_anchors=${AppState.nAnchors}`;
    const res = await fetch(url);
    const data = await res.json();
    AppState.anchors = data.anchors;

    // Update Three.js scene
    AppState.scene.setAnchors(AppState.anchors);
    renderAnchorTable();
    updateStrategyRationale();
  } catch (err) {
    console.error("Failed to fetch default anchors:", err);
  }
}

// Update the Strategy Rationale text box
function updateStrategyRationale() {
  const el = document.getElementById("strategy-rationale-box");
  if (!el || !AppState.strategiesData) return;
  const strat = AppState.strategiesData[AppState.strategyId];
  if (strat) {
    el.innerHTML = `
      <div style="font-size: 11px; color: var(--accent-cyan); font-weight: 600; margin-bottom: 3px;">RESEARCH RATIONALE:</div>
      <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">${strat.rationale}</div>
      <div style="font-size: 11px; color: var(--text-dim); margin-top: 4px;">Vertical Conditioning: <i>${strat.expected_vertical_performance}</i></div>
    `;
  }
}

// Setup User Event Listeners
function setupEventListeners() {
  // Room Preset Change
  document.getElementById("room-select").addEventListener("change", (e) => {
    AppState.roomId = e.target.value;
    const room = AppState.presetsData[AppState.roomId];
    if (room) {
      AppState.roomLength = room.length_m;
      AppState.roomWidth = room.width_m;
      AppState.roomHeight = room.height_m;
      AppState.scene.setRoomDimensions(room.length_m, room.width_m, room.height_m);
      document.getElementById("room-dims-badge").textContent = `${room.length_m}m × ${room.width_m}m × 9ft (2.74m)`;

      // Clamp target inside new dimensions
      AppState.targetPos = [
        Math.min(AppState.targetPos[0], room.length_m - 0.5),
        Math.min(AppState.targetPos[1], room.width_m - 0.5),
        Math.min(AppState.targetPos[2], room.height_m - 0.2),
      ];
      updateTargetSliders();
      loadDefaultAnchors();
      runSingleSimulation();
    }
  });

  // Strategy Selector Change
  document.getElementById("strategy-select").addEventListener("change", (e) => {
    AppState.strategyId = e.target.value;
    loadDefaultAnchors().then(() => runSingleSimulation());
  });

  // Anchor Count Selector Change
  document.getElementById("anchor-count-select").addEventListener("change", (e) => {
    AppState.nAnchors = parseInt(e.target.value, 10);
    loadDefaultAnchors().then(() => runSingleSimulation());
  });

  // Noise Standard Deviation Slider
  const noiseSlider = document.getElementById("noise-slider");
  const noiseVal = document.getElementById("noise-val");
  noiseSlider.addEventListener("input", (e) => {
    AppState.noiseSigma = parseFloat(e.target.value);
    noiseVal.textContent = `${AppState.noiseSigma.toFixed(2)} m`;
    runSingleSimulation();
  });

  // Noise-Free Toggle Checkbox
  document.getElementById("noise-free-toggle").addEventListener("change", (e) => {
    AppState.isNoiseFree = e.target.checked;
    noiseSlider.disabled = AppState.isNoiseFree;
    noiseVal.textContent = AppState.isNoiseFree ? "0.00 m (Ideal)" : `${AppState.noiseSigma.toFixed(2)} m`;
    runSingleSimulation();
  });

  // Random Seed Input
  document.getElementById("seed-input").addEventListener("change", (e) => {
    AppState.seed = parseInt(e.target.value, 10) || 42;
    runSingleSimulation();
  });

  // Randomize Seed Button
  document.getElementById("randomize-seed-btn").addEventListener("click", () => {
    const newSeed = Math.floor(Math.random() * 90000) + 1000;
    AppState.seed = newSeed;
    document.getElementById("seed-input").value = newSeed;
    runSingleSimulation();
  });

  // Target Sliders (X, Y, Z)
  ["x", "y", "z"].forEach((axis, i) => {
    const slider = document.getElementById(`target-${axis}-slider`);
    const valSpan = document.getElementById(`target-${axis}-val`);
    slider.addEventListener("input", (e) => {
      AppState.targetPos[i] = parseFloat(e.target.value);
      valSpan.textContent = `${AppState.targetPos[i].toFixed(2)}m`;
      AppState.scene.setTarget(AppState.targetPos);
      runSingleSimulation();
    });
  });

  // Randomize Target Button
  document.getElementById("random-target-btn").addEventListener("click", () => {
    AppState.targetPos = [
      parseFloat((Math.random() * (AppState.roomLength - 1.0) + 0.5).toFixed(2)),
      parseFloat((Math.random() * (AppState.roomWidth - 1.0) + 0.5).toFixed(2)),
      parseFloat((Math.random() * (AppState.roomHeight - 0.4) + 0.2).toFixed(2)),
    ];
    updateTargetSliders();
    AppState.scene.setTarget(AppState.targetPos);
    runSingleSimulation();
  });

  // Camera View Buttons
  document.querySelectorAll(".view-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      AppState.scene.resetCamera(btn.dataset.view);
    });
  });

function syncAnchorCountSelect() {
  const select = document.getElementById("anchor-count-select");
  if (!select) return;
  let opt = select.querySelector(`option[value="${AppState.nAnchors}"]`);
  if (!opt) {
    opt = document.createElement("option");
    opt.value = AppState.nAnchors;
    opt.textContent = `${AppState.nAnchors} Anchors (Custom)`;
    select.appendChild(opt);
  }
  select.value = AppState.nAnchors;
}

// Add / Reset Anchor Buttons
  document.getElementById("add-anchor-btn").addEventListener("click", () => {
    const Lx = AppState.roomLength;
    const Ly = AppState.roomWidth;
    const Lz = AppState.roomHeight;
    const newAnchor = [
      parseFloat((Math.random() * (Lx - 0.8) + 0.4).toFixed(3)),
      parseFloat((Math.random() * (Ly - 0.8) + 0.4).toFixed(3)),
      parseFloat((Math.random() * (Lz - 0.6) + 0.3).toFixed(3)),
    ];
    AppState.anchors.push(newAnchor);
    AppState.nAnchors = AppState.anchors.length;
    syncAnchorCountSelect();
    AppState.scene.setAnchors(AppState.anchors);
    renderAnchorTable();
    runSingleSimulation();
  });

  document.getElementById("reset-anchors-btn").addEventListener("click", () => {
    loadDefaultAnchors().then(() => runSingleSimulation());
  });

  // Batch Experiment Button
  document.getElementById("run-batch-btn").addEventListener("click", () => {
    runBatchExperiment();
  });

  // Strategy Comparison Button
  document.getElementById("run-comparison-btn").addEventListener("click", () => {
    runHeadToHeadComparison();
  });

  // Run Optimization Button
  document.getElementById("run-optimizer-btn").addEventListener("click", () => {
    runOptimization();
  });

  // Run Ablation Button
  document.getElementById("run-ablation-btn").addEventListener("click", () => {
    runAblationStudy();
  });

  // Run Sensitivity Button
  document.getElementById("run-sensitivity-btn").addEventListener("click", () => {
    runSensitivityStudy();
  });

  // Excel Sheet Selection Tabs
  const sheetTabSamples = document.getElementById("sheet-tab-samples");
  const sheetTabSummary = document.getElementById("sheet-tab-summary");
  if (sheetTabSamples) {
    sheetTabSamples.addEventListener("click", () => {
      AppState.activeExcelSheet = "samples";
      sheetTabSamples.classList.add("active");
      if (sheetTabSummary) sheetTabSummary.classList.remove("active");
      renderExcelTable();
    });
  }
  if (sheetTabSummary) {
    sheetTabSummary.addEventListener("click", () => {
      AppState.activeExcelSheet = "summary";
      sheetTabSummary.classList.add("active");
      if (sheetTabSamples) sheetTabSamples.classList.remove("active");
      renderExcelTable();
    });
  }

  // Excel Search Filter
  const excelSearch = document.getElementById("excel-search-box");
  if (excelSearch) {
    excelSearch.addEventListener("input", (e) => {
      AppState.excelSearchQuery = e.target.value.toLowerCase().trim();
      renderExcelTable();
    });
  }

  // Excel & File Export Buttons
  const btnExportActiveXlsx = document.getElementById("btn-export-active-xlsx");
  if (btnExportActiveXlsx) {
    btnExportActiveXlsx.addEventListener("click", () => exportExcelActive());
  }

  const btnExportAllXlsx = document.getElementById("btn-export-all-xlsx");
  if (btnExportAllXlsx) {
    btnExportAllXlsx.addEventListener("click", () => exportExcelWorkbook());
  }

  const btnExportCsv = document.getElementById("btn-export-csv");
  if (btnExportCsv) {
    btnExportCsv.addEventListener("click", () => exportCSV());
  }

  const btnExportJson = document.getElementById("btn-export-json");
  if (btnExportJson) {
    btnExportJson.addEventListener("click", () => exportData("json"));
  }

  const btnRefreshExcel = document.getElementById("btn-refresh-excel");
  if (btnRefreshExcel) {
    btnRefreshExcel.addEventListener("click", async () => {
      btnRefreshExcel.disabled = true;
      btnRefreshExcel.innerHTML = `<span class="spinner"></span> Generating Data...`;
      if (AppState.activeExcelSheet === "summary") {
        await runHeadToHeadComparison();
      } else {
        await runBatchExperiment();
      }
      btnRefreshExcel.disabled = false;
      btnRefreshExcel.innerHTML = `⚡ Generate / Refresh Data`;
      renderExcelTable();
    });
  }
}

function updateTargetSliders() {
  const room = AppState.presetsData ? AppState.presetsData[AppState.roomId] : null;
  const Lx = room ? room.length_m : AppState.roomLength;
  const Ly = room ? room.width_m : AppState.roomWidth;
  const Lz = room ? room.height_m : AppState.roomHeight;

  const sx = document.getElementById("target-x-slider");
  const sy = document.getElementById("target-y-slider");
  const sz = document.getElementById("target-z-slider");

  sx.max = Lx;
  sy.max = Ly;
  sz.max = Lz;

  sx.value = AppState.targetPos[0];
  sy.value = AppState.targetPos[1];
  sz.value = AppState.targetPos[2];

  document.getElementById("target-x-val").textContent = `${AppState.targetPos[0].toFixed(2)}m`;
  document.getElementById("target-y-val").textContent = `${AppState.targetPos[1].toFixed(2)}m`;
  document.getElementById("target-z-val").textContent = `${AppState.targetPos[2].toFixed(2)}m`;
}

// Render Anchor Coordinate Table
function renderAnchorTable() {
  const tbody = document.getElementById("anchor-table-body");
  tbody.innerHTML = "";

  AppState.anchors.forEach((a, i) => {
    const tr = document.createElement("tr");

    tr.innerHTML = `
      <td style="font-weight: 600; color: var(--accent-cyan);">A${i + 1}</td>
      <td><input type="number" step="0.05" class="table-coord" data-idx="${i}" data-axis="0" value="${a[0]}"></td>
      <td><input type="number" step="0.05" class="table-coord" data-idx="${i}" data-axis="1" value="${a[1]}"></td>
      <td><input type="number" step="0.05" class="table-coord" data-idx="${i}" data-axis="2" value="${a[2]}"></td>
      <td>
        <button class="btn btn-secondary btn-sm delete-anchor-btn" data-idx="${i}" title="Remove anchor" ${AppState.anchors.length <= 4 ? "disabled" : ""}>×</button>
      </td>
    `;
    tbody.appendChild(tr);
  });

  // Table Inputs Change Handlers
  tbody.querySelectorAll(".table-coord").forEach((inp) => {
    inp.addEventListener("change", (e) => {
      const idx = parseInt(e.target.dataset.idx, 10);
      const axis = parseInt(e.target.dataset.axis, 10);
      let val = parseFloat(e.target.value);

      // Clamp bounds
      const maxVal = axis === 0 ? AppState.roomLength : (axis === 1 ? AppState.roomWidth : AppState.roomHeight);
      val = Math.max(0.05, Math.min(maxVal - 0.05, val));
      e.target.value = val.toFixed(3);

      AppState.anchors[idx][axis] = val;
      AppState.scene.setAnchors(AppState.anchors);
      runSingleSimulation();
    });
  });

  // Table Delete Button Handlers
  tbody.querySelectorAll(".delete-anchor-btn").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      if (AppState.anchors.length <= 4) return;
      const idx = parseInt(e.target.dataset.idx, 10);
      AppState.anchors.splice(idx, 1);
      AppState.nAnchors = AppState.anchors.length;
      syncAnchorCountSelect();
      AppState.scene.setAnchors(AppState.anchors);
      renderAnchorTable();
      runSingleSimulation();
    });
  });
}

function updateAnchorTableRow(idx, newCoords) {
  const tbody = document.getElementById("anchor-table-body");
  if (!tbody) return;
  const row = tbody.children[idx];
  if (!row) return;

  const inps = row.querySelectorAll(".table-coord");
  if (inps.length === 3) {
    inps[0].value = newCoords[0].toFixed(3);
    inps[1].value = newCoords[1].toFixed(3);
    inps[2].value = newCoords[2].toFixed(3);
  }
}

// Run Single Target Simulation
async function runSingleSimulation() {
  const effSigma = AppState.isNoiseFree ? 0.0 : AppState.noiseSigma;

  try {
    const res = await fetch("/api/simulate_single", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        anchors: AppState.anchors,
        target: AppState.targetPos,
        noise_sigma: effSigma,
        seed: AppState.seed,
      }),
    });

    const data = await res.json();
    const est = data.estimation;

    // Update Three.js scene estimated position and error vector
    AppState.scene.setEstimatedPosition(est.estimated_pos);

    // Update Live Metric Display Cards
    const errEl = document.getElementById("live-err-3d");
    errEl.textContent = `${est.error_3d.toFixed(3)} m`;
    errEl.className = `metric-value ${est.error_3d < 0.1 ? "highlight-good" : (est.error_3d < 0.35 ? "highlight-warn" : "highlight-bad")}`;

    document.getElementById("live-err-h").textContent = `${est.error_horizontal.toFixed(3)} m`;
    document.getElementById("live-err-v").textContent = `${est.error_vertical.toFixed(3)} m`;

    const gdopEl = document.getElementById("live-gdop");
    gdopEl.textContent = est.gdop < 100 ? est.gdop.toFixed(2) : "Degenerate";
    gdopEl.className = `metric-value ${est.gdop < 4.0 ? "highlight-good" : (est.gdop < 10.0 ? "highlight-warn" : "highlight-bad")}`;

    document.getElementById("live-vdop").textContent = est.vdop < 100 ? est.vdop.toFixed(2) : "Degenerate";
    document.getElementById("live-cond").textContent = est.condition_number < 1e5 ? est.condition_number.toFixed(1) : `${est.condition_number.toExponential(1)}`;

    const statusPill = document.getElementById("solver-status-pill");
    if (est.success) {
      statusPill.textContent = "SOLVER: CONVERGED";
      statusPill.style.color = "var(--accent-green)";
    } else {
      statusPill.textContent = `DEGENERATE: ${est.failure_reason || "Ill-conditioned"}`;
      statusPill.style.color = "var(--accent-red)";
    }
  } catch (err) {
    console.error("Simulation error:", err);
  }
}

// Run Full Batch Experiment (Multi-Target Evaluation)
async function runBatchExperiment() {
  const btn = document.getElementById("run-batch-btn");
  btn.innerHTML = `<span class="spinner"></span> Running Evaluation...`;
  btn.disabled = true;

  const effSigma = AppState.isNoiseFree ? 0.0 : AppState.noiseSigma;
  const nTargets = parseInt(document.getElementById("batch-targets-select").value, 10);
  const sampling = document.getElementById("batch-sampling-select").value;

  try {
    const res = await fetch("/api/experiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        strategy_id: AppState.strategyId,
        anchors: AppState.anchors,
        n_targets: nTargets,
        target_sampling: sampling,
        noise_sigma: effSigma,
        seed: AppState.seed,
      }),
    });

    const data = await res.json();
    AppState.currentExperiment = data;

    // Update Batch Metric Display Cards
    document.getElementById("batch-rmse").textContent = `${data.rmse.toFixed(3)} m`;
    document.getElementById("batch-mean-err").textContent = `${data.mean_error.toFixed(3)} m`;
    document.getElementById("batch-median-err").textContent = `${data.median_error.toFixed(3)} m`;
    document.getElementById("batch-p95-err").textContent = `${data.p95_error.toFixed(3)} m`;
    document.getElementById("batch-fail-rate").textContent = `${data.failed_rate_percent.toFixed(1)}%`;
    document.getElementById("batch-mean-gdop").textContent = data.mean_gdop < 100 ? data.mean_gdop.toFixed(2) : "Degenerate";
    document.getElementById("batch-mean-vdop").textContent = data.mean_vdop < 100 ? data.mean_vdop.toFixed(2) : "Degenerate";
    document.getElementById("batch-ci-95").textContent = `[${data.rmse_ci_95[0].toFixed(3)}, ${data.rmse_ci_95[1].toFixed(3)}] m`;

    // Render Regional Breakdown Table
    const regTbody = document.getElementById("regional-breakdown-tbody");
    regTbody.innerHTML = "";
    Object.entries(data.regional_breakdown).forEach(([regName, stats]) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td style="text-transform: capitalize; font-weight: 500;">${regName}</td>
        <td>${stats.count}</td>
        <td>${stats.mean_error.toFixed(3)} m</td>
        <td style="font-weight: 600; color: ${stats.rmse < 0.25 ? "var(--accent-green)" : "var(--accent-orange)"};">${stats.rmse.toFixed(3)} m</td>
      `;
      regTbody.appendChild(tr);
    });

    // Plot Error Distribution Histogram / CDF using Plotly
    plotExperimentCDF(data.samples);

    // Update in-tab feedback banner in Tab 1
    const statusBox = document.getElementById("batch-eval-status");
    if (statusBox) {
      statusBox.style.display = "block";
      statusBox.innerHTML = `
        ✓ Evaluated ${data.n_targets} targets: RMSE = <b>${data.rmse.toFixed(3)}m</b> | GDOP = <b>${data.mean_gdop.toFixed(2)}</b><br>
        <button id="view-tab2-link" style="color: var(--accent-cyan); text-decoration: underline; background: none; border: none; cursor: pointer; font-size: 11px; margin-top: 4px;">
          View Full Benchmark & Regional Breakdown Tab →
        </button>
      `;
      document.getElementById("view-tab2-link").addEventListener("click", () => {
        switchToTab("tab-comparison");
      });
    }
  } catch (err) {
    console.error("Batch experiment failed:", err);
  } finally {
    btn.innerHTML = `Run Evaluation`;
    btn.disabled = false;
  }
}

// Plot CDF / Error Histogram
function plotExperimentCDF(samples) {
  if (!window.Plotly || !samples || samples.length === 0) return;

  const errors = samples.map((s) => s.error_3d).sort((a, b) => a - b);
  const n = errors.length;
  const cdfProb = errors.map((_, i) => (i + 1) / n);

  const traceCDF = {
    x: errors,
    y: cdfProb,
    mode: "lines",
    name: "Empirical CDF",
    line: { color: "#38bdf8", width: 2.5 },
  };

  const layout = {
    title: { text: "Localization Error Cumulative Distribution Function (CDF)", font: { color: "#f1f5f9", size: 14 } },
    paper_bgcolor: "#0b0f17",
    plot_bgcolor: "#0b0f17",
    xaxis: { title: "3D Localization Error (m)", color: "#94a3b8", gridcolor: "#1e293b" },
    yaxis: { title: "Probability P(Error ≤ x)", color: "#94a3b8", gridcolor: "#1e293b", range: [0, 1.05] },
    margin: { l: 50, r: 30, t: 40, b: 45 },
  };

  Plotly.newPlot("experiment-cdf-chart", [traceCDF], layout, { responsive: true, displayModeBar: false });
}

// Run Head-to-Head Multi-Strategy Comparison
async function runHeadToHeadComparison() {
  const btn = document.getElementById("run-comparison-btn");
  btn.innerHTML = `<span class="spinner"></span> Running Fair Benchmark...`;
  btn.disabled = true;

  const effSigma = AppState.isNoiseFree ? 0.0 : AppState.noiseSigma;
  const nAnchors = AppState.nAnchors;

  try {
    const res = await fetch("/api/compare_strategies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        n_anchors: nAnchors,
        noise_sigma: effSigma,
        n_targets: 60,
        seed: AppState.seed,
        include_anti_patterns: true,
        include_optimization: true,
      }),
    });

    const data = await res.json();
    AppState.comparisonData = data;

    // Render Strategy Comparison Table
    renderComparisonTable(data.results);

    // Render Paired Hypothesis Tests
    renderPairedTestsTable(data.paired_statistical_tests, data.top_baseline_strategy);

    // Plot Comparison Bar Chart
    plotStrategyBarChart(data.results);
  } catch (err) {
    console.error("Comparison failed:", err);
  } finally {
    btn.innerHTML = `Compare All Placement Strategies`;
    btn.disabled = false;
  }
}

// Render Comparison Summary Table
function renderComparisonTable(results) {
  const tbody = document.getElementById("comparison-results-tbody");
  tbody.innerHTML = "";

  results.forEach((r) => {
    const tr = document.createElement("tr");

    let badge = "";
    if (r.is_anti_pattern) {
      badge = `<span class="badge-anti">Anti-Pattern</span>`;
    } else if (r.strategy_id === "optimized") {
      badge = `<span class="badge-opt">Optimized</span>`;
    }

    tr.innerHTML = `
      <td style="font-weight: 600;">${r.strategy_name} ${badge}</td>
      <td style="font-weight: 700; color: ${r.rmse < 0.2 ? "var(--accent-green)" : (r.rmse < 0.5 ? "var(--accent-orange)" : "var(--accent-red)")};">${r.rmse.toFixed(3)} m</td>
      <td>${r.mean_error.toFixed(3)} m</td>
      <td>${r.median_error.toFixed(3)} m</td>
      <td>${r.p95_error.toFixed(3)} m</td>
      <td>${r.mean_gdop < 100 ? r.mean_gdop.toFixed(2) : "Degenerate"}</td>
      <td style="color: ${r.mean_vdop > 10 ? "var(--accent-red)" : "var(--text-main)"};">${r.mean_vdop < 100 ? r.mean_vdop.toFixed(2) : "Degenerate"}</td>
      <td>${r.failed_rate_percent.toFixed(1)}%</td>
      <td>[${r.rmse_ci_95[0].toFixed(3)}, ${r.rmse_ci_95[1].toFixed(3)}]</td>
    `;
    tbody.appendChild(tr);
  });
}

// Render Paired Hypothesis Tests Table
function renderPairedTestsTable(pairedTests, baselineName) {
  const tbody = document.getElementById("paired-tests-tbody");
  tbody.innerHTML = "";

  document.getElementById("baseline-strategy-name-badge").textContent = `Top Baseline: ${baselineName}`;

  pairedTests.forEach((t) => {
    const tr = document.createElement("tr");
    const isSig = t.statistically_significant;

    tr.innerHTML = `
      <td style="font-weight: 500;">${t.candidate_name}</td>
      <td style="color: ${t.mean_difference_m < 0 ? "var(--accent-green)" : "var(--accent-red)"}; font-weight: 600;">
        ${t.mean_difference_m > 0 ? "+" : ""}${t.mean_difference_m.toFixed(3)} m (${t.percentage_change > 0 ? "+" : ""}${t.percentage_change.toFixed(1)}%)
      </td>
      <td>${t.wilcoxon_pvalue < 0.001 ? "< 0.001" : t.wilcoxon_pvalue.toFixed(4)}</td>
      <td>${t.paired_t_pvalue < 0.001 ? "< 0.001" : t.paired_t_pvalue.toFixed(4)}</td>
      <td>${t.cohens_d.toFixed(2)}</td>
      <td style="font-size: 11px; color: ${isSig ? "var(--accent-cyan)" : "var(--text-dim)"};">${t.scientific_interpretation}</td>
    `;
    tbody.appendChild(tr);
  });
}

// Plot Strategy Comparison Bar Chart
function plotStrategyBarChart(results) {
  if (!window.Plotly || !results) return;

  const names = results.map((r) => r.strategy_name);
  const rmseVals = results.map((r) => r.rmse);
  const p95Vals = results.map((r) => r.p95_error);

  const colors = results.map((r) => {
    if (r.is_anti_pattern) return "#ef4444";
    if (r.strategy_id === "optimized") return "#10b981";
    if (r.strategy_id === "vertically_distributed") return "#06b6d4";
    return "#3b82f6";
  });

  const traceRMSE = {
    x: names,
    y: rmseVals,
    name: "RMSE (m)",
    type: "bar",
    marker: { color: colors },
  };

  const traceP95 = {
    x: names,
    y: p95Vals,
    name: "95th Percentile (m)",
    type: "bar",
    marker: { color: "#64748b" },
    opacity: 0.7,
  };

  const layout = {
    title: { text: `Placement Strategy Benchmark (${AppState.nAnchors} Anchors, σ=${AppState.noiseSigma}m)`, font: { color: "#f1f5f9", size: 14 } },
    paper_bgcolor: "#0b0f17",
    plot_bgcolor: "#0b0f17",
    barmode: "group",
    xaxis: { color: "#94a3b8", tickangle: -20 },
    yaxis: { title: "Error (metres)", color: "#94a3b8", gridcolor: "#1e293b" },
    margin: { l: 50, r: 20, t: 40, b: 100 },
    legend: { font: { color: "#cbd5e1" } },
  };

  Plotly.newPlot("strategy-benchmark-chart", [traceRMSE, traceP95], layout, { responsive: true, displayModeBar: false });
}

// Run Optimization (Differential Evolution)
async function runOptimization() {
  const btn = document.getElementById("run-optimizer-btn");
  btn.innerHTML = `<span class="spinner"></span> Running Differential Evolution...`;
  btn.disabled = true;

  const algo = document.getElementById("opt-algo-select").value;
  const maxIter = parseInt(document.getElementById("opt-iters-select").value, 10);

  try {
    const res = await fetch("/api/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        n_anchors: AppState.nAnchors,
        algorithm: algo,
        max_iter: maxIter,
        seed: AppState.seed,
      }),
    });

    const data = await res.json();

    document.getElementById("opt-score-val").textContent = data.objective_score.toFixed(3);
    document.getElementById("opt-rmse-val").textContent = `${data.independent_validation_metrics.rmse_m.toFixed(3)} m`;
    document.getElementById("opt-gdop-val").textContent = data.independent_validation_metrics.mean_gdop.toFixed(2);
    document.getElementById("opt-vdop-val").textContent = data.independent_validation_metrics.mean_vdop.toFixed(2);

    // Plot Convergence
    if (window.Plotly && data.metadata.convergence_history) {
      const iters = data.metadata.convergence_history.map((_, i) => i + 1);
      const trace = {
        x: iters,
        y: data.metadata.convergence_history,
        mode: "lines+markers",
        line: { color: "#10b981", width: 2 },
        marker: { size: 6 },
      };
      const layout = {
        title: { text: "Optimization Convergence Curve (Mean GDOP Objective)", font: { color: "#f1f5f9", size: 13 } },
        paper_bgcolor: "#0b0f17",
        plot_bgcolor: "#0b0f17",
        xaxis: { title: "Iterations / Checkpoints", color: "#94a3b8", gridcolor: "#1e293b" },
        yaxis: { title: "Objective Score", color: "#94a3b8", gridcolor: "#1e293b" },
        margin: { l: 50, r: 20, t: 40, b: 40 },
      };
      Plotly.newPlot("optimizer-convergence-chart", [trace], layout, { responsive: true, displayModeBar: false });
    }

    // Apply Optimized Coordinates button handler
    const applyBtn = document.getElementById("apply-optimized-btn");
    applyBtn.style.display = "inline-flex";
    applyBtn.onclick = () => {
      AppState.anchors = data.anchors;
      AppState.scene.setAnchors(AppState.anchors);
      renderAnchorTable();
      runSingleSimulation();
      alert("Optimized anchor coordinates applied to 3D scene!");
    };
  } catch (err) {
    console.error("Optimization failed:", err);
  } finally {
    btn.innerHTML = `Run Optimization Search`;
    btn.disabled = false;
  }
}

// Run Leave-One-Out Ablation Study
async function runAblationStudy() {
  const tbody = document.getElementById("ablation-results-tbody");
  
  if (AppState.anchors.length <= 4) {
    tbody.innerHTML = `
      <tr>
        <td colspan="6" style="padding: 14px; text-align: center; color: var(--accent-orange); font-size: 12px; line-height: 1.5;">
          ⚠️ <b>Ablation requires at least 5 anchors (currently N = ${AppState.anchors.length}).</b><br>
          Omitting an anchor from N = 4 leaves only 3 anchors, which makes 3D multilateration mathematically underdetermined.<br>
          <button id="add-anchor-ablation-btn" class="btn btn-secondary btn-sm" style="margin-top: 8px;">+ Add 5th Anchor to Room & Run Ablation</button>
        </td>
      </tr>
    `;
    const addBtn = document.getElementById("add-anchor-ablation-btn");
    if (addBtn) {
      addBtn.onclick = () => {
        document.getElementById("add-anchor-btn").click();
        runAblationStudy();
      };
    }
    return;
  }

  const btn = document.getElementById("run-ablation-btn");
  btn.innerHTML = `<span class="spinner"></span> Evaluating Ablations...`;
  btn.disabled = true;

  try {
    const res = await fetch("/api/ablation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        anchors: AppState.anchors,
        noise_sigma: AppState.isNoiseFree ? 0.0 : AppState.noiseSigma,
        seed: AppState.seed,
      }),
    });

    const data = await res.json();
    tbody.innerHTML = "";

    data.ablations.forEach((a) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td style="font-weight: 600;">Anchor A${a.removed_anchor_idx + 1}</td>
        <td>(${a.anchor_coord.join(", ")})</td>
        <td>${a.new_rmse !== null ? `${a.new_rmse.toFixed(3)} m` : "N/A"}</td>
        <td style="color: ${a.delta_rmse > 0 ? "var(--accent-red)" : "var(--accent-green)"}; font-weight: 600;">
          ${a.delta_rmse !== null ? `+${a.delta_rmse.toFixed(3)} m` : "N/A"}
        </td>
        <td>${a.new_gdop !== null ? a.new_gdop.toFixed(2) : "N/A"}</td>
        <td><span class="pill-badge" style="color: ${a.impact_level === "Critical" ? "var(--accent-red)" : "var(--accent-cyan)"};">${a.impact_level || a.status}</span></td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("Ablation failed:", err);
  } finally {
    btn.innerHTML = `Run Leave-One-Out Ablation`;
    btn.disabled = false;
  }
}

// Run Coordinate Perturbation Sensitivity Study
async function runSensitivityStudy() {
  const btn = document.getElementById("run-sensitivity-btn");
  btn.innerHTML = `<span class="spinner"></span> Measuring Gradients...`;
  btn.disabled = true;

  try {
    const res = await fetch("/api/sensitivity", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        room_id: AppState.roomId,
        anchors: AppState.anchors,
        delta_perturb: 0.1,
        noise_sigma: AppState.isNoiseFree ? 0.0 : AppState.noiseSigma,
        seed: AppState.seed,
      }),
    });

    const data = await res.json();
    const tbody = document.getElementById("sensitivity-results-tbody");
    tbody.innerHTML = "";

    data.anchor_sensitivities.forEach((s) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td style="font-weight: 600;">A${s.anchor_idx + 1}</td>
        <td>(${s.anchor_coord.join(", ")})</td>
        <td>${s.sensitivity.x.gradient.toFixed(4)}</td>
        <td>${s.sensitivity.y.gradient.toFixed(4)}</td>
        <td style="font-weight: 600; color: ${Math.abs(s.sensitivity.z.gradient) > 0.1 ? "var(--accent-orange)" : "var(--text-main)"};">${s.sensitivity.z.gradient.toFixed(4)}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("Sensitivity failed:", err);
  } finally {
    btn.innerHTML = `Run Sensitivity Analysis`;
    btn.disabled = false;
  }
}

// ==========================================
// Scientific Provenance & Replication Info
// ==========================================
function updateExportProvenance() {
  const roomEl = document.getElementById("export-rep-room");
  const stratEl = document.getElementById("export-rep-strat");
  const anchEl = document.getElementById("export-rep-anchors");
  const noiseEl = document.getElementById("export-rep-noise");
  const seedEl = document.getElementById("export-rep-seed");

  if (roomEl) roomEl.textContent = `${AppState.roomId.toUpperCase()} (${AppState.roomLength}m × ${AppState.roomWidth}m)`;
  if (stratEl) stratEl.textContent = AppState.strategiesData ? (AppState.strategiesData[AppState.strategyId]?.name || AppState.strategyId) : AppState.strategyId;
  if (anchEl) anchEl.textContent = `${AppState.anchors.length} anchors`;
  if (noiseEl) noiseEl.textContent = AppState.isNoiseFree ? "0.00 m (Noise-Free)" : `${AppState.noiseSigma.toFixed(2)} m`;
  if (seedEl) seedEl.textContent = `${AppState.seed}`;
}

// ==========================================
// Interactive Excel Spreadsheet Table Engine
// ==========================================
async function renderExcelTable() {
  updateExportProvenance();

  const thead = document.getElementById("excel-table-head");
  const tbody = document.getElementById("excel-table-body");
  const titleEl = document.getElementById("excel-sheet-label");
  const countBadge = document.getElementById("excel-row-count");

  if (!thead || !tbody) return;

  const query = (AppState.excelSearchQuery || "").toLowerCase();

  if (AppState.activeExcelSheet === "samples") {
    // ----------------------------------------
    // Sheet 1: Target Samples Grid
    // ----------------------------------------
    if (titleEl) titleEl.textContent = "Sheet 1: Target Samples Log (3D Coordinates, Predictions, & Errors)";

    thead.innerHTML = `
      <tr>
        <th style="width: 44px; text-align: center;">#</th>
        <th>Target ID</th>
        <th>Spatial Region</th>
        <th class="excel-num">True X (m)</th>
        <th class="excel-num">True Y (m)</th>
        <th class="excel-num">True Z (m)</th>
        <th class="excel-num">Est X (m)</th>
        <th class="excel-num">Est Y (m)</th>
        <th class="excel-num">Est Z (m)</th>
        <th class="excel-num">3D Error (m)</th>
        <th class="excel-num">Horiz Error (m)</th>
        <th class="excel-num">Vert Error (m)</th>
        <th class="excel-num">GDOP</th>
        <th class="excel-num">VDOP</th>
        <th style="text-align: center;">Solver Status</th>
      </tr>
    `;

    const samples = AppState.currentExperiment?.samples || [];

    if (samples.length === 0) {
      if (countBadge) countBadge.textContent = "0 rows";
      tbody.innerHTML = `
        <tr>
          <td colspan="15" style="text-align: center; padding: 48px 20px;">
            <div style="max-width: 440px; margin: 0 auto;">
              <p style="font-size: 14px; color: var(--text-muted); margin-bottom: 14px;">
                No target samples have been generated yet for this room and anchor configuration.
              </p>
              <button class="btn btn-primary" onclick="generateBatchAndRender()">
                ⚡ Generate 35-Target Live Experiment
              </button>
            </div>
          </td>
        </tr>
      `;
      return;
    }

    // Filter by search query
    const filtered = samples.filter((s, idx) => {
      if (!query) return true;
      const targetId = `T${String(idx + 1).padStart(2, "0")}`;
      const region = s.region || "interior";
      const str = `${targetId} ${region} ${s.true_pos.join(" ")} ${s.estimated_pos.join(" ")} ${s.error_3d} ${s.gdop}`.toLowerCase();
      return str.includes(query);
    });

    if (countBadge) countBadge.textContent = `Showing ${filtered.length} of ${samples.length} rows`;

    tbody.innerHTML = "";
    filtered.forEach((s, i) => {
      const tr = document.createElement("tr");
      const err3d = s.error_3d;
      let errTagClass = "excel-tag-good";
      if (err3d > 0.50) errTagClass = "excel-tag-bad";
      else if (err3d > 0.20) errTagClass = "excel-tag-warn";

      const targetId = `T${String(s.target_idx !== undefined ? s.target_idx + 1 : i + 1).padStart(2, "0")}`;
      const success = s.success !== false;

      tr.innerHTML = `
        <td style="text-align: center; color: var(--text-dim);">${i + 1}</td>
        <td style="font-weight: 600; color: var(--accent-cyan); font-family: var(--font-mono);">${targetId}</td>
        <td><span class="pill-badge" style="font-size: 10px; padding: 1px 6px;">${s.region || "interior"}</span></td>
        <td class="excel-num">${s.true_pos[0].toFixed(3)}</td>
        <td class="excel-num">${s.true_pos[1].toFixed(3)}</td>
        <td class="excel-num">${s.true_pos[2].toFixed(3)}</td>
        <td class="excel-num" style="color: #93c5fd;">${s.estimated_pos[0].toFixed(3)}</td>
        <td class="excel-num" style="color: #93c5fd;">${s.estimated_pos[1].toFixed(3)}</td>
        <td class="excel-num" style="color: #93c5fd;">${s.estimated_pos[2].toFixed(3)}</td>
        <td class="excel-num"><span class="excel-tag ${errTagClass}">${err3d.toFixed(3)} m</span></td>
        <td class="excel-num">${s.error_horizontal.toFixed(3)}</td>
        <td class="excel-num">${s.error_vertical.toFixed(3)}</td>
        <td class="excel-num" style="font-weight: 500;">${s.gdop < 100 ? s.gdop.toFixed(2) : ">100"}</td>
        <td class="excel-num" style="color: ${s.vdop > 10 ? 'var(--accent-orange)' : 'inherit'};">${s.vdop < 100 ? s.vdop.toFixed(2) : ">100"}</td>
        <td style="text-align: center;">
          ${success ? '<span class="excel-tag excel-tag-good">CONVERGED</span>' : '<span class="excel-tag excel-tag-bad">FAILED</span>'}
        </td>
      `;
      tbody.appendChild(tr);
    });

  } else {
    // ----------------------------------------
    // Sheet 2: Strategy Benchmark Summary Grid
    // ----------------------------------------
    if (titleEl) titleEl.textContent = "Sheet 2: Placement Strategy Comparison & Statistical Benchmarks";

    thead.innerHTML = `
      <tr>
        <th style="width: 44px; text-align: center;">#</th>
        <th>Placement Strategy</th>
        <th class="excel-num">Anchors (N)</th>
        <th class="excel-num">Noise σ (m)</th>
        <th class="excel-num">Mean Error (m)</th>
        <th class="excel-num">Median (m)</th>
        <th class="excel-num" style="color: var(--accent-green);">RMSE (m)</th>
        <th class="excel-num">95th %ile (m)</th>
        <th class="excel-num">Max Err (m)</th>
        <th class="excel-num">Fail Rate</th>
        <th class="excel-num">Mean GDOP</th>
        <th class="excel-num">Mean VDOP</th>
        <th>95% Bootstrap CI (m)</th>
        <th style="text-align: center;">Rank</th>
      </tr>
    `;

    const results = AppState.comparisonData?.results || [];

    if (results.length === 0) {
      if (countBadge) countBadge.textContent = "0 rows";
      tbody.innerHTML = `
        <tr>
          <td colspan="14" style="text-align: center; padding: 48px 20px;">
            <div style="max-width: 440px; margin: 0 auto;">
              <p style="font-size: 14px; color: var(--text-muted); margin-bottom: 14px;">
                No placement strategies benchmark has been run yet.
              </p>
              <button class="btn btn-primary" onclick="generateBenchmarkAndRender()">
                ⚡ Run All 6 Strategies Benchmark
              </button>
            </div>
          </td>
        </tr>
      `;
      return;
    }

    // Sort by RMSE ascending
    const sorted = [...results].sort((a, b) => (a.rmse || 999) - (b.rmse || 999));

    // Filter by query
    const filtered = sorted.filter((r) => {
      if (!query) return true;
      const str = `${r.strategy_name} ${r.strategy_id} ${r.rmse} ${r.mean_error} ${r.mean_gdop}`.toLowerCase();
      return str.includes(query);
    });

    if (countBadge) countBadge.textContent = `Showing ${filtered.length} of ${sorted.length} strategies`;

    tbody.innerHTML = "";
    filtered.forEach((r, i) => {
      const tr = document.createElement("tr");
      const meanCi = r.mean_ci_95 || [0, 0];
      const rank = i + 1;
      let rankBadge = `<span class="pill-badge" style="font-size: 11px;">#${rank}</span>`;
      if (rank === 1) rankBadge = `<span class="pill-badge" style="background: rgba(245, 158, 11, 0.25); color: #fbbf24; border-color: #f59e0b; font-weight: 700;">★ #1 TOP</span>`;
      else if (rank === 2) rankBadge = `<span class="pill-badge" style="background: rgba(148, 163, 184, 0.25); color: #e2e8f0; border-color: #94a3b8; font-weight: 700;">#2</span>`;

      tr.innerHTML = `
        <td style="text-align: center; color: var(--text-dim);">${i + 1}</td>
        <td style="font-weight: 600; color: var(--accent-cyan);">${r.strategy_name}</td>
        <td class="excel-num">${r.n_anchors}</td>
        <td class="excel-num">${r.noise_sigma.toFixed(2)}</td>
        <td class="excel-num">${r.mean_error.toFixed(4)}</td>
        <td class="excel-num">${r.median_error.toFixed(4)}</td>
        <td class="excel-num" style="font-weight: 700; color: var(--accent-green);">${r.rmse.toFixed(4)}</td>
        <td class="excel-num">${r.p95_error.toFixed(4)}</td>
        <td class="excel-num">${r.max_error.toFixed(4)}</td>
        <td class="excel-num" style="color: ${r.failed_rate_percent > 0 ? 'var(--accent-red)' : 'var(--text-muted)'};">${r.failed_rate_percent.toFixed(1)}%</td>
        <td class="excel-num">${r.mean_gdop.toFixed(2)}</td>
        <td class="excel-num" style="color: ${r.mean_vdop > 10 ? 'var(--accent-orange)' : 'inherit'};">${r.mean_vdop.toFixed(2)}</td>
        <td style="font-family: var(--font-mono); font-size: 11px;">[${meanCi[0].toFixed(3)}, ${meanCi[1].toFixed(3)}]</td>
        <td style="text-align: center;">${rankBadge}</td>
      `;
      tbody.appendChild(tr);
    });
  }
}

// Quick triggers from empty states
async function generateBatchAndRender() {
  await runBatchExperiment();
  renderExcelTable();
}

async function generateBenchmarkAndRender() {
  await runHeadToHeadComparison();
  renderExcelTable();
}

// ==========================================
// Native Microsoft Excel (.xlsx) Export
// ==========================================
function getExcelSamplesDataset() {
  const samples = AppState.currentExperiment?.samples || [];
  return samples.map((s, idx) => ({
    "Target ID": `T${String(s.target_idx !== undefined ? s.target_idx + 1 : idx + 1).padStart(2, "0")}`,
    "Spatial Region": s.region || "interior",
    "True X (m)": Number(s.true_pos[0].toFixed(4)),
    "True Y (m)": Number(s.true_pos[1].toFixed(4)),
    "True Z (m)": Number(s.true_pos[2].toFixed(4)),
    "Est X (m)": Number(s.estimated_pos[0].toFixed(4)),
    "Est Y (m)": Number(s.estimated_pos[1].toFixed(4)),
    "Est Z (m)": Number(s.estimated_pos[2].toFixed(4)),
    "3D Error (m)": Number(s.error_3d.toFixed(4)),
    "Horizontal Error (m)": Number(s.error_horizontal.toFixed(4)),
    "Vertical Error (m)": Number(s.error_vertical.toFixed(4)),
    "GDOP": Number(s.gdop.toFixed(3)),
    "VDOP": Number(s.vdop.toFixed(3)),
    "Convergence": s.success ? "Converged" : "Failed",
  }));
}

function getExcelSummaryDataset() {
  const results = AppState.comparisonData?.results || [];
  const sorted = [...results].sort((a, b) => (a.rmse || 999) - (b.rmse || 999));
  return sorted.map((r, idx) => ({
    "Rank": idx + 1,
    "Strategy Name": r.strategy_name,
    "Strategy ID": r.strategy_id,
    "Anchor Count": r.n_anchors,
    "Noise Sigma (m)": r.noise_sigma,
    "Mean Error (m)": Number(r.mean_error.toFixed(4)),
    "Median Error (m)": Number(r.median_error.toFixed(4)),
    "RMSE (m)": Number(r.rmse.toFixed(4)),
    "Std Dev (m)": Number(r.std_error.toFixed(4)),
    "90th %ile (m)": Number(r.p90_error.toFixed(4)),
    "95th %ile (m)": Number(r.p95_error.toFixed(4)),
    "Max Error (m)": Number(r.max_error.toFixed(4)),
    "Failure Rate (%)": Number(r.failed_rate_percent.toFixed(2)),
    "Mean GDOP": Number(r.mean_gdop.toFixed(3)),
    "Mean VDOP": Number(r.mean_vdop.toFixed(3)),
    "95% CI Low (m)": Number((r.mean_ci_95 ? r.mean_ci_95[0] : 0).toFixed(4)),
    "95% CI High (m)": Number((r.mean_ci_95 ? r.mean_ci_95[1] : 0).toFixed(4)),
  }));
}

function getExcelReplicationMetadata() {
  return [
    { "Parameter": "Room Preset", "Value": AppState.roomId.toUpperCase() },
    { "Parameter": "Room Length (m)", "Value": AppState.roomLength },
    { "Parameter": "Room Width (m)", "Value": AppState.roomWidth },
    { "Parameter": "Room Height (m)", "Value": AppState.roomHeight },
    { "Parameter": "Room Height (ft)", "Value": 9.0 },
    { "Parameter": "Active Strategy", "Value": AppState.strategiesData ? (AppState.strategiesData[AppState.strategyId]?.name || AppState.strategyId) : AppState.strategyId },
    { "Parameter": "Anchor Count (N)", "Value": AppState.anchors.length },
    { "Parameter": "Noise Sigma (m)", "Value": AppState.isNoiseFree ? 0.0 : AppState.noiseSigma },
    { "Parameter": "Random Seed", "Value": AppState.seed },
    { "Parameter": "Export Timestamp", "Value": new Date().toISOString() },
  ];
}

// Download currently active sheet as .xlsx
async function exportExcelActive() {
  if (typeof XLSX === "undefined") {
    alert("SheetJS Excel engine is not loaded.");
    return;
  }

  const wb = XLSX.utils.book_new();

  if (AppState.activeExcelSheet === "samples") {
    let dataset = getExcelSamplesDataset();
    if (dataset.length === 0) {
      const confirmGen = confirm("No target samples generated yet. Run a 35-target evaluation now?");
      if (confirmGen) {
        await runBatchExperiment();
        dataset = getExcelSamplesDataset();
      } else {
        return;
      }
    }
    const ws = XLSX.utils.json_to_sheet(dataset);
    XLSX.utils.book_append_sheet(wb, ws, "Target Samples");
    XLSX.writeFile(wb, `3D_Localization_Target_Samples_${AppState.roomId}_${Date.now()}.xlsx`);
  } else {
    let dataset = getExcelSummaryDataset();
    if (dataset.length === 0) {
      const confirmGen = confirm("No strategy benchmark data generated yet. Run benchmark now?");
      if (confirmGen) {
        await runHeadToHeadComparison();
        dataset = getExcelSummaryDataset();
      } else {
        return;
      }
    }
    const ws = XLSX.utils.json_to_sheet(dataset);
    XLSX.utils.book_append_sheet(wb, ws, "Strategy Summary");
    XLSX.writeFile(wb, `3D_Localization_Strategy_Summary_${AppState.roomId}_${Date.now()}.xlsx`);
  }
}

// Download complete multi-sheet workbook (.xlsx)
async function exportExcelWorkbook() {
  if (typeof XLSX === "undefined") {
    alert("SheetJS Excel engine is not loaded.");
    return;
  }

  let samples = getExcelSamplesDataset();
  let summary = getExcelSummaryDataset();

  if (samples.length === 0) {
    await runBatchExperiment();
    samples = getExcelSamplesDataset();
  }
  if (summary.length === 0) {
    await runHeadToHeadComparison();
    summary = getExcelSummaryDataset();
  }

  const wb = XLSX.utils.book_new();

  // Sheet 1: Target Samples
  if (samples.length > 0) {
    const wsSamples = XLSX.utils.json_to_sheet(samples);
    XLSX.utils.book_append_sheet(wb, wsSamples, "Target Samples");
  }

  // Sheet 2: Strategy Summary
  if (summary.length > 0) {
    const wsSummary = XLSX.utils.json_to_sheet(summary);
    XLSX.utils.book_append_sheet(wb, wsSummary, "Strategy Summary");
  }

  // Sheet 3: Study Configuration & Provenance
  const meta = getExcelReplicationMetadata();
  const wsMeta = XLSX.utils.json_to_sheet(meta);
  XLSX.utils.book_append_sheet(wb, wsMeta, "Replication Config");

  // Sheet 4: Anchor Coordinates
  const anchorCoords = AppState.anchors.map((a, i) => ({
    "Anchor Node": `A${i + 1}`,
    "X (m)": a[0],
    "Y (m)": a[1],
    "Z (m)": a[2],
  }));
  const wsAnchors = XLSX.utils.json_to_sheet(anchorCoords);
  XLSX.utils.book_append_sheet(wb, wsAnchors, "Anchor Coordinates");

  XLSX.writeFile(wb, `3D_Localization_Research_Workbook_${AppState.roomId}_${Date.now()}.xlsx`);
}

// Export active sheet as CSV directly from SheetJS
async function exportCSV() {
  if (typeof XLSX === "undefined") {
    // Fallback to API
    return exportData(AppState.activeExcelSheet === "samples" ? "csv_samples" : "csv_summary");
  }

  let dataset = AppState.activeExcelSheet === "samples" ? getExcelSamplesDataset() : getExcelSummaryDataset();
  if (dataset.length === 0) {
    if (AppState.activeExcelSheet === "samples") await runBatchExperiment();
    else await runHeadToHeadComparison();
    dataset = AppState.activeExcelSheet === "samples" ? getExcelSamplesDataset() : getExcelSummaryDataset();
  }

  const ws = XLSX.utils.json_to_sheet(dataset);
  const csv = XLSX.utils.sheet_to_csv(ws);

  const filename = `localization_${AppState.activeExcelSheet}_${AppState.roomId}_${Date.now()}.csv`;
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// Fallback JSON export
async function exportData(format) {
  const payload = {
    format: format,
    experiment_data: {
      room: {
        id: AppState.roomId,
        length_m: AppState.roomLength,
        width_m: AppState.roomWidth,
        height_m: AppState.roomHeight,
        height_ft: 9.0,
      },
      strategy_id: AppState.strategyId,
      strategy_name: AppState.strategiesData ? (AppState.strategiesData[AppState.strategyId]?.name || "Custom") : "Custom",
      n_anchors: AppState.nAnchors,
      anchors: AppState.anchors,
      target_pos: AppState.targetPos,
      noise_sigma: AppState.isNoiseFree ? 0.0 : AppState.noiseSigma,
      random_seed: AppState.seed,
      samples: AppState.currentExperiment ? AppState.currentExperiment.samples : [],
      results: AppState.comparisonData ? AppState.comparisonData.results : [],
    },
  };

  try {
    const res = await fetch("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const text = await res.text();
    const mime = format === "json" ? "application/json" : "text/csv";
    const ext = format === "json" ? "json" : "csv";
    const filename = `localization_experiment_${AppState.roomId}_${AppState.strategyId}_${Date.now()}.${ext}`;

    const blob = new Blob([text], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch (err) {
    console.error("Export failed:", err);
  }
}
