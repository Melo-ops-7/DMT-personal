from fastapi.testclient import TestClient

import api.main as main_module
from api.main import create_app


def test_create_app_configures_logging(monkeypatch):
    calls = []
    monkeypatch.setattr(main_module, "configure_logging", lambda: calls.append(True))
    main_module.create_app()
    assert calls == [True]


def test_health():
    c = TestClient(create_app())
    r = c.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0 and body["message"] == "success"
    assert body["data"]["status"] == "ok"
    assert body["traceId"]


def test_ready():
    r = TestClient(create_app()).get("/ready")
    assert r.status_code == 200 and r.json()["code"] == 0


def test_frontend_root_served_when_built():
    index_html = main_module.FRONTEND_DIST_DIR / "index.html"
    if not index_html.is_file():
        return
    r = TestClient(create_app()).get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert '<div id="app"></div>' in r.text
