import pytest
import mcp_unified_server as srv


def test_run_readonly_query_allows_select(tmp_path, monkeypatch):
    db_path = tmp_path / "analytics.duckdb"
    con = srv.duckdb.connect(str(db_path))
    con.execute("CREATE TABLE daily_orders (city VARCHAR, orders INT)")
    con.execute("INSERT INTO daily_orders VALUES ('Bengaluru', 10), ('Chennai', 5)")
    con.close()

    monkeypatch.setattr(srv, "DUCKDB_PATH", db_path)
    rows = srv.run_readonly_query("SELECT * FROM daily_orders", db_path=db_path)
    assert len(rows) == 2
    assert {r["city"] for r in rows} == {"Bengaluru", "Chennai"}


def test_run_readonly_query_blocks_mutations(tmp_path):
    db_path = tmp_path / "analytics.duckdb"
    con = srv.duckdb.connect(str(db_path))
    con.execute("CREATE TABLE daily_orders (city VARCHAR, orders INT)")
    con.close()

    for bad_sql in [
        "DROP TABLE daily_orders",
        "DELETE FROM daily_orders",
        "  update daily_orders set orders = 0",
    ]:
        with pytest.raises(PermissionError):
            srv.run_readonly_query(bad_sql, db_path=db_path)

