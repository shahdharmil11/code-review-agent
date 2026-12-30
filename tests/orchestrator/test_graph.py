import json
from types import SimpleNamespace

import graph


def reply_with(monkeypatch, content):
    message = SimpleNamespace(message=SimpleNamespace(content=content))
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[message])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(graph, "client", fake)
    return calls


def run(diff="diff"):
    return graph.build_graph().invoke({"diff": diff, "patterns": [], "findings": []})


def test_each_agent_finding_is_returned_once(monkeypatch):
    item = {"file": "app.py", "line": 3, "severity": "warning", "message": "Unused variable"}
    reply_with(monkeypatch, json.dumps([item, item]))

    merged = run()["merged"]

    assert sorted(f["agent"] for f in merged) == ["architecture", "security", "static_analysis", "style"]
