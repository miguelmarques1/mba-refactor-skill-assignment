"""Acesso ao banco — só conecta.

Criar schema e popular dados são responsabilidades de `scripts/init_db.py` e
`scripts/seed_db.py`. Aqui não há DDL nem seed, e não há conexão global: cada
escopo recebe a sua e a devolve no `finally`, inclusive quando há exceção.
"""
import sqlite3
from contextlib import contextmanager


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path

    @contextmanager
    def connection(self):
        """Conexão com ciclo de vida explícito, fechada mesmo em caso de erro."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        """Escopo transacional: commit no sucesso, rollback em qualquer exceção.

        O `BEGIN` é explícito porque o driver `sqlite3` opera em autocommit por
        padrão — sem ele, cada `execute` de escrita seria sua própria transação e
        um `commit()` no fim não protegeria as escritas anteriores.
        """
        with self.connection() as conn:
            conn.execute("BEGIN")
            try:
                yield conn
            except Exception:
                conn.rollback()
                raise
            else:
                conn.commit()
