"""Interface Streamlit. O módulo estoque guarda as regras de negócio."""
import os
import sqlite3
from pathlib import Path

import streamlit as st

from techstock.db import init_db
from techstock import estoque

BASE = Path(__file__).resolve().parent
mode = os.environ.get("TECHSTOCK_MODE", "demo")
demo = mode != "real"
default_db = BASE / "data" / ("demo.sqlite3" if demo else "estoque.sqlite3")
DB = Path(os.environ.get("TECHSTOCK_DB", default_db))
PRODUCT_COLS = {"sku":"SKU", "name":"Nome", "category":"Categoria", "quantity":"Saldo", "minimum":"Mínimo"}
EVENT_COLS = {"sku":"SKU", "name":"Produto", "kind":"Tipo", "amount":"Quantidade", "note":"Observação", "created_at":"Data UTC"}
KINDS = {"IN": "Entrada", "OUT": "Saída"}

st.set_page_config(page_title="TechStock | Estoque", page_icon="📦", layout="wide")

def handle(action, success):
    try:
        action()
    except estoque.EstoqueError as exc:
        st.error(str(exc))
    except sqlite3.Error:
        st.error("Não foi possível acessar o banco. Confira o arquivo e tente novamente.")
    else:
        st.session_state["feedback"] = success
        st.rerun()

def table(rows, columns):
    if not rows:
        st.info("Nenhum registro corresponde à seleção.")
        return
    st.dataframe(
        [{title: row[key] for key, title in columns.items()} for row in rows],
        hide_index=True, width="stretch",
    )

def download(rows, columns, filename):
    st.download_button("Baixar CSV", estoque.csv_report(rows, columns), filename, mime="text/csv")

try:
    init_db(DB)
    if demo:
        estoque.seed_demo(DB)
    catalog = estoque.products(DB)
except (sqlite3.Error, OSError):
    st.error("Não foi possível iniciar o banco de dados. Confira a pasta e suas permissões.")
    st.stop()

by_id = {p["id"]:p for p in catalog}

def label(product_id):
    p = by_id[product_id]
    return f"{p['name']} · {p['sku']}"

st.sidebar.title("TechStock")
st.sidebar.caption("Gestão de estoque para pequenos negócios")
page = st.sidebar.radio("Navegação", ["Visão geral", "Produtos", "Movimentar", "Histórico"])
st.caption("GESTÃO DE ESTOQUE / " + ("DEMONSTRAÇÃO" if demo else "BASE LOCAL"))
st.title(page)
if demo:
    st.caption("Dados fictícios. Este painel não representa uma operação real.")
if message := st.session_state.pop("feedback", None):
    st.success(message)

if page == "Visão geral":
    vals = estoque.indicators(DB)
    for col, title, key in zip(st.columns(4), ["Produtos ativos", "Unidades", "Em alerta", "Movimentos"], ["items", "units", "low", "movements"]):
        col.metric(title, vals[key])
    st.subheader("Acompanhe a reposição")
    low = estoque.products(DB, low_only=True)
    if low:
        st.warning(f"{len(low)} produto(s) atingiram o estoque mínimo ou estão abaixo dele.")
        table(low, PRODUCT_COLS)
    else:
        st.success("Nenhum produto ativo está no limite mínimo.")
    if catalog:
        st.subheader("Distribuição por categoria")
        categories = {}
        for item in catalog:
            name = item["category"]
            categories[name] = categories.get(name, 0) + item["quantity"]
        st.bar_chart([{"Categoria": k, "Unidades": v} for k,v in categories.items()], x="Categoria", y="Unidades", horizontal=True)

elif page == "Produtos":
    list_tab, add_tab, edit_tab = st.tabs(["Catálogo", "Cadastrar", "Editar ou excluir"])
    with list_tab:
        left, right = st.columns(2)
        query = left.text_input("Buscar por nome ou SKU")
        categories = ["Todas"] + sorted({p["category"] for p in catalog})
        category = right.selectbox("Filtrar por categoria", categories)
        low_only = st.checkbox("Somente estoque baixo")
        filtered = estoque.products(DB, query, "" if category == "Todas" else category, low_only)
        table(filtered, PRODUCT_COLS)
        download(filtered, PRODUCT_COLS, "techstock-produtos.csv")
    with add_tab:
        with st.form("new"):
            sku = st.text_input("SKU", max_chars=24)
            name = st.text_input("Nome", max_chars=90)
            category_name = st.text_input("Categoria", max_chars=45)
            minimum = st.number_input("Estoque mínimo", min_value=0, max_value=1_000_000, step=1)
            if st.form_submit_button("Cadastrar produto", type="primary"):
                handle(lambda: estoque.create_product(DB, sku, name, category_name, minimum), "Produto cadastrado. Registre uma entrada para abastecer.")
    with edit_tab:
        if not catalog:
            st.info("Cadastre um produto para editar.")
        else:
            chosen = st.selectbox("Produto para editar", list(by_id), format_func=label)
            p = by_id[chosen]
            with st.form(f"edit-{chosen}"):
                sku_e = st.text_input("SKU atual", p["sku"], max_chars=24)
                name_e = st.text_input("Nome do produto", p["name"], max_chars=90)
                cat_e = st.text_input("Categoria do produto", p["category"], max_chars=45)
                min_e = st.number_input("Mínimo", min_value=0, max_value=1_000_000, step=1, value=p["minimum"])
                if st.form_submit_button("Salvar alterações", type="primary"):
                    handle(lambda: estoque.edit_product(DB, chosen, sku_e, name_e, cat_e, min_e), "Produto atualizado.")
            st.caption("A exclusão arquiva o produto e preserva seu histórico. O saldo precisa estar em zero.")
            allow = st.checkbox("Confirmo a exclusão deste produto", key=f"delete-{chosen}")
            if st.button("Excluir produto", disabled=not allow):
                handle(lambda: estoque.archive_product(DB, chosen), "Produto excluído do catálogo. Histórico preservado.")

elif page == "Movimentar":
    if not catalog:
        st.info("Cadastre um produto antes de movimentar o estoque.")
    else:
        chosen = st.selectbox("Produto", list(by_id), format_func=label)
        st.metric("Saldo disponível", by_id[chosen]["quantity"])
        with st.form(f"move-{chosen}"):
            kind = st.radio("Tipo de movimentação", list(KINDS), format_func=KINDS.get, horizontal=True)
            amount = st.number_input("Quantidade", min_value=1, max_value=1_000_000, step=1)
            note = st.text_input("Observação (opcional)", max_chars=200)
            if st.form_submit_button("Registrar movimentação", type="primary"):
                handle(lambda: estoque.move(DB, chosen, kind, amount, note), "Movimentação registrada.")

else:
    left, right = st.columns(2)
    product_filter = left.selectbox("Produto ativo (opcional)", [None, *by_id], format_func=lambda x: label(x) if x else "Todos, inclusive arquivados")
    kind_filter = right.selectbox("Tipo", [None, *KINDS], format_func=lambda x: KINDS.get(x, "Todos"))
    filtered = [dict(row, kind=KINDS[row["kind"]]) for row in estoque.history(DB, product_filter, kind_filter)]
    table(filtered, EVENT_COLS)
    download(filtered, EVENT_COLS, "techstock-movimentacoes.csv")
