"""The same tools for any assistant that speaks the Model Context Protocol. Start the web app first, then: python -m agent.mcp_server

An assistant can look, compare and prepare. It cannot decide: there is deliberately no tool that accepts or declines a candidate."""
import json, os, urllib.request

from mcp.server import MCPServer

API = os.getenv("RECRUITMENT_API", "http://127.0.0.1:8000/api")
server = MCPServer("recruitment-agent")


def get(path):
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.load(r)


@server.tool()
def list_jobs() -> list[dict]:
    """Open roles with their must-haves, nice-to-haves and years needed."""
    return get("/jobs")


@server.tool()
def shortlist(job: str) -> list[dict]:
    """Candidates for a role, best first, with the recommendation and the reasons for it."""
    return [{"id": c["id"], "recommendation": (c["advice"] or {}).get("choice"), "score": (c["advice"] or {}).get("score"), "why": (c["advice"] or {}).get("why"),
             "decided": bool(c["decision"])} for c in get(f"/jobs/{job}/candidates")]


@server.tool()
def evidence(job: str, candidate: str) -> dict:
    """For one candidate, the line of the resume behind each requirement. Names and contact details are not included."""
    c = next((c for c in get(f"/jobs/{job}/candidates") if c["id"] == candidate), None)
    return c["facts"]["requirements"] if c and c["facts"] else {"error": "no such candidate, or the resume could not be read"}


if __name__ == "__main__":
    server.run()
