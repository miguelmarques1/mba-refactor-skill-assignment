"""Produto — persistência e invariantes da entidade.

Toda query de produto vive aqui. Nenhuma linha desta camada conhece `request`,
`jsonify` ou código de status HTTP.
"""
from src.config.database import Database

CATEGORIAS_VALIDAS = ("informatica", "moveis", "vestuario", "geral", "eletronicos", "livros")
NOME_TAMANHO_MINIMO = 2
NOME_TAMANHO_MAXIMO = 200

CAMPOS_PUBLICOS = ("id", "nome", "descricao", "preco", "estoque", "categoria", "ativo", "criado_em")


def _to_dict(row) -> dict:
    return {campo: row[campo] for campo in CAMPOS_PUBLICOS}


class ProdutoModel:
    def __init__(self, database: Database):
        self._db = database

    # ---------- invariantes da entidade ----------

    @staticmethod
    def validar(nome, preco, estoque, categoria=None, validar_categoria=True) -> str | None:
        """Regras que valem para um produto independentemente de HTTP.

        Devolve a mensagem de erro ou `None`. Chamada por criação e atualização,
        que antes tinham cópias divergentes desta mesma validação.
        """
        if preco is None or preco < 0:
            return "Preço não pode ser negativo"
        if estoque is None or estoque < 0:
            return "Estoque não pode ser negativo"
        if len(nome) < NOME_TAMANHO_MINIMO:
            return "Nome muito curto"
        if len(nome) > NOME_TAMANHO_MAXIMO:
            return "Nome muito longo"
        if validar_categoria and categoria not in CATEGORIAS_VALIDAS:
            return "Categoria inválida. Válidas: " + str(list(CATEGORIAS_VALIDAS))
        return None

    # ---------- persistência ----------

    def get_all(self) -> list[dict]:
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM produtos").fetchall()
            return [_to_dict(row) for row in rows]

    def get_by_id(self, produto_id: int) -> dict | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
            return _to_dict(row) if row else None

    def create(self, nome, descricao, preco, estoque, categoria) -> int:
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO produtos (nome, descricao, preco, estoque, categoria)"
                " VALUES (?, ?, ?, ?, ?)",
                (nome, descricao, preco, estoque, categoria),
            )
            return cursor.lastrowid

    def update(self, produto_id, nome, descricao, preco, estoque, categoria) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?,"
                " categoria = ? WHERE id = ?",
                (nome, descricao, preco, estoque, categoria, produto_id),
            )
            return cursor.rowcount > 0

    def delete(self, produto_id: int) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
            return cursor.rowcount > 0

    def search(self, termo=None, categoria=None, preco_min=None, preco_max=None) -> list[dict]:
        """Busca com filtros opcionais.

        O SQL cresce com placeholders e os valores crescem em uma lista paralela —
        nunca por concatenação do valor. O curinga `%` do LIKE vai no parâmetro.
        """
        sql = "SELECT * FROM produtos WHERE 1=1"
        params: list = []
        if termo:
            sql += " AND (nome LIKE ? OR descricao LIKE ?)"
            params.extend([f"%{termo}%", f"%{termo}%"])
        if categoria:
            sql += " AND categoria = ?"
            params.append(categoria)
        if preco_min is not None:
            sql += " AND preco >= ?"
            params.append(preco_min)
        if preco_max is not None:
            sql += " AND preco <= ?"
            params.append(preco_max)

        with self._db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_to_dict(row) for row in rows]

    def count(self) -> int:
        with self._db.connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
