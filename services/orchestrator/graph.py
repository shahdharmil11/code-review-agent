import json
import operator
import re
from typing import TypedDict, Annotated

from langfuse.openai import OpenAI
from langgraph.graph import StateGraph, END
from langgraph.constants import Send

client = OpenAI()

OUTPUT_FORMAT = (
    " Each line of the new code starts with its line number. Report that number and only review added lines."
    " Return only a JSON array. Each item must have keys: file, line, severity (info/warning/error), message."
)

PROMPTS = {
    "static_analysis": "You are a static analysis tool. Review this git diff for code complexity issues, unused variables, and poor naming.",
    "security": "You are a security scanner. Review this git diff for OWASP Top 10 vulnerabilities, hardcoded secrets, and SQL injection risks.",
    "architecture": "You are an architecture reviewer. Review this git diff for separation of concerns violations, missing error handling, and improper dependency usage.",
}


def parse_json_response(raw: str) -> list:
    raw = raw.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if match:
        raw = match.group(1).strip()
    try:
        return json.loads(raw)
    except Exception:
        return []


SEVERITIES = {"critical": "error", "high": "error", "error": "error", "medium": "warning", "warning": "warning"}


def clean_findings(items, agent_name: str) -> list[dict]:
    findings = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or not item.get("message"):
            continue
        line = re.match(r"\d+", str(item.get("line")))
        findings.append({
            "file": item.get("file"),
            "line": int(line.group()) if line else None,
            "severity": SEVERITIES.get(str(item.get("severity")).lower(), "info"),
            "message": str(item["message"]),
            "agent": agent_name,
        })
    return findings


def number_lines(diff: str) -> str:
    """Prefix each line of the new file with its number, since models miscount from hunk headers."""
    numbered = []
    line_no = None
    for line in diff.splitlines():
        hunk = re.match(r"@@ -\S+ \+(\d+)", line)
        if hunk:
            line_no = int(hunk.group(1))
        elif line.startswith("diff --git"):
            line_no = None
        elif line_no is not None and line[:1] in ("+", " "):
            line = f"{line_no} {line}"
            line_no += 1
        numbered.append(line)
    return "\n".join(numbered)


class GraphState(TypedDict):
    diff: str
    patterns: list[str]
    findings: Annotated[list[dict], operator.add]
    merged: list[dict]


def make_node(agent_name: str, get_prompt):
    def node(state: GraphState) -> dict:
        prompt = get_prompt(state) if callable(get_prompt) else get_prompt
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": prompt + OUTPUT_FORMAT},
                {"role": "user", "content": number_lines(state["diff"])},
            ],
        )
        items = parse_json_response(response.choices[0].message.content)
        return {"findings": clean_findings(items, agent_name)}
    return node


def _style_prompt(state: GraphState) -> str:
    patterns_str = "\n".join(state["patterns"]) if state["patterns"] else "None"
    return f"You are a code style reviewer. Review this git diff for formatting, readability, and consistency issues. Common patterns this team has had before: {patterns_str}."


def merge_node(state: GraphState) -> dict:
    seen = set()
    merged = []
    for finding in state["findings"]:
        key = (finding.get("file"), finding.get("line"), finding.get("agent"), finding.get("message"))
        if key not in seen:
            seen.add(key)
            merged.append(finding)
    return {"merged": merged}


def fan_out(state: GraphState):
    return [
        Send("static_analysis", state),
        Send("security", state),
        Send("style", state),
        Send("architecture", state),
    ]


def build_graph() -> StateGraph:
    builder = StateGraph(GraphState)

    builder.add_node("static_analysis", make_node("static_analysis", PROMPTS["static_analysis"]))
    builder.add_node("security", make_node("security", PROMPTS["security"]))
    builder.add_node("style", make_node("style", _style_prompt))
    builder.add_node("architecture", make_node("architecture", PROMPTS["architecture"]))
    builder.add_node("merge", merge_node)

    builder.set_conditional_entry_point(fan_out)

    for name in ("static_analysis", "security", "style", "architecture"):
        builder.add_edge(name, "merge")
    builder.add_edge("merge", END)

    return builder.compile()
