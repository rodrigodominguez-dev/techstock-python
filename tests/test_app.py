from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_streamlit_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("TECHSTOCK_DB", str(tmp_path / "app.sqlite3"))
    monkeypatch.setenv("TECHSTOCK_MODE", "real")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py").run()
    assert not app.exception and app.metric[0].value == "0"
    app.sidebar.radio[0].set_value("Produtos").run()
    app.text_input[1].set_value("APP-1")
    app.text_input[2].set_value("Produto da interface")
    app.text_input[3].set_value("Teste")
    app.button[0].click().run()
    assert not app.exception and "cadastrado" in app.success[0].value
    app.sidebar.radio[0].set_value("Movimentar").run()
    app.number_input[0].set_value(3)
    app.button[0].click().run()
    assert app.metric[0].value == "3"
    next(el for el in app.radio if el.label == "Tipo de movimentação").set_value("OUT")
    app.number_input[0].set_value(4)
    app.button[0].click().run()
    assert "insuficiente" in app.error[0].value
    assert app.metric[0].value == "3"
    app.sidebar.radio[0].set_value("Histórico").run()
    assert not app.exception and len(app.dataframe[0].value) == 1


def test_demo_dashboard_shows_seeded_data(tmp_path, monkeypatch):
    monkeypatch.setenv("TECHSTOCK_DB", str(tmp_path / "demo.sqlite3"))
    monkeypatch.setenv("TECHSTOCK_MODE", "demo")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py").run()
    assert not app.exception
    assert [el.value for el in app.metric] == ["5", "54", "2", "8"]
    assert len(app.dataframe[0].value) == 2
