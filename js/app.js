/* ==========================================================================
   FinSight UI Controller
   Connects live 10,000-row dataset, global filters, interactive funnel,
   Excel-style pivot builder, SQL Lab, dataset explorer, A/B calculator,
   and RICE prioritization matrix.
   ========================================================================== */

(function () {
  "use strict";

  const E = window.FinSightEngine;
  const $ = (id) => document.getElementById(id);

  // Global Application State
  const state = {
    filters: {
      segment: "all",
      channel: "all",
      device: "all",
      experience: "all",
      month: "all",
    },
    filteredRows: E.ALL_ROWS,
    selectedStageIdx: 3, // default to Document Upload bottleneck
    activeSqlId: "q1",
    pivot: {
      row: "segment",
      col: "device",
      metric: "upload_drop",
    },
    table: {
      search: "",
      stageFilter: "all",
      sortCol: "visit_date",
      sortDir: "asc",
      page: 1,
      pageSize: 12,
    },
  };

  const METRIC_DEFS = {
    upload_drop: { label: "Upload Drop-Off %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: true },
    upload_cr: { label: "Upload Conversion %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: false },
    overall_cr: { label: "Overall Filing CR %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: false },
    acct_cr: { label: "Account Creation CR %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: false },
    income_cr: { label: "Income Entry CR %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: false },
    users: { label: "Users (Visited)", fmt: (v) => (v == null ? "—" : v.toLocaleString("en-IN")), invert: false },
    completed: { label: "Completed Filings", fmt: (v) => (v == null ? "—" : v.toLocaleString("en-IN")), invert: false },
    revenue: { label: "Total Revenue (INR)", fmt: (v) => (v == null ? "—" : E.formatINR(v)), invert: false },
    rev_per_user: { label: "Revenue / Visitor (INR)", fmt: (v) => (v == null ? "—" : E.formatINR(v)), invert: false },
    avg_upload_mins: { label: "Avg Upload Time (mins)", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)} m`), invert: true },
    avg_session_mins: { label: "Avg Session Time (mins)", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)} m`), invert: false },
    ticket_rate: { label: "Support Ticket Rate %", fmt: (v) => (v == null ? "—" : `${v.toFixed(1)}%`), invert: true },
  };

  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.remove("show"), 2200);
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function fmtLakhs(inr) {
    if (inr >= 1e5) return `₹${(inr / 1e5).toFixed(2)}L`;
    return E.formatINR(inr);
  }

  /* ---------- Initialize Selects & Controls ---------- */
  function populateSelect(el, items, includeAll, allLabel = "All") {
    el.innerHTML = "";
    if (includeAll) {
      const opt = document.createElement("option");
      opt.value = "all";
      opt.textContent = allLabel;
      el.appendChild(opt);
    }
    items.forEach((it, idx) => {
      const opt = document.createElement("option");
      opt.value = typeof it === "object" ? it.value : String(idx);
      opt.textContent = typeof it === "object" ? it.label : it;
      el.appendChild(opt);
    });
  }

  function initControls() {
    populateSelect($("fSegment"), E.DIMS.segments, true, "All Segments");
    populateSelect($("fChannel"), E.DIMS.channels, true, "All Channels");
    populateSelect($("fDevice"), E.DIMS.devices, true, "All Devices");
    populateSelect($("fExperience"), E.DIMS.experiences, true, "All Filers");
    populateSelect($("fMonth"), E.DIMS.months, true, "All Months");

    const filterBindings = [
      ["fSegment", "segment"],
      ["fChannel", "channel"],
      ["fDevice", "device"],
      ["fExperience", "experience"],
      ["fMonth", "month"],
    ];
    filterBindings.forEach(([id, key]) => {
      $(id).addEventListener("change", (e) => {
        state.filters[key] = e.target.value;
        state.table.page = 1;
        updateAll();
      });
    });

    $("btnResetFilters").addEventListener("click", () => {
      filterBindings.forEach(([id, key]) => {
        state.filters[key] = "all";
        $(id).value = "all";
      });
      state.table.page = 1;
      updateAll();
      showToast("Filters reset to full 10,000-user cohort");
    });

    // Downloads dropdown
    const dd = $("downloadDropdown");
    $("btnDownloads").addEventListener("click", (e) => {
      e.stopPropagation();
      dd.classList.toggle("open");
    });
    document.addEventListener("click", () => dd.classList.remove("open"));
    $("btnPrint").addEventListener("click", () => window.print());

    // Pivot Controls
    const dimOptions = Object.entries(E.DIM_META).map(([k, v]) => ({ value: k, label: v.label }));
    populateSelect($("pivotRow"), dimOptions, false);
    populateSelect($("pivotCol"), [{ value: "none", label: "None (1D Summary)" }, ...dimOptions], false);
    populateSelect(
      $("pivotMetric"),
      Object.entries(METRIC_DEFS).map(([k, v]) => ({ value: k, label: v.label })),
      false
    );
    $("pivotRow").value = state.pivot.row;
    $("pivotCol").value = state.pivot.col;
    $("pivotMetric").value = state.pivot.metric;

    ["pivotRow", "pivotCol", "pivotMetric"].forEach((id) => {
      $(id).addEventListener("change", () => {
        state.pivot.row = $("pivotRow").value;
        state.pivot.col = $("pivotCol").value;
        state.pivot.metric = $("pivotMetric").value;
        document.querySelectorAll(".preset-chip").forEach((b) => b.classList.remove("active"));
        renderPivot();
      });
    });

    document.querySelectorAll(".preset-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".preset-chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.pivot.row = btn.dataset.row;
        state.pivot.col = btn.dataset.col;
        state.pivot.metric = btn.dataset.metric;
        $("pivotRow").value = state.pivot.row;
        $("pivotCol").value = state.pivot.col;
        $("pivotMetric").value = state.pivot.metric;
        renderPivot();
      });
    });

    $("btnExportPivot").addEventListener("click", exportPivotCsv);

    // SQL Lab
    renderSqlSidebar();
    $("btnCopySql").addEventListener("click", () => {
      const q = E.SQL_QUERIES.find((x) => x.id === state.activeSqlId);
      if (navigator.clipboard) {
        navigator.clipboard.writeText(q.sql).then(() => showToast("SQL copied to clipboard"));
      } else {
        showToast("Clipboard unavailable in this browser context");
      }
    });
    $("btnRunSql").addEventListener("click", () => {
      renderSqlPanel(true);
      showToast(`Query executed across ${state.filteredRows.length.toLocaleString("en-IN")} rows`);
    });

    // Dataset Explorer controls
    $("dataSearch").addEventListener("input", (e) => {
      state.table.search = e.target.value.trim().toLowerCase();
      state.table.page = 1;
      renderDatasetTable();
    });
    $("dataStageFilter").addEventListener("change", (e) => {
      state.table.stageFilter = e.target.value;
      state.table.page = 1;
      renderDatasetTable();
    });
    $("btnPrevPage").addEventListener("click", () => {
      if (state.table.page > 1) {
        state.table.page--;
        renderDatasetTable();
      }
    });
    $("btnNextPage").addEventListener("click", () => {
      state.table.page++;
      renderDatasetTable();
    });
    $("btnExportFilteredCsv").addEventListener("click", exportFilteredDatasetCsv);

    // A/B Test Calculator inputs
    ["inMde", "inBase", "inDaily", "inAlpha", "inPower"].forEach((id) => {
      $(id).addEventListener("input", renderABCalculator);
      $(id).addEventListener("change", renderABCalculator);
    });

    // Scroll spy for top nav
    const navLinks = Array.from(document.querySelectorAll(".nav-link"));
    const sections = navLinks.map((a) => document.querySelector(a.getAttribute("href"))).filter(Boolean);
    window.addEventListener("scroll", () => {
      let cur = sections[0]?.id;
      for (const sec of sections) {
        if (sec.getBoundingClientRect().top <= 120) cur = sec.id;
      }
      navLinks.forEach((a) => a.classList.toggle("active", a.getAttribute("href") === `#${cur}`));
    }, { passive: true });
  }

  /* ---------- Master Update ---------- */
  function updateAll() {
    state.filteredRows = E.filterRows(state.filters);
    const n = state.filteredRows.length;
    $("cohortChip").textContent = `${n.toLocaleString("en-IN")} / ${E.ALL_ROWS.length.toLocaleString("en-IN")} users`;

    const f = E.computeFunnel(state.filteredRows);
    renderKPIs(f);
    renderFunnel(f);
    renderStageInspector(f);
    renderBreakdownCharts();
    renderPivot();
    renderSqlPanel(false);
    renderDatasetTable();
  }

  /* ---------- KPIs ---------- */
  function renderKPIs(f) {
    $("kpiVisited").textContent = f.visited.toLocaleString("en-IN");
    const activated = f.stages[2].users;
    const actRate = f.visited > 0 ? (activated / f.visited) * 100 : 0;
    $("kpiVisitedSub").textContent = `${actRate.toFixed(1)}% activated (${activated.toLocaleString("en-IN")})`;
    $("kpiOverallCR").textContent = `${f.overallCR.toFixed(1)}%`;
    $("kpiCompletedSub").textContent = `${f.completed.toLocaleString("en-IN")} filings`;
    $("kpiUploadDrop").textContent = `${f.uploadDropPct.toFixed(1)}%`;
    $("kpiUploadDropSub").textContent = `${f.uploadDrops.toLocaleString("en-IN")} of ${f.stages[2].users.toLocaleString("en-IN")}`;
    $("kpiRevenue").textContent = fmtLakhs(f.totalRev);
    $("kpiArpuSub").textContent = `${E.formatINR(Math.round(f.arpuCompleted))} / filing`;
    $("kpiTicketRate").textContent = `${f.uploadDropTicketRate.toFixed(1)}%`;
    $("kpiUploadMinsSub").textContent = `${f.avgUploadMins.toFixed(1)}m avg upload`;

    const worst = f.stages[f.worstIdx];
    $("heroDropValue").textContent = `${worst.dropPct.toFixed(1)}%`;
    $("heroDropText").innerHTML = `<strong>${worst.dropped.toLocaleString("en-IN")} of ${(worst.users + worst.dropped).toLocaleString("en-IN")}</strong> exit at <strong>${escapeHtml(worst.label)}</strong> — holding overall conversion at <strong>${f.overallCR.toFixed(1)}%</strong>.`;
    $("worstStageBadge").textContent = `Largest drop: ${worst.label} (${worst.dropPct.toFixed(1)}%)`;
  }

  /* ---------- Funnel & Stage Inspector ---------- */
  function renderFunnel(f) {
    const el = $("funnelList");
    el.innerHTML = f.stages.map((s, idx) => {
      const isWorst = idx === f.worstIdx && idx > 0;
      const isSel = idx === state.selectedStageIdx;
      const widthPct = Math.max(s.ofTotal > 0 ? 4 : 0, s.ofTotal);
      const fillCls = isWorst ? "bottleneck-fill" : idx === 5 ? "complete-fill" : "primary";
      const badgeCls = isWorst ? "severe" : s.dropPct >= 25 ? "moderate" : "";
      const rightHtml = idx === 0
        ? `<div class="step-conv">100.0% base</div><span class="drop-badge">entry step</span>`
        : `<div class="step-conv">${s.stepConv.toFixed(1)}% step conv</div><span class="drop-badge ${badgeCls}">−${s.dropped.toLocaleString("en-IN")} (${s.dropPct.toFixed(1)}%)</span>`;
      const actTag = idx === 2 ? `<span class="act-tag" title="First core value action (Activation metric)">ACT</span>` : "";
      return `
        <div class="funnel-row ${isWorst ? "bottleneck" : ""} ${isSel && !isWorst ? "selected" : ""}" data-stage-idx="${idx}" role="button" tabindex="0">
          <div class="funnel-stage-name">
            <strong>${idx + 1}. ${escapeHtml(s.label)}${actTag}</strong>
            <span>${s.ofTotal.toFixed(1)}% of visited</span>
          </div>
          <div class="funnel-track">
            <div class="funnel-fill ${fillCls}" style="width:${widthPct}%">${s.users.toLocaleString("en-IN")}</div>
          </div>
          <div class="funnel-stats">${rightHtml}</div>
        </div>
      `;
    }).join("");

    el.querySelectorAll(".funnel-row").forEach((row) => {
      const handler = () => {
        const idx = Number(row.dataset.stageIdx);
        state.selectedStageIdx = idx === 0 ? 1 : idx;
        renderFunnel(f);
        renderStageInspector(f);
      };
      row.addEventListener("click", handler);
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); handler(); }
      });
    });
  }

  function renderStageInspector(f) {
    const idx = Math.max(1, state.selectedStageIdx);
    const st = f.stages[idx];
    const diag = E.computeStageReasons(state.filteredRows, idx);
    const isWorst = idx === f.worstIdx;

    $("inspectorTitle").textContent = `Drop-Off: ${st.label}`;
    $("inspectorSubtitle").textContent = `${diag.totalDropped.toLocaleString("en-IN")} exited (${st.dropPct.toFixed(1)}% drop)`;

    if (diag.items.length === 0) {
      $("inspectorReasons").innerHTML = `<div style="color:var(--ink-muted); font-size:0.85rem; padding:12px 0;">No drop-offs at this stage for the selected cohort filters.</div>`;
    } else {
      $("inspectorReasons").innerHTML = diag.items.map((it, i) => `
        <div class="reason-row">
          <div class="reason-meta">
            <span class="label">${escapeHtml(it.reason)}</span>
            <span class="val">${it.count.toLocaleString("en-IN")} (${it.pct.toFixed(1)}%) · ${it.ticketRate.toFixed(0)}% tickets</span>
          </div>
          <div class="reason-bar-track">
            <div class="reason-bar-fill ${isWorst && i === 0 ? "danger" : ""}" style="width:${it.pct}%"></div>
          </div>
        </div>
      `).join("");
    }

    $("inspectorStats").innerHTML = `
      <div class="mini-stat">
        <div class="k">Dropped</div>
        <div class="v">${diag.totalDropped.toLocaleString("en-IN")}</div>
      </div>
      <div class="mini-stat">
        <div class="k">Ticket Rate</div>
        <div class="v" style="color:${diag.ticketRate >= 12 ? "var(--danger)" : "var(--ink)"}">${diag.ticketRate.toFixed(1)}%</div>
      </div>
      <div class="mini-stat">
        <div class="k">Avg Session</div>
        <div class="v">${diag.avgSessionMins.toFixed(1)} m</div>
      </div>
    `;
  }

  /* ---------- Breakdown Bar Charts ---------- */
  function renderBarList(containerId, items, maxVal, colorFn, valueFmt, subFmt) {
    const el = $(containerId);
    if (!items.length) {
      el.innerHTML = `<div style="color:var(--ink-muted); font-size:0.84rem;">No data for filter selection.</div>`;
      return;
    }
    el.innerHTML = items.map((it) => {
      const pct = maxVal > 0 ? Math.min(100, (it.metricVal / maxVal) * 100) : 0;
      const clr = colorFn(it);
      return `
        <div class="barchart-row">
          <div class="barchart-label" title="${escapeHtml(it.label)}">${escapeHtml(it.label)}</div>
          <div class="barchart-track">
            <div class="barchart-fill" style="width:${pct}%; background:${clr};"></div>
          </div>
          <div class="barchart-val">${valueFmt(it)}<span>${subFmt(it)}</span></div>
        </div>
      `;
    }).join("");
  }

  function renderBreakdownCharts() {
    const segs = E.groupMetrics(state.filteredRows, "segment")
      .filter((g) => g.visited > 0)
      .sort((a, b) => b.uplDrop - a.uplDrop)
      .map((g) => ({ ...g, metricVal: g.uplDrop }));
    renderBarList(
      "chartSegmentDrop",
      segs,
      75,
      (it) => (it.uplDrop >= 55 ? "var(--danger)" : it.uplDrop >= 46 ? "var(--amber)" : "var(--brand)"),
      (it) => `${it.uplDrop.toFixed(1)}%`,
      (it) => `${it.overallCR.toFixed(1)}% CR`
    );

    const devs = E.groupMetrics(state.filteredRows, "device")
      .filter((g) => g.visited > 0)
      .sort((a, b) => b.uplDrop - a.uplDrop)
      .map((g) => ({ ...g, metricVal: g.uplDrop }));
    renderBarList(
      "chartDeviceDrop",
      devs,
      75,
      (it) => (it.uplDrop >= 55 ? "var(--danger)" : it.uplDrop >= 46 ? "var(--amber)" : "var(--emerald)"),
      (it) => `${it.uplDrop.toFixed(1)}%`,
      (it) => `n=${it.visited.toLocaleString("en-IN")}`
    );

    const exps = E.groupMetrics(state.filteredRows, "experience")
      .filter((g) => g.visited > 0)
      .sort((a, b) => b.uplDrop - a.uplDrop)
      .map((g) => ({ ...g, metricVal: g.uplDrop }));
    renderBarList(
      "chartExperienceDrop",
      exps,
      75,
      (it) => (it.label.startsWith("First") ? "var(--danger)" : "var(--emerald)"),
      (it) => `${it.uplDrop.toFixed(1)}%`,
      (it) => `${it.overallCR.toFixed(1)}% CR`
    );

    const chs = E.groupMetrics(state.filteredRows, "channel")
      .filter((g) => g.visited > 0)
      .sort((a, b) => b.revPerVisitor - a.revPerVisitor)
      .map((g) => ({ ...g, metricVal: g.revPerVisitor }));
    const maxCh = Math.max(100, ...chs.map((x) => x.revPerVisitor));
    renderBarList(
      "chartChannelRev",
      chs,
      maxCh * 1.1,
      (it) => (it.revPerVisitor >= maxCh * 0.75 ? "var(--brand)" : it.revPerVisitor <= maxCh * 0.35 ? "var(--danger)" : "var(--gold)"),
      (it) => E.formatINR(Math.round(it.revPerVisitor)),
      (it) => `${it.overallCR.toFixed(1)}% CR`
    );
  }

  /* ---------- Excel-Style Pivot Table ---------- */
  function heatColor(val, min, max, invert) {
    if (val == null || min === max) return "transparent";
    let t = (val - min) / (max - min);
    t = Math.max(0, Math.min(1, t));
    if (invert) {
      // High = bad (neon coral), Low = good (neon money green)
      if (t >= 0.5) {
        const a = (t - 0.5) * 2 * 0.28 + 0.05;
        return `rgba(255, 77, 109, ${a.toFixed(3)})`;
      }
      const a = (0.5 - t) * 2 * 0.22 + 0.04;
      return `rgba(0, 230, 118, ${a.toFixed(3)})`;
    }
    const a = t * 0.24 + 0.03;
    return `rgba(0, 230, 118, ${a.toFixed(3)})`;
  }

  function renderPivot() {
    const { row, col, metric } = state.pivot;
    const def = METRIC_DEFS[metric];
    const p = E.computePivot(state.filteredRows, row, col, metric);
    const flatVals = p.values.flat().filter((v) => v != null);
    const min = flatVals.length ? Math.min(...flatVals) : 0;
    const max = flatVals.length ? Math.max(...flatVals) : 1;

    const headCols = p.colLabels.map((lbl) => `<th class="num-col">${escapeHtml(lbl)}</th>`).join("");
    const bodyRows = p.rowLabels.map((rl, ri) => {
      const cells = p.values[ri].map((v, ci) => {
        const bg = heatColor(v, min, max, def.invert);
        const cnt = p.counts[ri][ci];
        return `<td class="num-col" style="background:${bg}" title="n = ${cnt.toLocaleString("en-IN")} users">${def.fmt(v)}</td>`;
      }).join("");
      return `<tr><td style="font-weight:600;">${escapeHtml(rl)}</td>${cells}<td class="num-col" style="font-weight:700; background:var(--surface-subtle);">${def.fmt(p.rowTotals[ri])}</td></tr>`;
    }).join("");

    const totalCells = p.colTotals.map((v) => `<td class="num-col">${def.fmt(v)}</td>`).join("");
    const showGrandCol = col !== "none";

    $("pivotTableWrap").innerHTML = `
      <table>
        <thead>
          <tr>
            <th>${escapeHtml(E.DIM_META[row].label)} ${col !== "none" ? `\\ ${escapeHtml(E.DIM_META[col].label)}` : ""}</th>
            ${headCols}
            ${showGrandCol ? `<th class="num-col">Row Total</th>` : `<th class="num-col">Cohort Total</th>`}
          </tr>
        </thead>
        <tbody>
          ${bodyRows}
          <tr class="total-row">
            <td>Grand Total</td>
            ${totalCells}
            <td class="num-col">${def.fmt(p.grandTotal)}</td>
          </tr>
        </tbody>
      </table>
    `;
  }

  function exportPivotCsv() {
    const { row, col, metric } = state.pivot;
    const def = METRIC_DEFS[metric];
    const p = E.computePivot(state.filteredRows, row, col, metric);
    const headers = [E.DIM_META[row].label, ...p.colLabels, "Grand Total"];
    const rows = p.rowLabels.map((rl, ri) => [
      rl,
      ...p.values[ri].map((v) => (v == null ? "" : Number(v.toFixed(2)))),
      p.rowTotals[ri] == null ? "" : Number(p.rowTotals[ri].toFixed(2)),
    ]);
    rows.push(["Grand Total", ...p.colTotals.map((v) => (v == null ? "" : Number(v.toFixed(2)))), p.grandTotal == null ? "" : Number(p.grandTotal.toFixed(2))]);
    E.downloadCSV(`finsight_pivot_${row}_by_${col}_${metric}.csv`, headers, rows);
    showToast(`Exported ${def.label} pivot CSV`);
  }

  /* ---------- SQL Analytics Lab ---------- */
  function highlightSql(sql) {
    let out = escapeHtml(sql);
    const comments = [];
    out = out.replace(/--[^\n]*/g, (m) => {
      comments.push(`<span class="sql-cm">${m}</span>`);
      return `__CM${comments.length - 1}__`;
    });
    const strings = [];
    out = out.replace(/&#39;[^&]*&#39;/g, (m) => {
      strings.push(`<span class="sql-str">${m}</span>`);
      return `__ST${strings.length - 1}__`;
    });
    out = out.replace(/\b(WITH|AS|SELECT|FROM|WHERE|GROUP BY|ORDER BY|UNION ALL|CROSS JOIN|OVER|CASE|WHEN|THEN|END|AND|DESC|NUMERIC|NULLIF)\b/gi, (m) => `<span class="sql-kw">${m}</span>`);
    out = out.replace(/\b(COUNT|SUM|ROUND|AVG|FIRST_VALUE|LAG)\b(?=\s*\()/gi, (m) => `<span class="sql-fn">${m}</span>`);
    out = out.replace(/\b\d+(\.\d+)?\b/g, (m) => `<span class="sql-num">${m}</span>`);
    out = out.replace(/__ST(\d+)__/g, (_, i) => strings[Number(i)]);
    out = out.replace(/__CM(\d+)__/g, (_, i) => comments[Number(i)]);
    return out;
  }

  function renderSqlSidebar() {
    $("sqlSidebar").innerHTML = E.SQL_QUERIES.map((q, i) => `
      <button class="sql-query-btn ${q.id === state.activeSqlId ? "active" : ""}" data-qid="${q.id}">
        <span class="q-num">Query 0${i + 1}</span>
        <span class="q-title">${escapeHtml(q.title)}</span>
      </button>
    `).join("");

    $("sqlSidebar").querySelectorAll(".sql-query-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeSqlId = btn.dataset.qid;
        $("sqlSidebar").querySelectorAll(".sql-query-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderSqlPanel(true);
      });
    });
  }

  function renderSqlPanel(animate) {
    const q = E.SQL_QUERIES.find((x) => x.id === state.activeSqlId) || E.SQL_QUERIES[0];
    $("sqlTitle").textContent = q.title;
    $("sqlQuestion").textContent = q.question;
    $("sqlCode").innerHTML = highlightSql(q.sql);
    $("sqlInsight").innerHTML = `<strong>Takeaway:</strong> ${q.insight}`;
    $("sqlCohortTag").textContent = `${state.filteredRows.length.toLocaleString("en-IN")} rows`;

    const res = q.execute(state.filteredRows);
    const thead = `<tr>${q.columns.map((c, idx) => `<th class="${idx > 0 ? "num-col" : ""}">${escapeHtml(c)}</th>`).join("")}</tr>`;
    const tbody = res.map((row) => {
      const style = row._alert
        ? 'style="background:var(--danger-soft); color:var(--danger); font-weight:700;"'
        : row._good
        ? 'style="background:var(--emerald-soft);"'
        : "";
      const cells = q.columns.map((c, idx) => {
        const val = typeof row[c] === "number" ? row[c].toLocaleString("en-IN") : row[c];
        return `<td class="${idx > 0 ? "num-col" : ""}">${escapeHtml(val)}</td>`;
      }).join("");
      return `<tr ${style}>${cells}</tr>`;
    }).join("");

    const wrap = $("sqlResultWrap");
    wrap.innerHTML = `<table><thead>${thead}</thead><tbody>${tbody}</tbody></table>`;
    if (animate) {
      wrap.style.opacity = "0.5";
      requestAnimationFrame(() => { wrap.style.transition = "opacity 0.22s"; wrap.style.opacity = "1"; });
    }
  }

  /* ---------- Dataset Explorer ---------- */
  const TABLE_COLS = [
    { key: "user_id", label: "User ID", num: false },
    { key: "visit_date", label: "Visit Date", num: false },
    { key: "taxpayer_segment", label: "Segment", num: false },
    { key: "acquisition_channel", label: "Channel", num: false },
    { key: "filing_experience", label: "Experience", num: false },
    { key: "device", label: "Device", num: false },
    { key: "docs_required_count", label: "Docs Req", num: true },
    { key: "drop_off_stage", label: "Outcome / Drop Stage", num: false },
    { key: "drop_off_reason", label: "Drop Reason", num: false },
    { key: "session_duration_mins", label: "Session (m)", num: true },
    { key: "revenue_inr", label: "Revenue (₹)", num: true },
  ];

  function getTableFilteredRows() {
    const q = state.table.search;
    const sf = state.table.stageFilter;
    const out = [];
    for (let i = 0; i < state.filteredRows.length; i++) {
      const r = state.filteredRows[i];
      const dStage = E.DIMS.dropStages[r[11]];
      if (sf !== "all" && dStage !== sf) continue;
      if (q) {
        const hay = `${r[0]} ${E.DIMS.segments[r[4]]} ${E.DIMS.channels[r[3]]} ${E.DIMS.dropReasons[r[12]]}`.toLowerCase();
        if (!hay.includes(q)) continue;
      }
      out.push(r);
    }
    // Sort
    const colKey = state.table.sortCol;
    const dir = state.table.sortDir === "asc" ? 1 : -1;
    const idxMap = {
      user_id: (r) => r[0],
      visit_date: (r) => r[1],
      taxpayer_segment: (r) => E.DIMS.segments[r[4]],
      acquisition_channel: (r) => E.DIMS.channels[r[3]],
      filing_experience: (r) => E.DIMS.experiences[r[5]],
      device: (r) => E.DIMS.devices[r[6]],
      docs_required_count: (r) => r[9],
      drop_off_stage: (r) => E.DIMS.dropStages[r[11]],
      drop_off_reason: (r) => E.DIMS.dropReasons[r[12]],
      session_duration_mins: (r) => r[14],
      revenue_inr: (r) => r[16],
    };
    const getter = idxMap[colKey] || idxMap.visit_date;
    out.sort((a, b) => {
      const va = getter(a);
      const vb = getter(b);
      if (va < vb) return -1 * dir;
      if (va > vb) return 1 * dir;
      return 0;
    });
    return out;
  }

  function renderDatasetTable() {
    const rows = getTableFilteredRows();
    const total = rows.length;
    const pageSize = state.table.pageSize;
    const maxPage = Math.max(1, Math.ceil(total / pageSize));
    if (state.table.page > maxPage) state.table.page = maxPage;
    const start = (state.table.page - 1) * pageSize;
    const slice = rows.slice(start, start + pageSize);

    $("dataCountLabel").textContent = `${total.toLocaleString("en-IN")} rows`;
    $("pageInfo").textContent = total === 0 ? "No matching records" : `Showing ${(start + 1).toLocaleString("en-IN")}–${Math.min(start + pageSize, total).toLocaleString("en-IN")} of ${total.toLocaleString("en-IN")}`;
    $("pageNumLabel").textContent = `Page ${state.table.page} / ${maxPage}`;
    $("btnPrevPage").disabled = state.table.page <= 1;
    $("btnNextPage").disabled = state.table.page >= maxPage;

    const thead = `<tr>${TABLE_COLS.map((c) => {
      const arrow = state.table.sortCol === c.key ? (state.table.sortDir === "asc" ? " ↑" : " ↓") : "";
      return `<th class="sortable ${c.num ? "num-col" : ""}" data-sort="${c.key}">${escapeHtml(c.label)}${arrow}</th>`;
    }).join("")}</tr>`;

    const tbody = slice.map((raw) => {
      const d = E.decodeRow(raw);
      const pillCls = d.drop_off_stage === "Completed" ? "completed" : d.drop_off_stage === "Document Upload" ? "doc-upload" : "other";
      return `
        <tr>
          <td class="mono" style="font-weight:600;">${escapeHtml(d.user_id)}</td>
          <td class="mono">${escapeHtml(d.visit_date)}</td>
          <td>${escapeHtml(d.taxpayer_segment)}</td>
          <td>${escapeHtml(d.acquisition_channel)}</td>
          <td>${escapeHtml(d.filing_experience)}</td>
          <td>${escapeHtml(d.device)}</td>
          <td class="num-col">${d.docs_required_count}</td>
          <td><span class="stage-pill ${pillCls}">${escapeHtml(d.drop_off_stage)}</span></td>
          <td style="color:${d.drop_off_reason === "None" ? "var(--ink-muted)" : "var(--ink)"};">${escapeHtml(d.drop_off_reason)}</td>
          <td class="num-col">${d.session_duration_mins.toFixed(1)}</td>
          <td class="num-col">${d.revenue_inr > 0 ? E.formatINR(d.revenue_inr) : "—"}</td>
        </tr>
      `;
    }).join("");

    const wrap = $("datasetTableWrap");
    wrap.innerHTML = `<table><thead>${thead}</thead><tbody>${tbody || '<tr><td colspan="11" style="text-align:center; padding:24px; color:var(--ink-muted);">No records match your search/filter.</td></tr>'}</tbody></table>`;
    wrap.querySelectorAll("th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.table.sortCol === key) {
          state.table.sortDir = state.table.sortDir === "asc" ? "desc" : "asc";
        } else {
          state.table.sortCol = key;
          state.table.sortDir = "asc";
        }
        renderDatasetTable();
      });
    });
  }

  function exportFilteredDatasetCsv() {
    const rows = getTableFilteredRows();
    const headers = [
      "user_id", "visit_date", "month", "acquisition_channel", "taxpayer_segment",
      "filing_experience", "device", "region_tier", "plan_tier", "docs_required_count",
      "drop_off_stage", "drop_off_reason", "time_to_upload_mins", "session_duration_mins",
      "support_ticket_opened", "revenue_inr",
    ];
    const data = rows.map((r) => {
      const d = E.decodeRow(r);
      return headers.map((h) => (d[h] === null ? "" : d[h]));
    });
    E.downloadCSV(`finsight_filtered_${rows.length}_users.csv`, headers, data);
    showToast(`Exported ${rows.length.toLocaleString("en-IN")} filtered rows`);
  }

  /* ---------- A/B Test Calculator ---------- */
  function renderABCalculator() {
    const baselinePct = parseFloat($("inBase").value);
    const mdePP = parseFloat($("inMde").value);
    const dailyUsers = parseInt($("inDaily").value, 10);
    const alpha = $("inAlpha").value;
    const power = $("inPower").value;

    $("lblMde").textContent = `+${mdePP.toFixed(1)} pp`;
    $("lblBase").textContent = `${baselinePct.toFixed(1)}%`;
    $("lblDaily").textContent = `${dailyUsers.toLocaleString("en-IN")} / day`;

    const fullFunnel = E.computeFunnel(E.ALL_ROWS);
    const downstreamRate = (2100 / 2800) * (1800 / 2100);
    const res = E.calcABTest({
      baselinePct,
      mdePP,
      alpha,
      power,
      dailyUsers,
      splitPct: 100,
      arpuInr: fullFunnel.arpuCompleted,
      downstreamRate,
    });

    $("abPerArm").textContent = res.perArm.toLocaleString("en-IN");
    $("abTotalSample").textContent = `${res.totalSample.toLocaleString("en-IN")} total (50/50 split)`;
    $("abDuration").textContent = `${res.recommendedDays} days`;
    $("abDurationNote").textContent = res.rawDays < 14 ? `${res.rawDays}d raw · min 14d cycle` : `At ${dailyUsers}/day eligible`;
    $("abIncFilings").textContent = `+${res.incFilings.toLocaleString("en-IN")}`;
    $("abNewCR").textContent = `Overall CR: 18.0% → ${res.newOverallCR.toFixed(1)}%`;
    $("abAnnualRev").textContent = fmtLakhs(res.annualRev);
    $("abCohortRev").textContent = `+${fmtLakhs(res.incRev)} per 10k visitors`;
  }

  /* ---------- Impact vs Effort Matrix & RICE Table ---------- */
  const INITIATIVES = [
    { id: "I1", priority: "P0", name: "Personalized Doc Checklist", target: "Document Upload", rice: 94, effort: 2.5, impact: 7.7, filings: 174, color: "#ff4d6d", lx: 0, ly: -23, anchor: "middle" },
    { id: "I2", priority: "P0", name: "PDF Password Helper", target: "Document Upload", rice: 82, effort: 1.5, impact: 5.5, filings: 95, color: "#fbbf24", lx: 0, ly: 26, anchor: "start", ldx: -12 },
    { id: "I3", priority: "P1", name: "Mobile → Desktop Link", target: "Mobile Web Upload", rice: 76, effort: 4.3, impact: 6.4, filings: 138, color: "#34d399", lx: 0, ly: 27, anchor: "middle" },
    { id: "I4", priority: "P1", name: "AIS & Broker CSV Sync", target: "Freelancer / Cap Gains", rice: 69, effort: 7.5, impact: 7.5, filings: 215, color: "#00e676", lx: 0, ly: -25, anchor: "middle" },
    { id: "I5", priority: "P2", name: "Channel Shift: HR / Ref", target: "Top of Funnel", rice: 62, effort: 2.8, impact: 2.8, filings: 82, color: "#94a3b8", lx: 0, ly: -19, anchor: "middle" },
  ];

  function renderRecommendations() {
    const svgW = 540, svgH = 340;
    const padL = 52, padR = 24, padT = 30, padB = 42;
    const plotW = svgW - padL - padR;
    const plotH = svgH - padT - padB;
    const xPos = (eff) => padL + (eff / 10) * plotW;
    const yPos = (imp) => padT + plotH - (imp / 10) * plotH;

    const bubbles = INITIATIVES.map((it) => {
      const cx = xPos(it.effort);
      const cy = yPos(it.impact);
      const r = 10 + (it.filings / 220) * 10;
      const labelX = cx + (it.ldx || 0);
      const labelY = cy + (it.ly || -(r + 6));
      return `
        <g>
          <circle cx="${cx}" cy="${cy}" r="${r}" fill="${it.color}" fill-opacity="0.18" stroke="${it.color}" stroke-width="2" />
          <text x="${cx}" y="${cy + 4}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${it.color}">${it.id}</text>
          <text x="${labelX}" y="${labelY}" text-anchor="${it.anchor || "middle"}" font-family="Plus Jakarta Sans, sans-serif" font-size="9.6" font-weight="700" fill="#ecfdf5">${escapeHtml(it.name)}</text>
        </g>
      `;
    }).join("");

    $("impactMatrix").innerHTML = `
      <svg viewBox="0 0 ${svgW} ${svgH}" width="100%" height="100%" role="img" aria-label="Impact versus Effort Prioritization Matrix">
        <!-- Dark neon quadrant shading -->
        <rect x="${padL}" y="${padT}" width="${plotW/2}" height="${plotH/2}" fill="#00e676" opacity="0.08" />
        <rect x="${padL + plotW/2}" y="${padT}" width="${plotW/2}" height="${plotH/2}" fill="#fbbf24" opacity="0.06" />
        <rect x="${padL}" y="${padT + plotH/2}" width="${plotW/2}" height="${plotH/2}" fill="#111c16" opacity="0.6" />
        <rect x="${padL + plotW/2}" y="${padT + plotH/2}" width="${plotW/2}" height="${plotH/2}" fill="#ff4d6d" opacity="0.06" />

        <!-- Quadrant Labels -->
        <text x="${padL + 10}" y="${padT + 16}" font-size="10" font-weight="700" fill="#00e676" font-family="JetBrains Mono, monospace">QUICK WINS</text>
        <text x="${padL + plotW - 10}" y="${padT + 16}" text-anchor="end" font-size="10" font-weight="700" fill="#fbbf24" font-family="JetBrains Mono, monospace">MAJOR BETS</text>
        <text x="${padL + 10}" y="${padT + plotH - 8}" font-size="10" font-weight="700" fill="#6f8b7c" font-family="JetBrains Mono, monospace">FILL-INS</text>
        <text x="${padL + plotW - 10}" y="${padT + plotH - 8}" text-anchor="end" font-size="10" font-weight="700" fill="#ff4d6d" font-family="JetBrains Mono, monospace">DEPRIORITIZE</text>

        <!-- Grid Lines -->
        <line x1="${padL}" y1="${padT + plotH/2}" x2="${padL + plotW}" y2="${padT + plotH/2}" stroke="#274234" stroke-dasharray="4 4" />
        <line x1="${padL + plotW/2}" y1="${padT}" x2="${padL + plotW/2}" y2="${padT + plotH}" stroke="#274234" stroke-dasharray="4 4" />
        <rect x="${padL}" y="${padT}" width="${plotW}" height="${plotH}" fill="none" stroke="#274234" stroke-width="1" />

        <!-- Axes Labels -->
        <text x="${padL + plotW/2}" y="${svgH - 10}" text-anchor="middle" font-size="11" font-weight="700" fill="#a7c0b3">Effort (Low → High)</text>
        <text x="16" y="${padT + plotH/2}" text-anchor="middle" font-size="11" font-weight="700" fill="#a7c0b3" transform="rotate(-90 16 ${padT + plotH/2})">Impact</text>

        ${bubbles}
      </svg>
    `;

    const rowsHtml = INITIATIVES.map((it) => `
      <tr>
        <td><span class="priority-badge priority-${it.priority.toLowerCase()}">${it.priority}</span></td>
        <td style="font-weight:600;">${it.id}. ${escapeHtml(it.name)}</td>
        <td>${escapeHtml(it.target)}</td>
        <td class="num-col" style="font-weight:700;">${it.rice}</td>
        <td class="num-col" style="color:var(--emerald); font-weight:700;">+${it.filings}</td>
      </tr>
    `).join("");

    $("roadmapTableWrap").innerHTML = `
      <table>
        <thead>
          <tr>
            <th>Pri</th>
            <th>Initiative</th>
            <th>Target Lever</th>
            <th class="num-col">RICE</th>
            <th class="num-col">+Filings/10k</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    `;
  }

  /* ---------- Simulated Experiment Results Readout ---------- */
  function renderExperimentResults() {
    // 14-day simulated 50/50 split above 1,557/arm minimum sample size
    const primary = E.evaluateExperiment({ nC: 1600, xC: 830, nT: 1600, xT: 938 });
    const mismatch = E.evaluateExperiment({ nC: 1600, xC: 45, nT: 1600, xT: 46 });
    const pText = primary.pValue < 0.001 ? "< 0.001" : primary.pValue.toFixed(4);

    $("expMetricsStrip").innerHTML = `
      <div class="exp-mini pass">
        <div class="k">Absolute Lift</div>
        <div class="v">+${primary.absLiftPP.toFixed(1)} pp</div>
        <div class="s">+${primary.relLift.toFixed(1)}% rel · ${primary.pC.toFixed(1)}% → ${primary.pT.toFixed(1)}%</div>
      </div>
      <div class="exp-mini pass">
        <div class="k">p-value (2-tailed)</div>
        <div class="v">${pText}</div>
        <div class="s">z = ${primary.z.toFixed(2)} (α = 0.05)</div>
      </div>
      <div class="exp-mini">
        <div class="k">95% CI (Lift)</div>
        <div class="v" style="font-size:1.05rem;">[+${primary.ciLow.toFixed(1)}, +${primary.ciHigh.toFixed(1)}] pp</div>
        <div class="s">Clears +3.0 pp ship bar</div>
      </div>
      <div class="exp-mini pass">
        <div class="k">Guardrails</div>
        <div class="v">4 / 4 Pass</div>
        <div class="s">No regressions observed</div>
      </div>
    `;

    const rows = [
      { metric: "Upload CR % (Primary)", ctrl: `${primary.pC.toFixed(1)}% (830/1,600)`, trt: `${primary.pT.toFixed(1)}% (938/1,600)`, delta: `+${primary.absLiftPP.toFixed(1)} pp`, stat: `p ${pText}`, status: "SIGNIFICANT", cls: "sig" },
      { metric: "AIS / 26AS Mismatch Rate", ctrl: `${mismatch.pC.toFixed(1)}% (45/1,600)`, trt: `${mismatch.pT.toFixed(1)}% (46/1,600)`, delta: `+${mismatch.absLiftPP.toFixed(1)} pp`, stat: `p = ${mismatch.pValue.toFixed(2)}`, status: "PASS", cls: "pass" },
      { metric: "Support Tickets / 1k Users", ctrl: "91", trt: "73", delta: "−19.8%", stat: "Improved", status: "PASS", cls: "pass" },
      { metric: "Review → Filing CR %", ctrl: "85.5%", trt: "86.1%", delta: "+0.6 pp", stat: "≥ 84% floor", status: "PASS", cls: "pass" },
      { metric: "Median Upload Time", ctrl: "13.4m", trt: "8.9m", delta: "−33.6%", stat: "Faster", status: "PASS", cls: "pass" },
    ];

    $("expResultsTableWrap").innerHTML = `
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            <th class="num-col">Control (A)</th>
            <th class="num-col">Treatment (B)</th>
            <th class="num-col">Delta</th>
            <th class="num-col">Check</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td style="font-weight:600;">${escapeHtml(r.metric)}</td>
              <td class="num-col">${escapeHtml(r.ctrl)}</td>
              <td class="num-col" style="color:var(--brand); font-weight:700;">${escapeHtml(r.trt)}</td>
              <td class="num-col" style="font-weight:700;">${escapeHtml(r.delta)}</td>
              <td class="num-col" style="color:var(--ink-muted);">${escapeHtml(r.stat)}</td>
              <td><span class="status-chip ${r.cls}">${r.status}</span></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  /* ---------- Boot ---------- */
  initControls();
  renderABCalculator();
  renderExperimentResults();
  renderRecommendations();
  updateAll();
})();
