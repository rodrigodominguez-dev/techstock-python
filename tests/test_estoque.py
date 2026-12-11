import csv
import io
from concurrent.futures import ThreadPoolExecutor

import pytest

from techstock.db import init_db
from techstock import estoque as e


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.sqlite3"
    init_db(path)
    return path


def product(db, sku="TESTE", name="Cabo USB-C", category="Acessórios", minimum=3):
    return e.create_product(db, sku, name, category, minimum)


def test_crud_and_filters(db):
    p = product(db)
    assert e.products(db, "cabo")[0]["quantity"] == 0
    assert e.products(db, category="Expedição") == []
    e.edit_product(db, p, "novo", "Etiqueta", "Expedição", 2)
    assert e.products(db, "NOVO", "Expedição")[0]["minimum"] == 2
    e.archive_product(db, p)
    assert e.products(db) == []
    with pytest.raises(e.EstoqueError):
        e.edit_product(db, p, "novo", "Etiqueta", "Expedição", 0)


@pytest.mark.parametrize("field,value", [("sku"," "),("name",""),("category",""),("minimum",-1),("minimum",True)])
def test_validation(db, field, value):
    data = dict(sku="A", name="Cabo", category="Acessórios", minimum=1)
    data[field] = value
    with pytest.raises(e.EstoqueError):
        e.create_product(db, **data)


def test_duplicate_sku(db):
    product(db, "ab")
    with pytest.raises(e.EstoqueError, match="SKU"):
        product(db, " AB ")


def test_movements_low_threshold_and_failed_withdrawal(db):
    p = product(db)
    assert e.move(db, p, "IN", 10) == 10
    assert e.move(db, p, "OUT", 7, "Venda") == 3
    assert e.indicators(db) == dict(items=1, units=3, low=1, movements=2)
    assert len(e.products(db, low_only=True)) == 1
    with pytest.raises(e.EstoqueError, match="insuficiente"):
        e.move(db, p, "OUT", 4)
    assert e.products(db)[0]["quantity"] == 3
    assert len(e.history(db)) == 2
    assert e.history(db, p, "OUT")[0]["note"] == "Venda"


@pytest.mark.parametrize("kind,amount", [("X",1),("IN",0),("OUT",1.5),("IN",-1)])
def test_invalid_movement(db, kind, amount):
    p = product(db)
    with pytest.raises(e.EstoqueError):
        e.move(db, p, kind, amount)
    assert e.history(db) == []


def test_archive_keeps_history_and_rejects_positive_stock(db):
    p = product(db)
    e.move(db, p, "IN", 2)
    with pytest.raises(e.EstoqueError, match="Zere"):
        e.archive_product(db, p)
    e.move(db, p, "OUT", 2)
    e.archive_product(db, p)
    assert e.products(db) == []
    assert len(e.history(db, p)) == 2
    with pytest.raises(e.EstoqueError):
        e.move(db, p, "IN", 1)


def test_simultaneous_withdrawals(db):
    p = product(db)
    e.move(db, p, "IN", 6)
    def withdrawal(_):
        try:
            e.move(db, p, "OUT", 5)
            return True
        except e.EstoqueError:
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(withdrawal, range(2))) == [False, True]
    assert e.products(db)[0]["quantity"] == 1
    assert len(e.history(db, p, "OUT")) == 1


def test_literal_search_and_csv(db):
    product(db, name="Etiqueta d'água")
    assert len(e.products(db, "d'água")) == 1
    assert e.products(db, "%") == []
    content = e.csv_report([{"name":"=Texto","note":"á;texto"}], {"name":"Nome","note":"Observação"})
    assert list(csv.DictReader(io.StringIO(content.decode("utf-8-sig")),delimiter=";")) == [
        {"Nome":"'"+ "=Texto", "Observação":"á;texto"}
    ]


def test_fixture_demo_is_reproducible(db):
    assert e.seed_demo(db)
    assert not e.seed_demo(db)
    assert e.indicators(db) == dict(items=5, units=54, low=2, movements=8)
