import os
from pathlib import Path
from crewai import Agent, Crew, LLM, Process, Task
from crewai.mcp import MCPServerStdio

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "bin" / "python"
SERVER_SCRIPT = BASE_DIR / "mcp_unified_server.py"

llm = LLM(
    model=os.getenv("CREW_OLLAMA_MODEL", "ollama/llama3.1:8b"),
    base_url=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
)

mcp_server = MCPServerStdio(
    command=str(VENV_PYTHON),
    args=[str(SERVER_SCRIPT)],
)

sre_agent = Agent(
    role="Data Platform SRE",
    goal="Correlate Airflow logs and Ubuntu syslog entries to rule out infra failures.",
    backstory="You triage WSL2 and pipeline incidents using read-only MCP tools.",
    llm=llm,
    mcps=[mcp_server],
    verbose=True,
)

analytics_agent = Agent(
    role="Analytics Engineer",
    goal="Inspect dbt run results and DuckDB metrics to pinpoint data anomalies.",
    backstory="You diagnose failing dbt tests and partition-level revenue drops.",
    llm=llm,
    mcps=[mcp_server],
    verbose=True,
)

triage_task = Task(
    description=(
        "Investigate the latest sales ETL failure using the MCP tools: "
        "1) check dag_sales_etl_latest.log, 2) inspect dbt run summary, "
        "3) run a read-only SELECT on daily_orders, and 4) check the last 20 syslog lines. "
        "Produce a concise RCA with root cause, affected partition, and next fix."
    ),
    expected_output="A structured RCA brief citing exact tool findings.",
    agent=sre_agent,
)

rca_task = Task(
    description=(
        "Review the triage findings and verify the Chennai zero-revenue row via "
        "query_duckdb_readonly, then output a final engineering action checklist."
    ),
    expected_output="Verified RCA summary and prioritized remediation steps.",
    agent=analytics_agent,
)

crew = Crew(
    agents=[sre_agent, analytics_agent],
    tasks=[triage_task, rca_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    print(crew.kickoff())

