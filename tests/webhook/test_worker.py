import httpx
import pytest

import worker

ARGS = ["pr-1", 7, "acme/shop", "aaa", 1]


@pytest.fixture
def failed(monkeypatch):
    marked = []

    async def mark_failed(pr_id):
        marked.append(pr_id)

    monkeypatch.setattr(worker, "mark_failed", mark_failed)
    return marked


def answer(monkeypatch, result):
    calls = []

    def post(self, url, json, timeout):
        calls.append(url)
        request = httpx.Request("POST", url)
        if isinstance(result, type):
            raise result("boom", request=request)
        return httpx.Response(result, request=request)

    monkeypatch.setattr(httpx.Client, "post", post)
    return calls


def test_success_is_sent_once(monkeypatch, failed):
    calls = answer(monkeypatch, 202)

    assert worker.analyze_pr.apply(args=ARGS).successful()
    assert len(calls) == 1
    assert failed == []


def test_server_error_is_retried_then_marked_failed(monkeypatch, failed):
    calls = answer(monkeypatch, 500)

    assert worker.analyze_pr.apply(args=ARGS).failed()
    assert len(calls) == 4
    assert failed == ["pr-1"]


def test_timeout_is_not_retried(monkeypatch, failed):
    calls = answer(monkeypatch, httpx.ReadTimeout)

    assert worker.analyze_pr.apply(args=ARGS).failed()
    assert len(calls) == 1
    assert failed == ["pr-1"]
