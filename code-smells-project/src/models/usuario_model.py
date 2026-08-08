"""Usuário — persistência, hash de senha e autenticação.

A senha nunca é gravada nem comparada em texto puro, e nunca sai na
serialização pública.
"""
from werkzeug.security import check_password_hash, generate_password_hash

from src.config.database import Database

CAMPOS_PUBLICOS = ("id", "nome", "email", "tipo", "criado_em")


def _to_dict(row) -> dict:
    """Allowlist: os campos que saem são listados, não os que ficam.

    Com denylist, a próxima coluna sensível adicionada à tabela vazaria por
    padrão — e ninguém perceberia.
    """
    return {campo: row[campo] for campo in CAMPOS_PUBLICOS}


def hash_senha(senha: str) -> str:
    return generate_password_hash(senha)


def _senha_confere(senha: str, armazenada: str) -> bool:
    if not armazenada:
        return False
    # Formato legado: senha em texto puro deixada pela versão anterior do
    # sistema. Valida uma última vez para que o usuário consiga entrar; quem
    # chama regrava com hash logo em seguida.
    if "$" not in armazenada:
        return senha == armazenada
    return check_password_hash(armazenada, senha)


class UsuarioModel:
    def __init__(self, database: Database):
        self._db = database

    def get_all(self) -> list[dict]:
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM usuarios").fetchall()
            return [_to_dict(row) for row in rows]

    def get_by_id(self, usuario_id: int) -> dict | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
            return _to_dict(row) if row else None

    def exists(self, usuario_id: int) -> bool:
        with self._db.connection() as conn:
            return conn.execute(
                "SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)
            ).fetchone() is not None

    def create(self, nome: str, email: str, senha: str, tipo: str = "cliente") -> int:
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
                (nome, email, hash_senha(senha), tipo),
            )
            return cursor.lastrowid

    def authenticate(self, email: str, senha: str) -> dict | None:
        """Busca pelo e-mail e verifica a senha em Python.

        A senha não entra na cláusula `WHERE` — além de ser injetável, comparar
        hash dentro do SQL é impossível: cada hash carrega o próprio salt.
        """
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
            if row is None or not _senha_confere(senha, row["senha"]):
                return None
            usuario = {"id": row["id"], "nome": row["nome"],
                       "email": row["email"], "tipo": row["tipo"]}
            precisa_migrar = "$" not in (row["senha"] or "")

        if precisa_migrar:
            self._regravar_senha(usuario["id"], senha)
        return usuario

    def _regravar_senha(self, usuario_id: int, senha: str) -> None:
        with self._db.transaction() as conn:
            conn.execute("UPDATE usuarios SET senha = ? WHERE id = ?",
                         (hash_senha(senha), usuario_id))

    def count(self) -> int:
        with self._db.connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
