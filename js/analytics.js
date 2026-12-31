/* ==========================================================================
   FinSight Analytics Engine
   Operates live on the 10,000-row dataset loaded from data/dataset.js
   Column indices:
     0:user_id  1:visit_date  2:monthIdx  3:channelIdx  4:segmentIdx
     5:expIdx   6:deviceIdx   7:regionIdx 8:planIdx     9:docsReq
     10:maxStage (0=visited only, 1=acct, 2=income, 3=uploaded, 4=reviewed, 5=completed)
     11:dropStageIdx  12:dropReasonIdx  13:uploadMins (-1 if N/A)
     14:sessionMins   15:ticketOpened   16:revenueInr
   ========================================================================== */

(function () {
  "use strict";

  const DATA = window.FINSIGHT_DATA;
  const DIMS = DATA.dims;
  const ALL_ROWS = DATA.rows;

  const FUNNEL_STAGES = [
    { key: "visited", label: "Visited platform", minStage: 0, dropKey: null },
    { key: "created_account", label: "Created account", minStage: 1, dropKey: "Account Creation" },
    { key: "entered_income", label: "Entered income details", minStage: 2, dropKey: "Income Details" },
    { key: "uploaded_docs", label: "Uploaded documents", minStage: 3, dropKey: "Document Upload" },
    { key: "reviewed_return", label: "Reviewed tax return", minStage: 4, dropKey: "Return Review" },
    { key: "completed_filing", label: "Completed filing", minStage: 5, dropKey: "Final Filing" },
  ];

  const DIM_META = {
    segment: { label: "Taxpayer Segment", col: 4, names: DIMS.segments },
    channel: { label: "Acquisition Channel", col: 3, names: DIMS.channels },
    device: { label: "Device", col: 6, names: DIMS.devices },
    experience: { label: "Filing Experience", col: 5, names: DIMS.experiences },
    region: { label: "Region Tier", col: 7, names: DIMS.regions },
    plan: { label: "Plan Tier", col: 8, names: DIMS.plans },
    month: { label: "Month (AY 26-27)", col: 2, names: DIMS.months },
  };

  function filterRows(filters) {
    return ALL_ROWS.filter((r) => {
      if (filters.segment !== "all" && r[4] !== Number(filters.segment)) return false;
      if (filters.channel !== "all" && r[3] !== Number(filters.channel)) return false;
      if (filters.device !== "all" && r[6] !== Number(filters.device)) return false;
      if (filters.experience !== "all" && r[5] !== Number(filters.experience)) return false;
      if (filters.month !== "all" && r[2] !== Number(filters.month)) return false;
      return true;
    });
  }

  function computeFunnel(rows) {
    const counts = [0, 0, 0, 0, 0, 0];
    let totalRev = 0;
    let totalTickets = 0;
    let uploadDropTickets = 0;
    let uploadDropCount = 0;
    let uploadMinsSum = 0;
    let uploadMinsN = 0;

    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const ms = r[10];
      for (let s = 0; s <= ms; s++) counts[s]++;
      totalRev += r[16];
      totalTickets += r[15];
      if (r[11] === 2) { // Document Upload drop
        uploadDropCount++;
        uploadDropTickets += r[15];
      }
      if (r[13] >= 0) {
        uploadMinsSum += r[13];
        uploadMinsN++;
      }
    }

    const stages = FUNNEL_STAGES.map((st, idx) => {
      const users = counts[idx];
      const prev = idx === 0 ? users : counts[idx - 1];
      const dropped = idx === 0 ? 0 : prev - users;
      const stepConv = prev > 0 ? (users / prev) * 100 : 0;
      const dropPct = idx === 0 ? 0 : prev > 0 ? (dropped / prev) * 100 : 0;
      const ofTotal = counts[0] > 0 ? (users / counts[0]) * 100 : 0;
      return {
        idx,
        key: st.key,
        label: st.label,
        dropKey: st.dropKey,
        users,
        dropped,
        stepConv,
        dropPct,
        ofTotal,
      };
    });

    // Identify worst drop-off stage (excluding step 0)
    let worstIdx = 1;
    for (let i = 2; i < stages.length; i++) {
      if (stages[i].dropPct > stages[worstIdx].dropPct) worstIdx = i;
    }

    const completed = counts[5];
    const visited = counts[0];
    return {
      stages,
      worstIdx,
      visited,
      completed,
      overallCR: visited > 0 ? (completed / visited) * 100 : 0,
      uploadDropPct: stages[3].dropPct,
      uploadDrops: stages[3].dropped,
      totalRev,
      arpuCompleted: completed > 0 ? totalRev / completed : 0,
      totalTickets,
      ticketRate: visited > 0 ? (totalTickets / visited) * 100 : 0,
      uploadDropTicketRate: uploadDropCount > 0 ? (uploadDropTickets / uploadDropCount) * 100 : 0,
      avgUploadMins: uploadMinsN > 0 ? uploadMinsSum / uploadMinsN : 0,
    };
  }

  function computeStageReasons(rows, stageIdx) {
    // stageIdx: 1..5 maps to dropStageIdx 0..4
    const targetDropIdx = stageIdx - 1;
    const counts = new Map();
    const tickets = new Map();
    let totalDropped = 0;
    let totalTickets = 0;
    let sessionSum = 0;

    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (r[11] === targetDropIdx) {
        totalDropped++;
        sessionSum += r[14];
        const rName = DIMS.dropReasons[r[12]];
        counts.set(rName, (counts.get(rName) || 0) + 1);
        if (r[15] === 1) {
          totalTickets++;
          tickets.set(rName, (tickets.get(rName) || 0) + 1);
        }
      }
    }

    const items = Array.from(counts.entries())
      .map(([reason, count]) => ({
        reason,
        count,
        pct: totalDropped > 0 ? (count / totalDropped) * 100 : 0,
        tickets: tickets.get(reason) || 0,
        ticketRate: count > 0 ? ((tickets.get(reason) || 0) / count) * 100 : 0,
      }))
      .sort((a, b) => b.count - a.count);

    return {
      totalDropped,
      totalTickets,
      ticketRate: totalDropped > 0 ? (totalTickets / totalDropped) * 100 : 0,
      avgSessionMins: totalDropped > 0 ? sessionSum / totalDropped : 0,
      items,
    };
  }

  function groupMetrics(rows, dimKey) {
    const meta = DIM_META[dimKey];
    const col = meta.col;
    const map = new Map();
    meta.names.forEach((name, idx) => {
      map.set(idx, {
        label: name,
        visited: 0,
        acct: 0,
        inc: 0,
        upl: 0,
        rev: 0,
        fil: 0,
        revenue: 0,
        tickets: 0,
        uploadMinsSum: 0,
        uploadMinsN: 0,
        sessionSum: 0,
      });
    });

    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const b = map.get(r[col]);
      if (!b) continue;
      b.visited++;
      if (r[10] >= 1) b.acct++;
      if (r[10] >= 2) b.inc++;
      if (r[10] >= 3) b.upl++;
      if (r[10] >= 4) b.rev++;
      if (r[10] >= 5) b.fil++;
      b.revenue += r[16];
      b.tickets += r[15];
      b.sessionSum += r[14];
      if (r[13] >= 0) {
        b.uploadMinsSum += r[13];
        b.uploadMinsN++;
      }
    }

    return Array.from(map.values()).map((b) => ({
      ...b,
      acctCR: b.visited ? (b.acct / b.visited) * 100 : 0,
      incCR: b.acct ? (b.inc / b.acct) * 100 : 0,
      uplCR: b.inc ? (b.upl / b.inc) * 100 : 0,
      uplDrop: b.inc ? (1 - b.upl / b.inc) * 100 : 0,
      overallCR: b.visited ? (b.fil / b.visited) * 100 : 0,
      revPerVisitor: b.visited ? b.revenue / b.visited : 0,
      ticketRate: b.visited ? (b.tickets / b.visited) * 100 : 0,
      avgSession: b.visited ? b.sessionSum / b.visited : 0,
      avgUpload: b.uploadMinsN ? b.uploadMinsSum / b.uploadMinsN : 0,
    }));
  }

  function makeBucket() {
    return {
      visited: 0, acct: 0, inc: 0, upl: 0, rev: 0, fil: 0,
      revenue: 0, tickets: 0, sessionSum: 0, uploadMinsSum: 0, uploadMinsN: 0,
    };
  }

  function addRowToBucket(b, r) {
    b.visited++;
    if (r[10] >= 1) b.acct++;
    if (r[10] >= 2) b.inc++;
    if (r[10] >= 3) b.upl++;
    if (r[10] >= 4) b.rev++;
    if (r[10] >= 5) b.fil++;
    b.revenue += r[16];
    b.tickets += r[15];
    b.sessionSum += r[14];
    if (r[13] >= 0) {
      b.uploadMinsSum += r[13];
      b.uploadMinsN++;
    }
  }

  function evalMetric(b, metricKey) {
    switch (metricKey) {
      case "users": return b.visited;
      case "completed": return b.fil;
      case "acct_cr": return b.visited ? (b.acct / b.visited) * 100 : null;
      case "income_cr": return b.acct ? (b.inc / b.acct) * 100 : null;
      case "upload_cr": return b.inc ? (b.upl / b.inc) * 100 : null;
      case "upload_drop": return b.inc ? (1 - b.upl / b.inc) * 100 : null;
      case "overall_cr": return b.visited ? (b.fil / b.visited) * 100 : null;
      case "revenue": return b.revenue;
      case "rev_per_user": return b.visited ? b.revenue / b.visited : null;
      case "avg_upload_mins": return b.uploadMinsN ? b.uploadMinsSum / b.uploadMinsN : null;
      case "avg_session_mins": return b.visited ? b.sessionSum / b.visited : null;
      case "ticket_rate": return b.visited ? (b.tickets / b.visited) * 100 : null;
      default: return b.visited;
    }
  }

  function computePivot(rows, rowDim, colDim, metricKey) {
    const rMeta = DIM_META[rowDim];
    const cMeta = colDim === "none" ? null : DIM_META[colDim];
    const colLabels = cMeta ? cMeta.names : ["All Filtered Users"];

    const matrix = rMeta.names.map(() => colLabels.map(() => makeBucket()));
    const rowTotals = rMeta.names.map(() => makeBucket());
    const colTotals = colLabels.map(() => makeBucket());
    const grand = makeBucket();

    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const ri = r[rMeta.col];
      const ci = cMeta ? r[cMeta.col] : 0;
      addRowToBucket(matrix[ri][ci], r);
      addRowToBucket(rowTotals[ri], r);
      addRowToBucket(colTotals[ci], r);
      addRowToBucket(grand, r);
    }

    return {
      rowLabels: rMeta.names,
      colLabels,
      values: matrix.map((row) => row.map((b) => evalMetric(b, metricKey))),
      counts: matrix.map((row) => row.map((b) => b.visited)),
      rowTotals: rowTotals.map((b) => evalMetric(b, metricKey)),
      colTotals: colTotals.map((b) => evalMetric(b, metricKey)),
      grandTotal: evalMetric(grand, metricKey),
    };
  }

  // Exact two-proportion z-test sample size calculator
  function calcABTest({ baselinePct, mdePP, alpha, power, dailyUsers, splitPct, arpuInr, downstreamRate }) {
    const p0 = baselinePct / 100;
    const p1 = Math.min(0.99, Math.max(0.01, p0 + mdePP / 100));
    const pBar = (p0 + p1) / 2;

    const zAlphaMap = { "0.10": 1.6449, "0.05": 1.96, "0.01": 2.5758 };
    const zBetaMap = { "0.80": 0.8416, "0.85": 1.0364, "0.90": 1.2816, "0.95": 1.6449 };
    const zA = zAlphaMap[String(alpha)] || 1.96;
    const zB = zBetaMap[String(power)] || 0.8416;

    const num = Math.pow(
      zA * Math.sqrt(2 * pBar * (1 - pBar)) + zB * Math.sqrt(p0 * (1 - p0) + p1 * (1 - p1)),
      2
    );
    const den = Math.pow(p1 - p0, 2);
    const perArm = den > 0 ? Math.ceil(num / den) : 0;
    const totalSample = perArm * 2;
    const effectiveDaily = Math.max(1, dailyUsers * (splitPct / 100));
    const rawDays = Math.ceil(totalSample / effectiveDaily);
    const recommendedDays = Math.max(14, rawDays);

    // Per 10,000 visitors impact (5,400 reach upload stage in baseline)
    const eligiblePer10k = 5400;
    const incUploads = Math.round(eligiblePer10k * (p1 - p0));
    const incFilings = Math.round(incUploads * downstreamRate);
    const incRev = Math.round(incFilings * arpuInr);

    // Annualized projection (assume 12× cohort = 120k visitors/season)
    const annualFilings = incFilings * 12;
    const annualRev = incRev * 12;

    return {
      p0: p0 * 100,
      p1: p1 * 100,
      relLift: p0 > 0 ? ((p1 - p0) / p0) * 100 : 0,
      perArm,
      totalSample,
      rawDays,
      recommendedDays,
      incUploads,
      incFilings,
      incRev,
      annualFilings,
      annualRev,
      newOverallCR: (1800 + incFilings) / 100,
    };
  }

  // Live SQL Query Definitions (mirrored directly in sql/finsight_queries.sql)
  const SQL_QUERIES = [
    {
      id: "q1",
      title: "Funnel Conversion & Drop-Off",
      question: "Which step drops the most users?",
      insight: "<strong>Document Upload</strong> drops <strong>48.1%</strong> (2,600 of 5,400) — nearly 20 pp worse than any other stage.",
      sql: `WITH stage_counts AS (
  SELECT
    COUNT(*)              AS visited_platform,
    SUM(created_account)  AS created_account,
    SUM(entered_income)   AS entered_income,
    SUM(uploaded_docs)    AS uploaded_docs,
    SUM(reviewed_return)  AS reviewed_return,
    SUM(completed_filing) AS completed_filing
  FROM tax_filing_funnel
),
unpivoted AS (
  SELECT 1 AS ord, '1. Visited Platform' AS stage, visited_platform AS users FROM stage_counts
  UNION ALL SELECT 2, '2. Created Account',       created_account  FROM stage_counts
  UNION ALL SELECT 3, '3. Entered Income Details', entered_income  FROM stage_counts
  UNION ALL SELECT 4, '4. Uploaded Documents',    uploaded_docs    FROM stage_counts
  UNION ALL SELECT 5, '5. Reviewed Tax Return',   reviewed_return  FROM stage_counts
  UNION ALL SELECT 6, '6. Completed Filing',      completed_filing FROM stage_counts
)
SELECT
  stage,
  users,
  ROUND(100.0 * users / FIRST_VALUE(users) OVER (ORDER BY ord), 1) AS pct_of_visited,
  LAG(users) OVER (ORDER BY ord) - users                           AS users_dropped,
  ROUND(100.0 * users / NULLIF(LAG(users) OVER (ORDER BY ord), 0), 1) AS step_conv_pct,
  ROUND(100.0 * (1 - users::numeric / LAG(users) OVER (ORDER BY ord)), 1) AS stage_dropoff_pct
FROM unpivoted
ORDER BY ord;`,
      columns: ["stage", "users", "pct_of_visited", "users_dropped", "step_conv_pct", "stage_dropoff_pct"],
      execute(rows) {
        const f = computeFunnel(rows);
        return f.stages.map((s, i) => ({
          stage: `${i + 1}. ${s.label}`,
          users: s.users,
          pct_of_visited: `${s.ofTotal.toFixed(1)}%`,
          users_dropped: i === 0 ? "—" : s.dropped,
          step_conv_pct: i === 0 ? "100.0%" : `${s.stepConv.toFixed(1)}%`,
          stage_dropoff_pct: i === 0 ? "0.0%" : `${s.dropPct.toFixed(1)}%`,
          _alert: i === f.worstIdx,
        }));
      },
    },
    {
      id: "q2",
      title: "Upload Drop-Off by Segment",
      question: "Which segments drop hardest at upload?",
      insight: "Freelancers (<strong>61.1%</strong>), Capital Gains (<strong>56.9%</strong>), and Business Owners (<strong>56.1%</strong>) lead upload drop-offs.",
      sql: `SELECT
  taxpayer_segment,
  COUNT(*)                                    AS total_users,
  SUM(entered_income)                         AS reached_upload,
  SUM(uploaded_docs)                          AS completed_upload,
  SUM(entered_income) - SUM(uploaded_docs)    AS upload_dropouts,
  ROUND(100.0 * (1 - SUM(uploaded_docs)::numeric
        / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
  ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1) AS overall_cr_pct,
  SUM(revenue_inr)                            AS total_revenue_inr
FROM tax_filing_funnel
GROUP BY taxpayer_segment
ORDER BY upload_dropoff_pct DESC;`,
      columns: ["taxpayer_segment", "total_users", "reached_upload", "completed_upload", "upload_dropouts", "upload_dropoff_pct", "overall_cr_pct", "total_revenue_inr"],
      execute(rows) {
        return groupMetrics(rows, "segment")
          .sort((a, b) => b.uplDrop - a.uplDrop)
          .map((g) => ({
            taxpayer_segment: g.label,
            total_users: g.visited,
            reached_upload: g.inc,
            completed_upload: g.upl,
            upload_dropouts: g.inc - g.upl,
            upload_dropoff_pct: `${g.uplDrop.toFixed(1)}%`,
            overall_cr_pct: `${g.overallCR.toFixed(1)}%`,
            total_revenue_inr: formatINR(g.revenue),
            _alert: g.uplDrop >= 55,
          }));
      },
    },
    {
      id: "q3",
      title: "Upload Drop Root Causes",
      question: "Why do users abandon uploads?",
      insight: "<strong>Unclear required docs</strong> drives <strong>42.6%</strong> (1,107) of upload drops; <strong>18.1%</strong> open support tickets.",
      sql: `SELECT
  drop_off_reason,
  COUNT(*)                                           AS users_dropped,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_of_drops_pct,
  SUM(support_ticket_opened)                         AS tickets_opened,
  ROUND(100.0 * SUM(support_ticket_opened)
        / COUNT(*), 1)                               AS ticket_rate_pct
FROM tax_filing_funnel
WHERE drop_off_stage = 'Document Upload'
GROUP BY drop_off_reason
ORDER BY users_dropped DESC;`,
      columns: ["drop_off_reason", "users_dropped", "share_of_drops_pct", "tickets_opened", "ticket_rate_pct"],
      execute(rows) {
        const res = computeStageReasons(rows, 3);
        return res.items.map((x, idx) => ({
          drop_off_reason: x.reason,
          users_dropped: x.count,
          share_of_drops_pct: `${x.pct.toFixed(1)}%`,
          tickets_opened: x.tickets,
          ticket_rate_pct: `${x.ticketRate.toFixed(1)}%`,
          _alert: idx === 0,
        }));
      },
    },
    {
      id: "q4",
      title: "First-Time vs. Returning Gap",
      question: "Do new filers drop harder?",
      insight: "First-Time Filers drop <strong>15.2 pp more</strong> at upload than Returning Filers — backing the checklist fix.",
      sql: `SELECT
  filing_experience,
  COUNT(*)                                      AS visited,
  SUM(entered_income)                           AS entered_income,
  SUM(uploaded_docs)                            AS uploaded_docs,
  ROUND(100.0 * (1 - SUM(uploaded_docs)::numeric
        / NULLIF(SUM(entered_income), 0)), 1)   AS upload_dropoff_pct,
  ROUND(100.0 * SUM(completed_filing)/COUNT(*), 1) AS overall_cr_pct,
  ROUND(AVG(CASE WHEN uploaded_docs = 1
            THEN time_to_upload_mins END), 1)   AS avg_upload_mins
FROM tax_filing_funnel
GROUP BY filing_experience
ORDER BY upload_dropoff_pct DESC;`,
      columns: ["filing_experience", "visited", "entered_income", "uploaded_docs", "upload_dropoff_pct", "overall_cr_pct", "avg_upload_mins"],
      execute(rows) {
        return groupMetrics(rows, "experience")
          .sort((a, b) => b.uplDrop - a.uplDrop)
          .map((g, i) => ({
            filing_experience: g.label,
            visited: g.visited,
            entered_income: g.inc,
            uploaded_docs: g.upl,
            upload_dropoff_pct: `${g.uplDrop.toFixed(1)}%`,
            overall_cr_pct: `${g.overallCR.toFixed(1)}%`,
            avg_upload_mins: `${g.avgUpload.toFixed(1)} m`,
            _alert: i === 0,
          }));
      },
    },
    {
      id: "q5",
      title: "Device × Experience Matrix",
      question: "Where is mobile friction worst?",
      insight: "<strong>Mobile Web × First-Time</strong> hits <strong>67.7%</strong> upload drop-off (just <strong>7.4%</strong> overall CR).",
      sql: `SELECT
  device,
  filing_experience,
  COUNT(*)                                      AS users,
  ROUND(100.0 * (1 - SUM(uploaded_docs)::numeric
        / NULLIF(SUM(entered_income), 0)), 1)   AS upload_dropoff_pct,
  ROUND(100.0 * SUM(completed_filing)/COUNT(*), 1) AS overall_cr_pct,
  ROUND(AVG(CASE WHEN uploaded_docs = 1
            THEN time_to_upload_mins END), 1)   AS avg_upload_mins
FROM tax_filing_funnel
GROUP BY device, filing_experience
ORDER BY upload_dropoff_pct DESC;`,
      columns: ["device", "filing_experience", "users", "upload_dropoff_pct", "overall_cr_pct", "avg_upload_mins"],
      execute(rows) {
        const out = [];
        const map = new Map();
        rows.forEach((r) => {
          const key = `${r[6]}|${r[5]}`;
          if (!map.has(key)) map.set(key, { dev: DIMS.devices[r[6]], exp: DIMS.experiences[r[5]], b: makeBucket() });
          addRowToBucket(map.get(key).b, r);
        });
        map.forEach((v) => {
          const drop = v.b.inc ? (1 - v.b.upl / v.b.inc) * 100 : 0;
          const ocr = v.b.visited ? (v.b.fil / v.b.visited) * 100 : 0;
          const avgU = v.b.uploadMinsN ? v.b.uploadMinsSum / v.b.uploadMinsN : 0;
          out.push({
            device: v.dev,
            filing_experience: v.exp,
            users: v.b.visited,
            upload_dropoff_pct: `${drop.toFixed(1)}%`,
            overall_cr_pct: `${ocr.toFixed(1)}%`,
            avg_upload_mins: `${avgU.toFixed(1)} m`,
            _dropNum: drop,
            _alert: drop >= 60,
          });
        });
        return out.sort((a, b) => b._dropNum - a._dropNum);
      },
    },
    {
      id: "q6",
      title: "Channel Quality & Revenue",
      question: "Which channels earn the most per visitor?",
      insight: "<strong>Employer Partner</strong> and <strong>Referral</strong> dominate revenue per visitor over Social/Content.",
      sql: `SELECT
  acquisition_channel,
  COUNT(*)                                      AS visited,
  ROUND(100.0 * SUM(created_account)/COUNT(*), 1) AS acct_cr_pct,
  ROUND(100.0 * (1 - SUM(uploaded_docs)::numeric
        / NULLIF(SUM(entered_income), 0)), 1)   AS upload_dropoff_pct,
  SUM(completed_filing)                         AS completed_filings,
  ROUND(100.0 * SUM(completed_filing)/COUNT(*), 1) AS overall_cr_pct,
  SUM(revenue_inr)                              AS total_revenue_inr,
  ROUND(SUM(revenue_inr)::numeric / COUNT(*), 0) AS rev_per_visitor_inr
FROM tax_filing_funnel
GROUP BY acquisition_channel
ORDER BY rev_per_visitor_inr DESC;`,
      columns: ["acquisition_channel", "visited", "acct_cr_pct", "upload_dropoff_pct", "completed_filings", "overall_cr_pct", "total_revenue_inr", "rev_per_visitor_inr"],
      execute(rows) {
        return groupMetrics(rows, "channel")
          .sort((a, b) => b.revPerVisitor - a.revPerVisitor)
          .map((g, idx) => ({
            acquisition_channel: g.label,
            visited: g.visited,
            acct_cr_pct: `${g.acctCR.toFixed(1)}%`,
            upload_dropoff_pct: `${g.uplDrop.toFixed(1)}%`,
            completed_filings: g.fil,
            overall_cr_pct: `${g.overallCR.toFixed(1)}%`,
            total_revenue_inr: formatINR(g.revenue),
            rev_per_visitor_inr: formatINR(Math.round(g.revPerVisitor)),
            _good: idx === 0,
          }));
      },
    },
    {
      id: "q7",
      title: "Seasonality Trend (Apr–Jul)",
      question: "How does demand shift into July?",
      insight: "<strong>July</strong> drives ~44% of season traffic — ship fixes before June to catch peak intent.",
      sql: `SELECT
  month,
  COUNT(*)                                      AS visited,
  ROUND(100.0 * SUM(created_account)/COUNT(*), 1) AS acct_cr_pct,
  ROUND(100.0 * (1 - SUM(uploaded_docs)::numeric
        / NULLIF(SUM(entered_income), 0)), 1)   AS upload_dropoff_pct,
  SUM(completed_filing)                         AS completed_filings,
  ROUND(100.0 * SUM(completed_filing)/COUNT(*), 1) AS overall_cr_pct,
  SUM(revenue_inr)                              AS total_revenue_inr
FROM tax_filing_funnel
GROUP BY month
ORDER BY month;`,
      columns: ["month", "visited", "acct_cr_pct", "upload_dropoff_pct", "completed_filings", "overall_cr_pct", "total_revenue_inr"],
      execute(rows) {
        return groupMetrics(rows, "month").map((g) => ({
          month: g.label,
          visited: g.visited,
          acct_cr_pct: `${g.acctCR.toFixed(1)}%`,
          upload_dropoff_pct: `${g.uplDrop.toFixed(1)}%`,
          completed_filings: g.fil,
          overall_cr_pct: `${g.overallCR.toFixed(1)}%`,
          total_revenue_inr: formatINR(g.revenue),
        }));
      },
    },
    {
      id: "q8",
      title: "Revenue Opportunity Sizing",
      question: "What does +5/+10/+15 pp Upload CR unlock?",
      insight: "A conservative <strong>+5 pp lift</strong> unlocks <strong>+174 filings</strong> and <strong>+₹1.57L</strong> per 10k visitors.",
      sql: `WITH base AS (
  SELECT
    SUM(entered_income)                                    AS n_eligible,
    SUM(uploaded_docs)                                     AS curr_uploaded,
    SUM(reviewed_return)::numeric / SUM(uploaded_docs)     AS review_rate,
    SUM(completed_filing)::numeric / SUM(reviewed_return)  AS file_rate,
    SUM(revenue_inr)::numeric / SUM(completed_filing)      AS arpu_inr
  FROM tax_filing_funnel
),
scenarios AS (
  SELECT 5.0 AS lift_pp, 'Conservative (+5 pp)' AS scenario
  UNION ALL SELECT 10.0, 'Base Case (+10 pp)'
  UNION ALL SELECT 15.0, 'Upside (+15 pp)'
)
SELECT
  s.scenario,
  ROUND(100.0 * b.curr_uploaded / b.n_eligible, 1) AS base_upload_cr_pct,
  ROUND(100.0 * b.curr_uploaded / b.n_eligible + s.lift_pp, 1) AS target_upload_cr_pct,
  ROUND(b.n_eligible * (s.lift_pp / 100.0), 0) AS inc_uploads,
  ROUND(b.n_eligible * (s.lift_pp / 100.0) * b.review_rate * b.file_rate, 0) AS inc_filings,
  ROUND(b.n_eligible * (s.lift_pp / 100.0) * b.review_rate * b.file_rate * b.arpu_inr, 0) AS inc_rev_inr
FROM base b CROSS JOIN scenarios s;`,
      columns: ["scenario", "base_upload_cr_pct", "target_upload_cr_pct", "inc_uploads", "inc_filings", "inc_rev_inr"],
      execute(rows) {
        const f = computeFunnel(rows);
        const eligible = f.stages[2].users;
        const currUploaded = f.stages[3].users;
        const reviewed = f.stages[4].users;
        const completed = f.stages[5].users;
        const baseCR = eligible ? (currUploaded / eligible) * 100 : 0;
        const reviewRate = currUploaded ? reviewed / currUploaded : 0;
        const fileRate = reviewed ? completed / reviewed : 0;
        const arpu = f.arpuCompleted;
        return [
          { scenario: "Conservative (+5 pp)", lift: 5 },
          { scenario: "Base Case (+10 pp)", lift: 10 },
          { scenario: "Upside (+15 pp)", lift: 15 },
        ].map((s, idx) => {
          const incU = Math.round(eligible * (s.lift / 100));
          const incF = Math.round(incU * reviewRate * fileRate);
          const incR = Math.round(incF * arpu);
          return {
            scenario: s.scenario,
            base_upload_cr_pct: `${baseCR.toFixed(1)}%`,
            target_upload_cr_pct: `${Math.min(100, baseCR + s.lift).toFixed(1)}%`,
            inc_uploads: `+${incU.toLocaleString("en-IN")}`,
            inc_filings: `+${incF.toLocaleString("en-IN")}`,
            inc_rev_inr: `+${formatINR(incR)}`,
            _good: idx === 1,
          };
        });
      },
    },
  ];

  function formatINR(n) {
    return "₹" + Math.round(n || 0).toLocaleString("en-IN");
  }

  function decodeRow(r) {
    return {
      user_id: r[0],
      visit_date: r[1],
      month: DIMS.months[r[2]],
      acquisition_channel: DIMS.channels[r[3]],
      taxpayer_segment: DIMS.segments[r[4]],
      filing_experience: DIMS.experiences[r[5]],
      device: DIMS.devices[r[6]],
      region_tier: DIMS.regions[r[7]],
      plan_tier: DIMS.plans[r[8]],
      docs_required_count: r[9],
      max_stage: r[10],
      drop_off_stage: DIMS.dropStages[r[11]],
      drop_off_reason: DIMS.dropReasons[r[12]],
      time_to_upload_mins: r[13] < 0 ? null : r[13],
      session_duration_mins: r[14],
      support_ticket_opened: r[15],
      revenue_inr: r[16],
    };
  }

  function downloadCSV(filename, headers, rowsArray) {
    const esc = (v) => {
      const s = v === null || v === undefined ? "" : String(v);
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [headers.map(esc).join(",")];
    for (let i = 0; i < rowsArray.length; i++) {
      lines.push(rowsArray[i].map(esc).join(","));
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // Accurate normal CDF via Abramowitz & Stegun erfc approximation
  function normalCDF(x) {
    const t = 1 / (1 + 0.2316419 * Math.abs(x));
    const d = 0.3989422804014327 * Math.exp(-0.5 * x * x);
    const p = d * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return x > 0 ? 1 - p : p;
  }

  // Two-proportion z-test readout for simulated post-experiment analysis
  function evaluateExperiment({ nC, xC, nT, xT }) {
    const pC = xC / nC;
    const pT = xT / nT;
    const diff = pT - pC;
    const relLift = pC > 0 ? (diff / pC) * 100 : 0;

    // Pooled SE for hypothesis test (H0: pT == pC)
    const pPool = (xC + xT) / (nC + nT);
    const sePool = Math.sqrt(pPool * (1 - pPool) * (1 / nC + 1 / nT));
    const z = sePool > 0 ? diff / sePool : 0;
    const pValue = 2 * (1 - normalCDF(Math.abs(z)));

    // Unpooled SE for 95% confidence interval on lift
    const seDiff = Math.sqrt((pC * (1 - pC)) / nC + (pT * (1 - pT)) / nT);
    const ciLow = (diff - 1.96 * seDiff) * 100;
    const ciHigh = (diff + 1.96 * seDiff) * 100;

    return {
      nC, xC, nT, xT,
      pC: pC * 100,
      pT: pT * 100,
      absLiftPP: diff * 100,
      relLift,
      z,
      pValue,
      ciLow,
      ciHigh,
      significant: pValue < 0.05 && diff > 0,
    };
  }

  window.FinSightEngine = {
    DATA,
    DIMS,
    DIM_META,
    ALL_ROWS,
    SQL_QUERIES,
    filterRows,
    computeFunnel,
    computeStageReasons,
    groupMetrics,
    computePivot,
    calcABTest,
    evaluateExperiment,
    decodeRow,
    formatINR,
    downloadCSV,
  };
})();
