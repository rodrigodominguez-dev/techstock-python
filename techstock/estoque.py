"""Regras do estoque, independentes da interface."""
import csv
import io
import sqlite3

from .db import connect

class EstoqueError(ValueError):
    """Erro esperado que pode ser exibido na tela."""

def _text(value, label, limit):
    value = value.strip()
    if not value or len(value) > limit:
        raise EstoqueError(f"{label}: informe de 1 a {limit} caracteres.")
    return value

def _integer(value, label, low=0):
    if type(value) is not int or not low <= value <= 1_000_000:
        raise EstoqueError(f"{label}: informe um inteiro entre {low} e 1.000.000.")
    return value

def _fields(sku, name, category, minimum):
    return (_text(sku, "SKU", 24).upper(), _text(name, "Nome", 90),
            _text(category, "Categoria", 45), _integer(minimum, "Estoque mínimo"))

def _active(conn, product_id):
    row = conn.execute("SELECT * FROM products WHERE id=? AND active=1", (product_id,)).fetchone()
    if row is None:
        raise EstoqueError("Produto não encontrado ou arquivado.")
    return row

def create_product(path, sku, name, category, minimum):
    fields = _fields(sku, name, category, minimum)
    try:
        with connect(path) as conn:
            return conn.execute(
                "INSERT INTO products(sku,name,category,minimum) VALUES(?,?,?,?)", fields
            ).lastrowid
    except sqlite3.IntegrityError as exc:
        raise EstoqueError("Esse SKU já existe, inclusive entre arquivados.") from exc

def edit_product(path, product_id, sku, name, category, minimum):
    fields = _fields(sku, name, category, minimum)
    try:
        with connect(path) as conn:
            updated = conn.execute(
                "UPDATE products SET sku=?,name=?,category=?,minimum=? WHERE id=? AND active=1",
                (*fields, product_id),
            )
            if not updated.rowcount:
                raise EstoqueError("Produto não encontrado ou arquivado.")
    except sqlite3.IntegrityError as exc:
        raise EstoqueError("Esse SKU já existe, inclusive entre arquivados.") from exc

def archive_product(path, product_id):
    """Exclusão lógica. Não esconda unidades que ainda estão no estoque."""
    with connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if _active(conn, product_id)["quantity"]:
            raise EstoqueError("Zere o saldo com uma saída antes de excluir.")
        conn.execute("UPDATE products SET active=0 WHERE id=?", (product_id,))

def _record(conn, product_id, kind, amount, note):
    current = _active(conn, product_id)["quantity"]
    balance = current + (amount if kind == "IN" else -amount)
    if balance < 0:
        raise EstoqueError(f"Saldo insuficiente: apenas {current} unidade(s) disponíveis.")
    conn.execute("UPDATE products SET quantity=? WHERE id=?", (balance, product_id))
    conn.execute(
        "INSERT INTO movements(product_id,kind,amount,note) VALUES(?,?,?,?)",
        (product_id, kind, amount, note),
    )
    return balance

def move(path, product_id, kind, amount, note=""):
    """Lê saldo depois de reservar a escrita; saldo e histórico gravam juntos."""
    if kind not in ("IN", "OUT"):
        raise EstoqueError("Movimento deve ser entrada ou saída.")
    _integer(amount, "Quantidade", 1)
    note = note.strip()
    if len(note) > 200:
        raise EstoqueError("A observação pode ter até 200 caracteres.")
    with connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        return _record(conn, product_id, kind, amount, note)

def products(path, query="", category="", low_only=False):
    """Usa fragmentos fixos na instrução; valores sempre vão como parâmetros."""
    sql = "SELECT * FROM products WHERE active=1"
    params = []
    if query.strip():
        sql += " AND (INSTR(LOWER(name), LOWER(?)) > 0 OR INSTR(LOWER(sku), LOWER(?)) > 0)"
        params.extend([query.strip()] * 2)
    if category:
        sql += " AND category=?"
        params.append(category)
    if low_only:
        sql += " AND quantity <= minimum"
    with connect(path) as conn:
        return [dict(row) for row in conn.execute(sql + " ORDER BY name, id", params)]

def history(path, product_id=None, kind=None):
    sql = """SELECT m.id,p.sku,p.name,m.kind,m.amount,m.note,m.created_at
             FROM movements m JOIN products p ON p.id=m.product_id WHERE 1=1"""
    params = []
    if product_id is not None:
        sql += " AND m.product_id=?"
        params.append(product_id)
    if kind:
        sql += " AND m.kind=?"
        params.append(kind)
    with connect(path) as conn:
        return [dict(row) for row in conn.execute(sql + " ORDER BY m.created_at DESC,m.id DESC", params)]

def indicators(path):
    with connect(path) as conn:
        return dict(conn.execute("""
            SELECT COUNT(*) AS items, COALESCE(SUM(quantity),0) AS units,
                   COUNT(CASE WHEN quantity <= minimum THEN 1 END) AS low,
                   (SELECT COUNT(*) FROM movements) AS movements
            FROM products WHERE active=1
        """).fetchone())

def csv_report(rows, columns):
    """Protege planilhas de texto interpretado como fórmula."""
    def safe(value):
        if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                      or value.startswith(("\t", "\r", "\n"))):
            return "'" + value
        return value
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(columns.values())
    for row in rows:
        writer.writerow(safe(row[key]) for key in columns)
    return buffer.getvalue().encode("utf-8-sig")

def seed_demo(path):
    """Insere o catálogo fictício uma vez, sem misturar com estoque real."""
    catalog = [
        ("CAB-001", "Cabo USB-C", "Acessórios", 5, 24, 6),
        ("EST-002", "Etiquetas adesivas", "Expedição", 10, 20, 12),
        ("ORG-003", "Caixa organizadora", "Armazenamento", 4, 15, 0),
        ("EXP-004", "Fita de papel", "Expedição", 6, 12, 7),
        ("CAB-005", "Adaptador HDMI", "Acessórios", 3, 8, 0),
    ]
    with connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM products LIMIT 1").fetchone():
            return False
        for sku, name, category, minimum, received, sold in catalog:
            product_id = conn.execute(
                "INSERT INTO products(sku,name,category,minimum) VALUES(?,?,?,?)",
                (sku, name, category, minimum),
            ).lastrowid
            _record(conn, product_id, "IN", received, "Entrada fictícia")
            if sold:
                _record(conn, product_id, "OUT", sold, "Saída fictícia")
    return True
