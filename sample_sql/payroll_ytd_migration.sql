-- Legacy-to-UKG YTD Earnings & Tax Conversion Extract
INSERT INTO stg_ukg_ytd_balances (
    employee_id, tax_year, gross_ytd, fed_tax_ytd, fica_ss_ytd, check_date
)
SELECT
    e.emp_id,
    2026 AS tax_year,
    SUM(CASE WHEN p.earn_code IN ('REG', 'OT', 'BON') THEN p.amount ELSE 0 END) AS gross_ytd,
    SUM(CASE WHEN p.tax_code = 'FIT' THEN p.tax_amt ELSE 0 END) AS fed_tax_ytd,
    SUM(CASE WHEN p.tax_code = 'FICA_SS' AND p.amount <= 176100 THEN p.tax_amt ELSE 0 END) AS fica_ss_ytd,
    MAX(p.pay_date) AS check_date
FROM legacy_employees e WITH (NOLOCK)
LEFT JOIN legacy_pay_history p WITH (NOLOCK)
    ON e.emp_id = p.emp_id
WHERE p.pay_date >= '2026-01-01'
  AND e.company_code = 'US01'
GROUP BY e.emp_id;