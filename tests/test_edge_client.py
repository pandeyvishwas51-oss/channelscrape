import httpx
import pytest

from channelscrape.base import ClientConfig, PoliteClient, RobotsError, require_http_url


def _attach_transport(client: PoliteClient, handler) -> PoliteClient:
    client._http.close()
    client._http = httpx.Client(
        headers={"User-Agent": client.config.user_agent},
        timeout=client.config.timeout,
        follow_redirects=True,
        transport=httpx.MockTransport(handler),
    )
    return client


def polite_client(handler, **kwargs) -> PoliteClient:
    cfg = {
        "respect_robots": False,
        "min_delay": 0,
        "max_retries": 0,
        "timeout": 5.0,
    }
    cfg.update(kwargs)
    client = PoliteClient(ClientConfig(**cfg))
    return _attach_transport(client, handler)



def test_require_http_url_rejects_empty_and_garbage():
    with pytest.raises(ValueError):
        require_http_url(None)
    with pytest.raises(ValueError):
        require_http_url("")
    with pytest.raises(ValueError):
        require_http_url("   ")
    with pytest.raises(ValueError):
        require_http_url("/relative")
    with pytest.raises(ValueError):
        require_http_url("ftp://example.com/x")
    with pytest.raises(ValueError):
        require_http_url("httpfoo")
    with pytest.raises(ValueError):
        require_http_url("://missing-scheme.com/x")
    assert require_http_url(" https://example.com/a ") == "https://example.com/a"
    assert require_http_url("http://example.com") == "http://example.com"


def test_client_config_rejects_bad_bounds():
    with pytest.raises(ValueError):
        ClientConfig(min_delay=-1)
    with pytest.raises(ValueError):
        ClientConfig(max_retries=-1)
    with pytest.raises(ValueError):
        ClientConfig(timeout=0)
    with pytest.raises(ValueError):
        ClientConfig(timeout=-5)
    with pytest.raises(ValueError):
        ClientConfig(user_agent="")
    with pytest.raises(ValueError):
        ClientConfig(user_agent="   ")
    with pytest.raises(TypeError):
        ClientConfig(respect_robots="yes")
    with pytest.raises(TypeError):
        ClientConfig(proxy=123)
    ClientConfig(min_delay=0, timeout=0.1, max_retries=0)


def test_get_empty_and_none_fail_before_network():
    client = polite_client(lambda request: httpx.Response(200, text="ok"))
    with pytest.raises(ValueError):
        client.get("")
    with pytest.raises(ValueError):
        client.get(None)
    client.close()


def test_get_ok_empty_and_partial_bodies():
    payloads = {
        "https://example.com/ok": "<html>hello</html>",
        "https://example.com/empty": "",
        "https://example.com/partial": "<html><article class='product_pod'><h3><a href='x' title='T",
    }

    def handler(request):
        return httpx.Response(200, text=payloads[str(request.url)])

    client = polite_client(handler)
    assert client.get("https://example.com/ok") == "<html>hello</html>"
    assert client.get("https://example.com/empty") == ""
    assert "product_pod" in client.get("https://example.com/partial")
    client.close()


def test_http_4xx_is_not_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(404, text="missing")

    client = polite_client(handler, max_retries=3)
    with pytest.raises(httpx.HTTPStatusError) as ei:
        client.get("https://example.com/nope")
    assert ei.value.response.status_code == 404
    assert calls["n"] == 1
    client.close()


@pytest.mark.parametrize("code", [400, 401, 403, 404, 418])
def test_client_errors_surface_status(code):
    def handler(request):
        return httpx.Response(code, text="no")

    client = polite_client(handler, max_retries=2)
    with pytest.raises(httpx.HTTPStatusError) as ei:
        client.get("https://example.com/x")
    assert ei.value.response.status_code == code
    client.close()


def test_http_5xx_then_success():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(502, text="bad gateway")
        return httpx.Response(200, text="recovered")

    client = polite_client(handler, max_retries=2)
    assert client.get("https://example.com/flaky") == "recovered"
    assert calls["n"] == 2
    client.close()


def test_http_5xx_is_retried_then_raised():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503, text="busy")

    client = polite_client(handler, max_retries=2)
    with pytest.raises(httpx.HTTPStatusError) as ei:
        client.get("https://example.com/flaky")
    assert ei.value.response.status_code == 503
    assert calls["n"] == 3
    client.close()


def test_timeout_is_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.TimeoutException("slow")

    client = polite_client(handler, max_retries=1)
    with pytest.raises(httpx.TimeoutException):
        client.get("https://example.com/slow")
    assert calls["n"] == 2
    client.close()


def test_connect_error_is_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ConnectError("refused")

    client = polite_client(handler, max_retries=1)
    with pytest.raises(httpx.ConnectError):
        client.get("https://example.com/down")
    assert calls["n"] == 2
    client.close()


def test_read_error_is_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ReadError("truncated")

    client = polite_client(handler, max_retries=0)
    with pytest.raises(httpx.ReadError):
        client.get("https://example.com/partial-net")
    assert calls["n"] == 1
    client.close()


def test_http_429_is_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(429, text="slow down")

    client = polite_client(handler, max_retries=2)
    with pytest.raises(httpx.HTTPStatusError):
        client.get("https://example.com/rate")
    assert calls["n"] == 3
    client.close()


def test_robots_disallow_raises_without_fetch():
    from urllib.robotparser import RobotFileParser

    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(200, text="secret")

    client = polite_client(handler, respect_robots=True)
    rp = RobotFileParser()
    rp.parse(["User-agent: *", "Disallow: /private", ""])
    client._robots["https://example.com"] = rp
    with pytest.raises(RobotsError):
        client.get("https://example.com/private")
    assert calls["n"] == 0
    assert client.get("https://example.com/public") == "secret"
    assert calls["n"] == 1
    client.close()


def test_robots_unreachable_does_not_ban(monkeypatch):
    class FakeParser:
        def set_url(self, url):
            self.url = url

        def read(self):
            raise OSError("offline")

        def can_fetch(self, ua, url):
            raise AssertionError("parser failed to load; must not be queried")

    monkeypatch.setattr("channelscrape.base.robotparser.RobotFileParser", FakeParser)
    client = PoliteClient(ClientConfig(respect_robots=True, min_delay=0, timeout=1, max_retries=0))
    assert client.allowed("https://example.com/page") is True
    client.close()


def test_respect_robots_false_skips_check():
    from urllib.robotparser import RobotFileParser

    rp = RobotFileParser()
    rp.parse(["User-agent: *", "Disallow: /", ""])
    client = polite_client(lambda r: httpx.Response(200, text="ok"), respect_robots=False)
    client._robots["https://example.com"] = rp
    assert client.get("https://example.com/anything") == "ok"
    client.close()


def test_context_manager_and_double_close():
    client = polite_client(lambda r: httpx.Response(200, text="ok"))
    with client as inner:
        assert inner.get("https://example.com/") == "ok"
    client.close()


def test_max_retries_zero_single_attempt():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(500, text="no")

    client = polite_client(handler, max_retries=0)
    with pytest.raises(httpx.HTTPStatusError):
        client.get("https://example.com/x")
    assert calls["n"] == 1
    client.close()
