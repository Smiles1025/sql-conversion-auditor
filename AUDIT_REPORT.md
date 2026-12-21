# SQL-to-Business Conversion Audit Report

## Executive Summary
Loads stg_ukg_ytd_balances from legacy_employees, legacy_pay_history. Automated AST scan flagged 3 risk(s) requiring sign-off.

**Target Table:** `stg_ukg_ytd_balances`<br>**Source Tables:** `legacy_employees`, `legacy_pay_history`

## Plain-English Conversion Logic
- Extracts employee and payroll history records for company code US01.
- Filters payroll history to pay dates on or after January 1, 2026.
- Aggregates Gross YTD earnings (REG, OT, BON), Federal Income Tax (FIT), and Social Security tax (FICA_SS) per employee.
- Inserts one summarized row per employee into stg_ukg_ytd_balances.

## Automated Risk & Compliance Findings
- **[HIGH] Data Integrity:** WITH (NOLOCK) detected on payroll/HR source tables.<br>  *Recommendation:* Remove NOLOCK for migration extracts to prevent dirty reads or duplicate/skipped rows during active payroll runs.
- **[HIGH] Join Logic:** LEFT JOIN combined with a WHERE clause on a joined table can silently convert it into an INNER JOIN.<br>  *Recommendation:* Move right-table date filters (e.g., p.pay_date >= '2026-01-01') into the JOIN ON clause if employees with zero YTD pay must be preserved.
- **[MEDIUM] Tax Compliance:** Hardcoded tax codes or wage-base threshold detected inline.<br>  *Recommendation:* Externalize tax codes and annual wage-base caps into a versioned mapping/config table and confirm the current year's statutory limit with Tax.

## Required Stakeholder Sign-Off Questions
- [ ] Should terminated or zero-pay employees in US01 appear in the target YTD table?
- [ ] Are bonus ('BON') and overtime ('OT') the only supplemental earning codes in scope for gross YTD?
- [ ] Has Payroll Tax confirmed the statutory Social Security wage base cap hardcoded in the FICA_SS CASE statement?