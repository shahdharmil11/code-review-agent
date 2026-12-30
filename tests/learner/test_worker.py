import httpx

import worker


def test_learning_task_is_registered():
    assert "trigger_learning" in worker.app.tasks


def test_learning_task_calls_the_learner(monkeypatch):
    sent = {}

    def post(self, url, json, timeout):
        sent.update(url=url, json=json)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.Client, "post", post)

    worker.trigger_learning("acme/shop", "pr-1")

    assert sent == {"url": "http://learner:8004/learn", "json": {"repo_full_name": "acme/shop", "pr_id": "pr-1"}}
