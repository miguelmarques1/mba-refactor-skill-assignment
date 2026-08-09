"""Operações administrativas sobre o banco.

Escopo deliberadamente pequeno: comandos fixos, nunca SQL vindo do cliente. O
endpoint que executava SQL arbitrário foi removido, não movido para cá.
"""
from src.config.database import Database

TABELAS_EM_ORDEM_DE_DEPENDENCIA = ("itens_pedido", "pedidos", "produtos", "usuarios")


class AdminModel:
    def __init__(self, database: Database):
        self._db = database

    def contagens(self) -> dict:
        """Uma consulta para as três contagens usadas pelo health check."""
        with self._db.connection() as conn:
            row = conn.execute("""
                SELECT (SELECT COUNT(*) FROM produtos) AS produtos,
                       (SELECT COUNT(*) FROM usuarios) AS usuarios,
                       (SELECT COUNT(*) FROM pedidos)  AS pedidos
            """).fetchone()
        return {"produtos": row["produtos"], "usuarios": row["usuarios"],
                "pedidos": row["pedidos"]}

    def reset(self) -> None:
        with self._db.transaction() as conn:
            for tabela in TABELAS_EM_ORDEM_DE_DEPENDENCIA:
                conn.execute(f"DELETE FROM {tabela}")  # nomes fixos, nunca do cliente
