from auditor import analyze_sql_ast


def test_nolock_in_comment_is_ignored():
    sql = """
    -- Avoid WITH (NOLOCK) on payroll tables
    INSERT INTO stg_out
    SELECT emp_id FROM legacy_employees e
    """
    facts = analyze_sql_ast(sql)
    assert not any(r["category"] == "Data Integrity" for r in facts["deterministic_risks"])


def test_left_join_filter_on_driving_table_is_safe():
    sql = """
    INSERT INTO stg_out
    SELECT e.emp_id, p.amt
    FROM legacy_employees e
    LEFT JOIN legacy_pay_history p ON e.emp_id = p.emp_id
    WHERE e.company_code = 'US01'
    """
    facts = analyze_sql_ast(sql)
    assert not any(r["category"] == "Join Logic" for r in facts["deterministic_risks"])


def test_ss_substring_in_address_is_not_flagged():
    sql = """
    INSERT INTO stg_out
    SELECT emp_id, home_address FROM legacy_employees
    """
    facts = analyze_sql_ast(sql)
    assert not any(r["category"] == "Tax Compliance" for r in facts["deterministic_risks"])


def test_malformed_sql_returns_error():
    sql = "SELECT * FROM WHERE invalid"
    facts = analyze_sql_ast(sql)
    assert "error" in facts
    assert facts["deterministic_risks"] == []
    assert facts["source_tables"] == []

