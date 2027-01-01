import json
import os
import re
from pathlib import Path
from typing import Any

import duckdb
from mcp.server.mcpserver import MCPServer

BASE_DIR = Path(__file__).resolve().parent

DUCKDB_PATH = Path(
    os.getenv("MCP_DUCKDB_PATH", str(BASE_DIR / "data" / "analytics.duckdb"))
)
DBT_RESULTS_PATH = Path(
    os.getenv(
        "MCP_DBT_RESULTS_PATH",
        str(BASE_DIR / "dbt_project" / "target" / "run_results.json"),
    )
)
AIRFLOW_LOG_DIR = Path(
    os.getenv("MCP_AIRFLOW_LOG_DIR", str(BASE_DIR / "airflow_logs"))
)
SYSLOG_PATH = Path(os.getenv("MCP_SYSLOG_PATH", "/var/log/syslog"))

_BLOCKED_SQL_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|COPY|PRAGMA|EXPORT|IMPORT|VACUUM|CALL|MERGE|REPLACE|TRUNCATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

mcp = MCPServer("mcp-data-ops-copilot")


def _strip_sql_comments_and_strings(sql: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", no_line)
    return no_strings


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    cleaned = _strip_sql_comments_and_strings(sql).strip()
    if not cleaned:
        return False, "BLOCKED: Empty SQL query."
    trimmed_end = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
    if ";" in trimmed_end:
        return False, "BLOCKED: Multi-statement SQL queries are not allowed."
    first_token = trimmed_end.split(None, 1)[0].upper()
    if first_token not in {"SELECT", "WITH"}:
        return (
            False,
            f"BLOCKED: Only read-only SELECT/WITH queries are allowed (got {first_token}).",
        )
    if _BLOCKED_SQL_KEYWORDS.search(trimmed_end):
        return False, "BLOCKED: Disallowed SQL keyword detected."
    return True, ""


def run_readonly_query(
    sql: str, db_path: Path = DUCKDB_PATH, max_rows: int = 200
) -> list[dict[str, Any]]:
    ok, reason = validate_readonly_sql(sql)
    if not ok:
        raise PermissionError(reason)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        cur = con.execute(sql.rstrip(";"))
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(max_rows)
        return [dict(zip(cols, r)) for r in rows]
    finally:
        con.close()


def _tail_lines(path: Path, lines: int) -> list[str]:
    safe_lines = max(1, min(lines, 500))
    with path.open("r", encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()[-safe_lines:]


@mcp.tool()
def get_ubuntu_sys_logs(lines: int = 50) -> str:
    """Return the last N lines from the configured Ubuntu system log file."""
    if not SYSLOG_PATH.exists():
        return f"Log file not found: {SYSLOG_PATH}"
    return "\n".join(_tail_lines(SYSLOG_PATH, lines))


@mcp.tool()
def get_airflow_dag_status(
    log_filename: str = "dag_sales_etl_latest.log", lines: int = 50
) -> str:
    """Inspect an Airflow DAG log file inside MCP_AIRFLOW_LOG_DIR (or list available logs)."""
    if not AIRFLOW_LOG_DIR.exists():
        return f"Airflow log directory not found: {AIRFLOW_LOG_DIR}"

    target = (AIRFLOW_LOG_DIR / Path(log_filename).name).resolve()
    if target.parent != AIRFLOW_LOG_DIR.resolve() or not target.exists():
        available = sorted(p.name for p in AIRFLOW_LOG_DIR.glob("*.log"))
        return (
            f"Log '{log_filename}' not found in {AIRFLOW_LOG_DIR}. "
            f"Available logs: {available}"
        )
    return "\n".join(_tail_lines(target, lines))


@mcp.tool()
def get_dbt_run_summary() -> str:
    """Return non-passing or summary dbt test/model results from run_results.json."""
    if not DBT_RESULTS_PATH.exists():
        return f"dbt run_results.json not found: {DBT_RESULTS_PATH}"

    payload = json.loads(DBT_RESULTS_PATH.read_text(encoding="utf-8"))
    results = payload.get("results", [])
    issues = [
        {
            "unique_id": r.get("unique_id"),
            "status": r.get("status"),
            "message": r.get("message"),
        }
        for r in results
        if r.get("status") not in {"pass", "success"}
    ]
    return json.dumps(issues or results[:10], indent=2)


@mcp.tool()
def query_duckdb_readonly(sql: str, max_rows: int = 200) -> str:
    """Execute a read-only SELECT/WITH SQL query against DuckDB and return JSON rows."""
    try:
        rows = run_readonly_query(sql=sql, db_path=DUCKDB_PATH, max_rows=max_rows)
        return json.dumps(rows, default=str, indent=2)
    except PermissionError as exc:
        return str(exc)
    except Exception as exc:
        return f"QUERY_ERROR: {exc}"


if __name__ == "__main__":
    mcp.run()

