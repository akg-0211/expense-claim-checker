"""An MCP server that gives read-only access to the expense database.

Two tools:
  get_employee(employee_id)   -> one employee row
  find_past_claims(...)       -> matching past claims

Transport is stdio: the client starts this file as a program and the two
talk over stdin and stdout.
"""
import sqlite3
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "expenses.db"

mcp = MCPServer("expense-data")


def query(sql: str, params: tuple = (), attempts: int = 3):
    """Run a read-only query, retrying if SQLite says the database is locked."""
    delay = 0.2
    for attempt in range(1, attempts + 1):
        try:
            con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)
            con.row_factory = sqlite3.Row
            try:
                rows = con.execute(sql, params).fetchall()
            finally:
                con.close()
            return [dict(r) for r in rows]
        except sqlite3.OperationalError as e:
            if "locked" not in str(e).lower() or attempt == attempts:
                raise
            time.sleep(delay)
            delay *= 2


@mcp.tool()
def get_employee(employee_id: str) -> dict:
    """Look up one employee by their id. Returns name, grade and department.

    The grade (G1 to G5) is what decides the spending limits for that person.
    """
    rows = query(
        "SELECT employee_id, name, grade, department FROM employees WHERE employee_id = ?",
        (employee_id,),
    )
    if not rows:
        return {"error": f"no employee with id {employee_id}"}
    return rows[0]


@mcp.tool()
def find_past_claims(expense_type: str = "", decision: str = "", limit: int = 5) -> list[dict]:
    """Find past expense claims, to see how similar cases were handled before.

    expense_type: meals, travel, hotel, equipment or client_entertainment.
                  Leave empty for any type.
    decision:     approve, reject or human. Leave empty for any decision.
    limit:        how many claims to return (1 to 20).
    """
    sql = (
        "SELECT claim_id, employee_id, amount, expense_type, decision, reason "
        "FROM past_claims"
    )
    where, params = [], []
    if expense_type:
        where.append("expense_type = ?")
        params.append(expense_type)
    if decision:
        where.append("decision = ?")
        params.append(decision)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " LIMIT ?"
    params.append(max(1, min(limit, 20)))

    return query(sql, tuple(params))


if __name__ == "__main__":
    mcp.run(transport='stdio')