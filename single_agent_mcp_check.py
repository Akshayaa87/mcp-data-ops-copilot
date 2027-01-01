import os
from pathlib import Path
from crewai import Agent, Crew, LLM, Process, Task
from crewai.mcp import MCPServerStdio

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "bin" / "python"
SERVER_SCRIPT = BASE_DIR / "mcp_unified_server.py"
llm = LLM(
    model=os.getenv("CREW_OLLAMA_MODEL", "ollama/llama3.2:3b"),
    base_url=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
    context_window_size=2048,
)

mcp_server = MCPServerStdio(
    command=str(VENV_PYTHON),
    args=[str(SERVER_SCRIPT)],
)

triage_agent = Agent(
    role="Data Platform Triage Engineer",
    goal="Verify MCP tool connectivity and summarize the sales ETL failure in one pass.",
    backstory="Concise diagnostic agent using read-only MCP tools.",
    llm=llm,
    mcps=[mcp_server],
    max_iter=3,
    verbose=True,
)

check_task = Task(
    description=(
        "Use the MCP tools to check: "
        "1) get_airflow_dag_status, "
        "2) get_dbt_run_summary, and "
        "3) query_duckdb_readonly with 'SELECT * FROM daily_orders'. "
        "Return a short 4-line summary of the failing test and affected city."
    ),
    expected_output="A 4-line summary grounded in the MCP tool responses.",
    agent=triage_agent,
)

crew = Crew(
    agents=[triage_agent],
    tasks=[check_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    print(crew.kickoff())

