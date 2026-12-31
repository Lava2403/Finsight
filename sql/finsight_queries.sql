-- =============================================================================
-- FinSight: Income Tax Filing Conversion Funnel & Growth Optimization
-- Dialect: PostgreSQL / BigQuery compatible ANSI SQL
-- Dataset: finsight_tax_funnel_10000.csv (Table: tax_filing_funnel)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. OVERALL FUNNEL CONVERSION & STAGE-TO-STAGE DROP-OFF
-- Business Question: Which exact step in the tax filing journey loses the
-- largest percentage of active users?
-- -----------------------------------------------------------------------------
WITH stage_counts AS (
    SELECT
        COUNT(*)                                     AS visited_platform,
        SUM(created_account)                         AS created_account,
        SUM(entered_income)                          AS entered_income,
        SUM(uploaded_docs)                           AS uploaded_docs,
        SUM(reviewed_return)                         AS reviewed_return,
        SUM(completed_filing)                        AS completed_filing
    FROM tax_filing_funnel
),
unpivoted AS (
    SELECT 1 AS step_order, '1. Visited Platform'      AS stage, visited_platform AS users FROM stage_counts
    UNION ALL
    SELECT 2, '2. Created Account',       created_account  FROM stage_counts
    UNION ALL
    SELECT 3, '3. Entered Income Details', entered_income  FROM stage_counts
    UNION ALL
    SELECT 4, '4. Uploaded Documents',    uploaded_docs    FROM stage_counts
    UNION ALL
    SELECT 5, '5. Reviewed Tax Return',   reviewed_return  FROM stage_counts
    UNION ALL
    SELECT 6, '6. Completed Filing',      completed_filing FROM stage_counts
)
SELECT
    stage,
    users,
    ROUND(100.0 * users / FIRST_VALUE(users) OVER (ORDER BY step_order), 1) AS pct_of_visited,
    LAG(users) OVER (ORDER BY step_order) - users                           AS users_dropped,
    ROUND(100.0 * users / NULLIF(LAG(users) OVER (ORDER BY step_order), 0), 1) AS step_conv_pct,
    ROUND(100.0 * (1.0 - users::numeric / NULLIF(LAG(users) OVER (ORDER BY step_order), 0)), 1) AS stage_dropoff_pct
FROM unpivoted
ORDER BY step_order;


-- -----------------------------------------------------------------------------
-- 2. DOCUMENT UPLOAD DROP-OFF BY TAXPAYER SEGMENT
-- Business Question: Which taxpayer personas suffer the worst document upload
-- friction and represent the highest revenue recovery potential?
-- -----------------------------------------------------------------------------
SELECT
    taxpayer_segment,
    COUNT(*)                                                              AS total_users,
    SUM(entered_income)                                                   AS reached_upload,
    SUM(uploaded_docs)                                                    AS completed_upload,
    SUM(entered_income) - SUM(uploaded_docs)                              AS upload_dropouts,
    ROUND(100.0 * (1.0 - SUM(uploaded_docs)::numeric / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
    ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1)                    AS overall_cr_pct,
    ROUND(AVG(docs_required_count), 1)                                    AS avg_docs_required,
    SUM(revenue_inr)                                                      AS total_revenue_inr
FROM tax_filing_funnel
GROUP BY taxpayer_segment
ORDER BY upload_dropoff_pct DESC;


-- -----------------------------------------------------------------------------
-- 3. ROOT CAUSE BREAKDOWN AT THE DOCUMENT UPLOAD BOTTLENECK
-- Business Question: Why are 2,600 users abandoning at the upload stage, and
-- which causes correlate most strongly with customer support tickets?
-- -----------------------------------------------------------------------------
SELECT
    drop_off_reason,
    COUNT(*)                                                              AS users_dropped,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                    AS share_of_upload_drops_pct,
    SUM(support_ticket_opened)                                            AS tickets_opened,
    ROUND(100.0 * SUM(support_ticket_opened) / COUNT(*), 1)               AS ticket_rate_pct
FROM tax_filing_funnel
WHERE drop_off_stage = 'Document Upload'
GROUP BY drop_off_reason
ORDER BY users_dropped DESC;


-- -----------------------------------------------------------------------------
-- 4. FIRST-TIME VS. RETURNING FILER GAP
-- Business Question: Does lack of filing familiarity drive document upload
-- drop-off (supporting our "personalized checklist" hypothesis)?
-- -----------------------------------------------------------------------------
SELECT
    filing_experience,
    COUNT(*)                                                              AS visited,
    SUM(entered_income)                                                   AS entered_income,
    SUM(uploaded_docs)                                                    AS uploaded_docs,
    ROUND(100.0 * (1.0 - SUM(uploaded_docs)::numeric / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
    ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1)                    AS overall_cr_pct,
    ROUND(AVG(CASE WHEN uploaded_docs = 1 THEN time_to_upload_mins END), 1) AS avg_upload_mins,
    ROUND(100.0 * SUM(CASE WHEN drop_off_stage = 'Document Upload' THEN support_ticket_opened ELSE 0 END)
          / NULLIF(SUM(CASE WHEN drop_off_stage = 'Document Upload' THEN 1 ELSE 0 END), 0), 1) AS upload_drop_ticket_pct
FROM tax_filing_funnel
GROUP BY filing_experience
ORDER BY upload_dropoff_pct DESC;


-- -----------------------------------------------------------------------------
-- 5. DEVICE X EXPERIENCE CROSS-TAB (MOBILE WEB FRICTION AUDIT)
-- Business Question: How much worse is document uploading on Mobile Web vs.
-- Desktop and Native Mobile App?
-- -----------------------------------------------------------------------------
SELECT
    device,
    filing_experience,
    COUNT(*)                                                              AS users,
    ROUND(100.0 * (1.0 - SUM(uploaded_docs)::numeric / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
    ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1)                    AS overall_cr_pct,
    ROUND(AVG(CASE WHEN uploaded_docs = 1 THEN time_to_upload_mins END), 1) AS avg_upload_mins
FROM tax_filing_funnel
GROUP BY device, filing_experience
ORDER BY upload_dropoff_pct DESC;


-- -----------------------------------------------------------------------------
-- 6. ACQUISITION CHANNEL QUALITY & REVENUE EFFICIENCY
-- Business Question: Which channels bring high-intent filers vs. top-of-funnel
-- traffic that leaks out before filing?
-- -----------------------------------------------------------------------------
SELECT
    acquisition_channel,
    COUNT(*)                                                              AS visited,
    ROUND(100.0 * SUM(created_account) / COUNT(*), 1)                     AS acct_cr_pct,
    ROUND(100.0 * (1.0 - SUM(uploaded_docs)::numeric / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
    SUM(completed_filing)                                                 AS completed_filings,
    ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1)                    AS overall_cr_pct,
    SUM(revenue_inr)                                                      AS total_revenue_inr,
    ROUND(SUM(revenue_inr)::numeric / NULLIF(COUNT(*), 0), 0)             AS rev_per_visitor_inr
FROM tax_filing_funnel
GROUP BY acquisition_channel
ORDER BY rev_per_visitor_inr DESC;


-- -----------------------------------------------------------------------------
-- 7. MONTHLY FILING SEASON TREND (APR–JUL 2026 DEADLINE RAMP)
-- Business Question: Does deadline urgency in July improve completion rates, or
-- does peak traffic strain document uploads?
-- -----------------------------------------------------------------------------
SELECT
    month,
    COUNT(*)                                                              AS visited,
    ROUND(100.0 * SUM(created_account) / COUNT(*), 1)                     AS acct_cr_pct,
    ROUND(100.0 * (1.0 - SUM(uploaded_docs)::numeric / NULLIF(SUM(entered_income), 0)), 1) AS upload_dropoff_pct,
    SUM(completed_filing)                                                 AS completed_filings,
    ROUND(100.0 * SUM(completed_filing) / COUNT(*), 1)                    AS overall_cr_pct,
    SUM(revenue_inr)                                                      AS total_revenue_inr
FROM tax_filing_funnel
GROUP BY month
ORDER BY month;


-- -----------------------------------------------------------------------------
-- 8. OPPORTUNITY SIZING: IMPACT OF CUTTING UPLOAD DROP-OFF BY 25% (REL.)
-- Business Question: If a personalized checklist & AIS pre-fetch cut upload
-- drop-off from 48.1% down to 36.1% (+12pp upload CR), how many incremental
-- filings and INR revenue do we unlock per 10,000 visitors?
-- -----------------------------------------------------------------------------
WITH base AS (
    SELECT
        SUM(entered_income)                                               AS n_upload_eligible,
        SUM(uploaded_docs)                                                AS current_uploaded,
        SUM(reviewed_return)::numeric / NULLIF(SUM(uploaded_docs), 0)     AS review_rate,
        SUM(completed_filing)::numeric / NULLIF(SUM(reviewed_return), 0)  AS file_rate,
        SUM(revenue_inr)::numeric / NULLIF(SUM(completed_filing), 0)      AS arpu_inr
    FROM tax_filing_funnel
),
scenarios AS (
    SELECT 5.0  AS lift_pp, 'Conservative (+5pp)'  AS scenario
    UNION ALL SELECT 10.0, 'Base Case (+10pp)'
    UNION ALL SELECT 15.0, 'Upside (+15pp)'
)
SELECT
    s.scenario,
    ROUND(100.0 * b.current_uploaded / b.n_upload_eligible, 1)            AS baseline_upload_cr_pct,
    ROUND(100.0 * b.current_uploaded / b.n_upload_eligible + s.lift_pp, 1) AS target_upload_cr_pct,
    ROUND(b.n_upload_eligible * (s.lift_pp / 100.0), 0)                   AS incremental_uploads,
    ROUND(b.n_upload_eligible * (s.lift_pp / 100.0) * b.review_rate * b.file_rate, 0) AS incremental_filings,
    ROUND(b.n_upload_eligible * (s.lift_pp / 100.0) * b.review_rate * b.file_rate * b.arpu_inr, 0) AS incremental_revenue_inr
FROM base b
CROSS JOIN scenarios s;
