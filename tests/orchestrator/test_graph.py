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


def test_severity_is_limited_to_three_levels(monkeypatch):
    words = {"critical": "error", "High": "error", "medium": "warning", "low": "info", "style": "info", None: "info"}
    items = [{"file": "a.py", "line": 1, "severity": w, "message": str(w)} for w in words]
    reply_with(monkeypatch, json.dumps(items))

    merged = run()["merged"]

    assert {f["message"]: f["severity"] for f in merged} == {str(w): level for w, level in words.items()}


def test_odd_model_output_does_not_break_the_review(monkeypatch):
    items = ["not a finding", {"file": "a.py", "line": "12-14", "message": "Range"}, {"file": "a.py", "line": None}]
    reply_with(monkeypatch, json.dumps(items))

    assert {(f["message"], f["line"]) for f in run()["merged"]} == {("Range", 12)}


def test_agents_see_new_file_line_numbers(monkeypatch):
    calls = reply_with(monkeypatch, "[]")
    diff = "\n".join(["+++ b/a.py", "@@ -1,3 +10,3 @@ def f():", " a", "-b", "+c", " d", "@@ -30 +40 @@", "+e"])

    run(diff)

    assert calls[0]["messages"][1]["content"].split("\n") == [
        "+++ b/a.py",
        "@@ -1,3 +10,3 @@ def f():",
        "10  a",
        "-b",
        "11 +c",
        "12  d",
        "@@ -30 +40 @@",
        "40 +e",
    ]
