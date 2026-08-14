from fastapi.testclient import TestClient

import app.main as main_module
from app.data_loader import load_data


client = TestClient(main_module.app)


def test_http_endpoints_preserve_dashboard_and_report_contracts():
    main_module.get_agent.cache_clear()

    health = client.get("/api/health")
    dashboard = client.get("/api/dashboard")
    report = client.get("/api/report")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert dashboard.status_code == 200
    assert {
        "overview",
        "data_health",
        "agent_steps",
        "products",
        "recommendations",
        "value_breakdown",
        "priority_plan",
        "report",
    } <= dashboard.json().keys()
    assert report.status_code == 200
    assert report.json()["report"] == dashboard.json()["report"]


def test_dashboard_and_report_return_safe_diagnostics_when_files_are_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, "load_data", lambda: load_data(tmp_path))
    main_module.get_agent.cache_clear()
    try:
        dashboard = client.get("/api/dashboard")
        report = client.get("/api/report")
    finally:
        main_module.get_agent.cache_clear()

    assert dashboard.status_code == 200
    assert dashboard.json()["data_health"]["status"] == "attention"
    assert dashboard.json()["priority_plan"] == []
    assert report.status_code == 200
    assert "分析未完成" in report.json()["report"]
