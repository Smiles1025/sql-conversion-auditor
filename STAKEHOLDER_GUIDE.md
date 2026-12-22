# Quick Start Guide: SQL-to-Audit Conversion for Stakeholders

## What This Tool Does

This tool analyzes your **legacy payroll/HCM SQL scripts** and produces a **plain-English audit report** that answers key pre-cutover questions for Payroll, Tax, and Compliance teams.

**Problem It Solves:**
- 400-line T-SQL scripts are hard to audit for business impact.
- LLMs can hallucinate when explaining SQL logic.
- Stakeholders need deterministic, accurate risk summaries before go-live.

**Solution:**
1. **Deterministic parsing** (no hallucinations) using sqlglot's AST engine.
2. **Automated risk detection** for data integrity, join logic, and tax compliance.
3. **Stakeholder-ready audit reports** with sign-off questions for Tax, Payroll, and Compliance.

---

## Installation (5 minutes)

### Prerequisites
- Python 3.8+
- pip

### Setup
```bash
# Clone or download the repository
cd /path/to/sql-conversion-auditor

# Install dependencies
pip install -r requirements.txt

# Verify installation
python -c "from auditor import analyze_sql_ast; print('✅ Ready to audit SQL!')"
```

---

## Usage: Analyze a Single SQL Script

### Step 1: Prepare Your SQL File
Save your legacy SQL script as `my_payroll_migration.sql`:

```sql
-- Example: YTD Earnings Extract
INSERT INTO stg_ukg_ytd_balances (employee_id, tax_year, gross_ytd)
SELECT
    e.emp_id,
    2026 AS tax_year,
    SUM(CASE WHEN p.earn_code IN ('REG', 'OT') THEN p.amount ELSE 0 END) AS gross_ytd
FROM legacy_employees e WITH (NOLOCK)
LEFT JOIN legacy_pay_history p WITH (NOLOCK)
    ON e.emp_id = p.emp_id
WHERE p.pay_date >= '2026-01-01'
GROUP BY e.emp_id;
```

### Step 2: Run the Auditor (Python)
```python
from auditor import analyze_sql_ast

# Read your SQL file
with open('my_payroll_migration.sql', 'r') as f:
    sql = f.read()

# Analyze it
result = analyze_sql_ast(sql, dialect='tsql')

# Print the results
import json
print(json.dumps(result, indent=2))
```

### Step 3: Review the Output
```json
{
  "dialect": "tsql",
  "target_table": "stg_ukg_ytd_balances",
  "source_tables": ["legacy_employees", "legacy_pay_history"],
  "where_clauses": ["WHERE p.pay_date >= '2026-01-01'"],
  "deterministic_risks": [
    {
      "severity": "HIGH",
      "category": "Data Integrity",
      "description": "WITH (NOLOCK) table hint detected on payroll/HR source tables.",
      "recommendation": "Remove NOLOCK for migration extracts to prevent dirty reads..."
    },
    {
      "severity": "HIGH",
      "category": "Join Logic",
      "description": "LEFT JOIN table/alias (p) is filtered inside the WHERE clause, which can silently convert the LEFT JOIN into an INNER JOIN.",
      "recommendation": "Move right-table filters into the JOIN ON clause..."
    }
  ]
}
```

---

## Understanding the Audit Report

### Key Sections

#### 1. **Executive Summary**
```
Target Table: `stg_ukg_ytd_balances`
Source Tables: `legacy_employees`, `legacy_pay_history`
Automated AST scan flagged 2 risk(s) requiring sign-off.
```
Quick snapshot of what data flows where.

#### 2. **Plain-English Conversion Logic**
```
- Extracts employee and payroll history records for 2026.
- Aggregates Gross YTD earnings (REG, OT) per employee.
- Inserts one row per employee into stg_ukg_ytd_balances.
```
Business-friendly explanation (not technical SQL).

#### 3. **Automated Risk & Compliance Findings**

Each risk has:
- **Severity:** HIGH (must fix) | MEDIUM (review before go-live) | LOW (nice-to-have)
- **Category:** Data Integrity | Join Logic | Tax Compliance
- **Description:** What was detected
- **Recommendation:** Specific fix

#### 4. **Required Stakeholder Sign-Off Questions**
```
- [ ] Should terminated or zero-pay employees appear in YTD?
- [ ] Are bonus ('BON') and overtime ('OT') the only supplemental codes?
- [ ] Has Payroll Tax confirmed the wage-base cap in FICA_SS?
```
Exact questions for Payroll, Tax, and Compliance to answer before cutover.

---

## Common Risk Types & How to Fix Them

### Risk 1: WITH (NOLOCK) Table Hints
**What It Means:** Your script reads payroll data **without locking**, which can cause:
- Dirty reads (reading incomplete transactions).
- Duplicate rows or skipped rows.

**Fix:**
```sql
-- ❌ Before (risky)
FROM legacy_employees e WITH (NOLOCK)

-- ✅ After (safe)
FROM legacy_employees e
```

**When It's OK:** Only for read-only reporting after close of payroll periods.

---

### Risk 2: LEFT JOIN + WHERE Filter on Right Table
**What It Means:** Your script intends to keep **all employees** (even with zero pay), but the WHERE clause on `pay_history` silently converts the LEFT JOIN to an INNER JOIN.

**Example:**
```sql
-- ❌ This filters the right table, losing employees with no pay history
LEFT JOIN legacy_pay_history p ON e.emp_id = p.emp_id
WHERE p.pay_date >= '2026-01-01'  -- Filters the right table!

-- ✅ Fix: Move the filter to the JOIN condition
LEFT JOIN legacy_pay_history p ON e.emp_id = p.emp_id
    AND p.pay_date >= '2026-01-01'
```

**Question for Payroll:** Should zero-pay employees appear in YTD totals?

---

### Risk 3: Hardcoded Tax Codes or Wage-Base Caps
**What It Means:** Your script contains hardcoded tax thresholds (e.g., `176100` for Social Security wage base) that change **annually**. If you don't update them next year, payroll gets calculated wrong.

**Example:**
```sql
-- ❌ Hardcoded, will break in 2027
SUM(CASE WHEN p.tax_code = 'FICA_SS' AND p.amount <= 176100 THEN p.tax_amt ELSE 0 END)

-- ✅ Fix: Externalize to a config table
SUM(CASE WHEN p.tax_code = 'FICA_SS' AND p.amount <= (SELECT current_ss_cap FROM tax_config WHERE year = 2026) THEN p.tax_amt ELSE 0 END)
```

**Question for Tax:** Confirm the 2026 Social Security wage-base cap is $176,100.

---

## Batch Processing: Analyze 100+ Scripts

### Script: `batch_audit.py`
```python
import os
import json
import logging
from auditor import analyze_sql_ast

logging.basicConfig(level=logging.INFO)

# Analyze all SQL files in a directory
sql_dir = 'scripts_to_migrate/'
results = {}

for filename in os.listdir(sql_dir):
    if filename.endswith('.sql'):
        filepath = os.path.join(sql_dir, filename)
        with open(filepath, 'r') as f:
            sql = f.read()
        
        result = analyze_sql_ast(sql, dialect='tsql')
        results[filename] = result
        
        # Summary
        risk_count = len(result.get('deterministic_risks', []))
        print(f"✅ {filename}: {risk_count} risk(s)")

# Save results to JSON
with open('audit_results.json', 'w') as f:
    json.dump(results, f, indent=2)

print(f"\n📊 Audit complete. See audit_results.json for details.")
```

### Run:
```bash
python batch_audit.py
```

### Output:
```
✅ payroll_ytd_migration.sql: 2 risk(s)
✅ bonus_adjustment_extract.sql: 1 risk(s)
✅ tax_reconciliation.sql: 3 risk(s)
...
📊 Audit complete. See audit_results.json for details.
```

---

## Supported SQL Dialects

| Dialect | Status | Example |
|---------|--------|---------|
| **T-SQL** (SQL Server) | ✅ Primary | `dialect="tsql"` |
| **PostgreSQL** | ✅ Supported | `dialect="postgres"` |
| **MySQL** | ✅ Supported | `dialect="mysql"` |
| **Oracle** | ⚠️ Planned | Coming soon |
| **Snowflake** | ⚠️ Planned | Coming soon |

---

## Troubleshooting

### "Failed to parse SQL: ..."
**Cause:** The SQL file has syntax errors or uses unsupported syntax.
**Fix:** 
1. Validate the SQL in your SQL IDE (SQL Server Management Studio, pgAdmin, etc.).
2. If syntax is correct, please report to the team (the tool may need updating for your SQL dialect).

### No risks detected, but I expected some
**Cause:** Your SQL doesn't match common cutover anti-patterns.
**Fix:** This is a good sign! But ask yourself:
- Are there hardcoded values (tax codes, dates, thresholds)?
- Are there NOLOCK hints?
- Do LEFT JOINs have filters on the right table?

### "Module 'auditor' not found"
**Cause:** Dependencies not installed.
**Fix:** 
```bash
pip install -r requirements.txt
```

---

## Integration with Your Cutover Process

### Workflow
1. **Week -2 (Pre-cutover UAT):** Auditor team runs tool on all 50 migration scripts.
2. **Week -1 (Cutover Prep):** Payroll, Tax, Compliance review audit reports; sign off on risks.
3. **Week 0 (Cutover):** Execute migration scripts with confidence; risks already vetted.
4. **Week +1 (Post-cutover):** Monitor payroll calculations; validate no silent data loss.

### Sign-Off Template (Confluence/Teams)

```
Cutover Script: payroll_ytd_migration.sql
Audit Date: 2026-01-15
Auditor: [Your Team]

FINDINGS:
- [HIGH] NOLOCK hints present
- [HIGH] LEFT JOIN logic requires confirmation
- [MEDIUM] Tax code hardcoded

PAYROLL SIGN-OFF:
- [ ] Confirmed: Terminated employees with zero pay should **not** appear in YTD.
- [ ] Confirmed: Bonus/OT codes are the only supplemental earnings in scope.
- Signed: ________________  Date: _______

TAX SIGN-OFF:
- [ ] Confirmed: 2026 Social Security wage-base cap is $176,100.
- Signed: ________________  Date: _______

COMPLIANCE SIGN-OFF:
- [ ] Confirmed: No sensitive data (SSN, salary) in stg_ukg_ytd_balances.
- [ ] Confirmed: All filtered employees logged for audit trail.
- Signed: ________________  Date: _______

GO-LIVE APPROVAL: ✅ APPROVED [Date/Initials]
```

---

## Support & Questions

For issues or feature requests, contact your SQL migration audit team.

**Key Files:**
- `auditor.py` — Core logic (deterministic AST parsing).
- `sample_sql/payroll_ytd_migration.sql` — Example script.
- `AUDIT_REPORT.md` — Sample output for the example.
- `PROOF_OF_CONCEPT_REVIEW.md` — Technical validation.

---

## Next Steps

1. ✅ Install dependencies.
2. ✅ Run the auditor on your first migration script.
3. ✅ Share the audit report with Payroll, Tax, and Compliance.
4. ✅ Collect sign-offs using the template above.
5. ✅ Execute the migration script with confidence!

**Ready to audit? Let's go!** 🚀
