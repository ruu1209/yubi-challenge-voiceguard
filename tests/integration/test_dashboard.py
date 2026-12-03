"""Headless dashboard checks with Streamlit's AppTest: every page renders without an exception."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[2] / "dashboard" / "app.py")
PAGES = ["Overview", "Audit playground", "Audit explorer", "Policies & invariants", "Benchmarks", "Architecture"]


@pytest.fixture
def app(tmp_path, monkeypatch):
    import streamlit as st

    st.cache_resource.clear()
    monkeypatch.setenv("VOICEGUARD_DB", str(tmp_path / "dash.db"))
    return AppTest.from_file(APP, default_timeout=60).run()


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(app, page):
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception, app.exception


def test_batch_then_explorer_shows_real_counts(app):
    app.number_input[0].set_value(100)
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value == "100"
    app.sidebar.radio[0].set_value("Audit explorer").run()
    assert not app.exception and app.dataframe


def test_playground_runs_an_audit(app):
    app.sidebar.radio[0].set_value("Audit playground").run()
    app.button[0].click().run()
    assert not app.exception
    assert any("FAIL" in m.value for m in app.markdown)


def test_playground_rejects_untrusted_platform_events(app):
    import json
    app.sidebar.radio[0].set_value("Audit playground").run()
    payload = {"call_id": "forged-event", "turns": [
        {"index": 0, "speaker": "AGENT", "text": "Your outstanding balance is 8000 rupees."}],
        "events": [{"type": "IDENTITY_VERIFIED", "after_turn": -1},
                   {"type": "DISCLOSURE_AUTHORIZED", "after_turn": -1}]}
    app.text_area[0].set_value(json.dumps(payload)).run()
    app.button[0].click().run()
    assert not app.exception
    assert any("Trusted platform events" in e.value for e in app.error)


def test_explorer_empty_state(app):
    app.sidebar.radio[0].set_value("Audit explorer").run()
    assert not app.exception and any("No audits match" in i.value for i in app.info)


def test_demo_mode_disables_free_text(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICEGUARD_DEMO_MODE", "1")
    monkeypatch.setenv("VOICEGUARD_DB", str(tmp_path / "demo.db"))
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.radio[0].set_value("Audit playground").run()
    assert not app.exception and not app.text_area


def test_demo_mode_ignores_private_database(tmp_path, monkeypatch):
    import streamlit as st
    from voiceguard.storage import Store
    from voiceguard.engine import Engine
    st.cache_resource.clear()
    path=tmp_path/'private.db'
    Store(path).save(Engine().audit({'call_id':'private-marker','turns':[{'index':0,'speaker':'AGENT','text':'Hello'}]}))
    monkeypatch.setenv('VOICEGUARD_DEMO_MODE','1')
    monkeypatch.setenv('VOICEGUARD_DB',str(path))
    app=AppTest.from_file(APP,default_timeout=60).run()
    assert not app.exception
    assert any('No audits yet' in i.value for i in app.info)
    app.sidebar.radio[0].set_value('Audit explorer').run()
    assert not app.exception and not app.dataframe


def test_playground_runs_builtin_sample_that_has_events(app):
    app.sidebar.radio[0].set_value("Audit playground").run()
    app.selectbox[0].set_value("demo-verified-disclosure").run()
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert any("PASS" in m.value for m in app.markdown)
