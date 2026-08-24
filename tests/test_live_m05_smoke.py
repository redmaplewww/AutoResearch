from __future__ import annotations

import importlib.util
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def smoke_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "live_m05_smoke.py"
    spec = importlib.util.spec_from_file_location("live_m05_smoke", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parser_requires_exactly_one_live_mode(smoke_module):
    with pytest.raises(SystemExit):
        smoke_module.build_parser().parse_args([])
    with pytest.raises(SystemExit):
        smoke_module.build_parser().parse_args(["--oa-only", "--e2e"])


def test_configuration_status_does_not_expose_secret(smoke_module):
    secret = "person@example.test;super-secret-api-key"
    assert smoke_module.configured_label(secret) == "yes"
    assert smoke_module.configured_label("") == "no"


def test_oa_only_missing_email_short_circuits_before_application(monkeypatch, smoke_module, capsys):
    class Settings:
        unpaywall_email = None

    monkeypatch.setattr(smoke_module, "get_settings", lambda: Settings())
    monkeypatch.setattr(
        smoke_module,
        "AutoResearchApplication",
        lambda *_args, **_kwargs: pytest.fail("application must not be created"),
    )

    result = smoke_module._oa_only(Namespace(doi="10.0000/example", project_id="live"))

    assert result == 2
    output = capsys.readouterr().out
    assert "UNPAYWALL_EMAIL configured: no" in output
    assert "10.0000/example" not in output


def test_e2e_missing_llm_short_circuits_before_application(monkeypatch, smoke_module, capsys):
    class Settings:
        llm_configured = False

    monkeypatch.setattr(smoke_module, "get_settings", lambda: Settings())
    monkeypatch.setattr(
        smoke_module,
        "AutoResearchApplication",
        lambda *_args, **_kwargs: pytest.fail("application must not be created"),
    )

    result = smoke_module._e2e(
        Namespace(idea="private research idea", project_id="live", per_connector_limit=3)
    )

    assert result == 2
    output = capsys.readouterr().out
    assert "LLM configured: no" in output
    assert "private research idea" not in output


def test_generated_live_project_ids_are_isolated(monkeypatch, smoke_module):
    values = iter(["first", "second"])
    monkeypatch.setattr(smoke_module.secrets, "token_hex", lambda _size: next(values))

    first = smoke_module._generated_project_id()
    second = smoke_module._generated_project_id()

    assert first.startswith("live-m05-smoke-")
    assert second.startswith("live-m05-smoke-")
    assert first != second


def test_existing_pdf_refuses_explicit_project_id(tmp_path, monkeypatch, smoke_module, capsys):
    full_text = tmp_path / "existing" / "02_literature" / "full_text"
    full_text.mkdir(parents=True)
    (full_text / "old.pdf").write_bytes(b"old")

    class Settings:
        unpaywall_email = "configured"
        projects_dir = tmp_path

    monkeypatch.setattr(smoke_module, "get_settings", lambda: Settings())
    monkeypatch.setattr(
        smoke_module,
        "AutoResearchApplication",
        lambda *_args, **_kwargs: pytest.fail("stale state must short-circuit before application"),
    )

    result = smoke_module._oa_only(Namespace(doi="10.0000/example", project_id="existing"))

    assert result == 2
    assert "Refusing to reuse a project ID with existing PDFs" in capsys.readouterr().out


def _mock_e2e_application(tmp_path: Path, diagnostics: list[str]):
    pdf_path = tmp_path / "fresh.pdf"
    pdf_path.write_bytes(b"fresh")
    paper = SimpleNamespace(
        paper_id="paper-live",
        title="Live paper",
        full_text_path=str(pdf_path),
    )

    class Store:
        def list(self, *_args, **_kwargs):
            return [{"paper_id": paper.paper_id}]

        def events(self, _project_id):
            return [
                {
                    "event_type": "papers.search_completed",
                    "payload": {"paper_ids": [paper.paper_id], "deferred_paper_ids": []},
                }
            ]

        def get(self, _kind, _record_id):
            return {"status": "open_access"}

    class Application:
        settings = SimpleNamespace(projects_dir=tmp_path)
        projects = SimpleNamespace(get=lambda _project_id: {"project_id": "run"})
        store = Store()
        orchestrator_agent = SimpleNamespace(
            scope=lambda _state: {"search_queries": ["one", "two", "three"], "diagnostics": []}
        )
        search = SimpleNamespace(
            search=lambda *_args, **_kwargs: SimpleNamespace(
                papers=[paper], diagnostics=diagnostics
            )
        )
        reader = SimpleNamespace(read=lambda _paper: (SimpleNamespace(locators=["p.1"]), None))

        def close(self):
            pass

    return Application()


def _configured_settings(tmp_path: Path, llm_api_key: str = ""):
    class Settings:
        llm_configured = True
        projects_dir = tmp_path

        def __init__(self):
            self.llm_api_key = llm_api_key

        def model_copy(self, **_kwargs):
            return self

    return Settings()


def test_e2e_batch_failure_returns_nonzero_despite_readable_pdf(
    tmp_path, monkeypatch, smoke_module, capsys
):
    settings = _configured_settings(tmp_path)
    application = _mock_e2e_application(
        tmp_path,
        [
            "LLM semantic screening failed for batch 1 (1 papers): "
            "RuntimeError; batch retained unscored."
        ],
    )
    monkeypatch.setattr(smoke_module, "get_settings", lambda: settings)
    monkeypatch.setattr(smoke_module, "AutoResearchApplication", lambda _settings: application)

    result = smoke_module._e2e(Namespace(idea="idea", project_id="run", per_connector_limit=3))

    assert result == 1
    assert "LLM semantic screening batch failures: 1" in capsys.readouterr().out


def test_e2e_clean_mocked_flow_succeeds_without_exposing_secret(
    tmp_path, monkeypatch, smoke_module, capsys
):
    secret = "super-secret-relay-key"
    settings = _configured_settings(tmp_path, secret)
    application = _mock_e2e_application(tmp_path, [])
    monkeypatch.setattr(smoke_module, "get_settings", lambda: settings)
    monkeypatch.setattr(smoke_module, "AutoResearchApplication", lambda _settings: application)

    result = smoke_module._e2e(Namespace(idea="idea", project_id="run", per_connector_limit=3))

    assert result == 0
    output = capsys.readouterr().out
    assert "Full search-to-Reader chain completed: yes" in output
    assert secret not in output
