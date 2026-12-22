import re
import logging
import sqlglot
from sqlglot import exp

logger = logging.getLogger(__name__)


def analyze_sql_ast(sql: str, dialect: str = "tsql") -> dict:
    """
    Deterministic SQL AST analysis using sqlglot.
    Inspects syntax tree nodes directly to avoid comment/substring false positives.
    
    Args:
        sql: SQL script to analyze
        dialect: SQL dialect (default: "tsql" for T-SQL/SQL Server)
        
    Returns:
        Dictionary containing AST analysis, risks, and recommendations.
        On parse error, returns a dict with 'error' field set.
    """
    logger.debug(f"Parsing SQL with dialect={dialect}, script_length={len(sql)}")
    
    try:
        parsed = sqlglot.parse_one(sql, read=dialect)
    except Exception as e:
        logger.error(f"Failed to parse SQL: {str(e)}")
        return {
            "error": f"Failed to parse SQL: {str(e)}",
            "dialect": dialect,
            "target_table": None,
            "source_tables": [],
            "where_clauses": [],
            "deterministic_risks": [],
        }

    # 1. Target table (for INSERT statements)
    target = None
    if isinstance(parsed, exp.Insert) and isinstance(parsed.this, exp.Schema):
        target = parsed.this.this.name
    elif isinstance(parsed, exp.Insert) and parsed.this:
        target = parsed.this.name

    # 2. Source tables & alias mapping (lowercase keys for case-insensitive matching)
    tables = sorted({t.name for t in parsed.find_all(exp.Table) if t.name and t.name != target})
    where_nodes = list(parsed.find_all(exp.Where))
    where_clauses = [w.sql(dialect=dialect) for w in where_nodes]

    risks = []

    # 3. [HIGH] NOLOCK / dirty-read table hints (ignores SQL comments & string literals)
    has_nolock = False
    for hint in parsed.find_all(exp.Hint):
        if "NOLOCK" in hint.sql(dialect=dialect).upper():
            has_nolock = True
            break
    # Fallback for dialects/versions where WITH (NOLOCK) attaches to exp.Table.args["with"]
    if not has_nolock:
        for tbl in parsed.find_all(exp.Table):
            with_clause = tbl.args.get("with") or tbl.args.get("hints")
            if with_clause and "NOLOCK" in str(with_clause).upper():
                has_nolock = True
                break

    if has_nolock:
        risks.append({
            "severity": "HIGH",
            "category": "Data Integrity",
            "description": "WITH (NOLOCK) table hint detected on payroll/HR source tables.",
            "recommendation": (
                "Remove NOLOCK for migration extracts to prevent dirty reads or "
                "duplicate/skipped rows during active payroll runs."
            ),
        })
        logger.warning("NOLOCK table hint detected")


    # 4. [HIGH] LEFT JOIN silently converted to INNER JOIN by a WHERE filter on the right table
    left_joined_refs = set()
    for join in parsed.find_all(exp.Join):
        if (join.side or "").upper() == "LEFT":
            right_expr = join.this
            if isinstance(right_expr, exp.Table):
                if right_expr.name:
                    left_joined_refs.add(right_expr.name.lower())
                if right_expr.alias:
                    left_joined_refs.add(right_expr.alias.lower())

    if left_joined_refs and where_nodes:
        filtered_right_tables = set()
        for where_node in where_nodes:
            for col in where_node.find_all(exp.Column):
                if col.table and col.table.lower() in left_joined_refs:
                    # Skip safe anti-join pattern: WHERE right_table.col IS NULL
                    parent = col.parent
                    is_null_check = isinstance(parent, exp.Is) and isinstance(parent.expression, exp.Null)
                    if not is_null_check:
                        filtered_right_tables.add(col.table)

        if filtered_right_tables:
            refs_display = ", ".join(sorted(filtered_right_tables))
            risks.append({
                "severity": "HIGH",
                "category": "Join Logic",
                "description": (
                    f"LEFT JOIN table/alias ({refs_display}) is filtered inside the WHERE clause, "
                    "which can silently convert the LEFT JOIN into an INNER JOIN."
                ),
                "recommendation": (
                    "Move right-table filters into the JOIN ... ON clause if employees "
                    "with no matching pay history must be preserved."
                ),
            })
            logger.warning(f"LEFT JOIN logic risk detected on table(s): {refs_display}")


    # 5. [MEDIUM] Hardcoded tax codes or statutory wage-base caps inside SQL literals
    tax_code_pattern = re.compile(r"\b(FICA|FICA_SS|FIT|FUTA|SUTA|MED|SS)\b", re.IGNORECASE)
    known_caps = {"176100", "168600", "160200"}  # Recent/current annual SS wage-base caps

    flagged_literals = set()
    for literal in parsed.find_all(exp.Literal):
        val = (literal.this or "").strip()
        if literal.is_string and tax_code_pattern.search(val):
            flagged_literals.add(val)
        elif literal.is_number and val.replace(",", "").split(".")[0] in known_caps:
            flagged_literals.add(val)

    if flagged_literals:
        found_str = ", ".join(sorted(flagged_literals))
        risks.append({
            "severity": "MEDIUM",
            "category": "Tax Compliance",
            "description": f"Hardcoded tax code(s) or wage-base threshold(s) detected inline: {found_str}.",
            "recommendation": (
                "Externalize tax codes and annual wage-base caps into a versioned "
                "mapping/config table and confirm the current year's statutory limit with Tax."
            ),
        })
        logger.warning(f"Tax compliance risk: hardcoded values detected: {found_str}")

    logger.info(f"Analysis complete. Detected {len(risks)} risk(s).")
    
    return {
        "dialect": dialect,
        "target_table": target,
        "source_tables": tables,
        "where_clauses": where_clauses,
        "deterministic_risks": risks,
    }
