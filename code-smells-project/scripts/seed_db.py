"""Popula o banco com dados de demonstração. Só isso.

Antes, o seed rodava dentro de `get_db()`: qualquer conexão em qualquer ambiente
plantava 13 registros, incluindo um `admin@loja.com` com senha `admin123` em
texto puro. Agora é um comando explícito, que só faz sentido em desenvolvimento:

    python -m scripts.seed_db

As senhas são gravadas com hash — semente insegura é a origem silenciosa de
credencial fraca em produção.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config.database import Database  # noqa: E402
from src.config.settings import Settings  # noqa: E402
from src.models.usuario_model import hash_senha  # noqa: E402

PRODUTOS = [
    ("Notebook Gamer", "Notebook potente para jogos", 5999.99, 10, "informatica"),
    ("Mouse Wireless", "Mouse sem fio ergonômico", 89.90, 50, "informatica"),
    ("Teclado Mecânico", "Teclado mecânico RGB", 299.90, 30, "informatica"),
    ("Monitor 27''", "Monitor 27 polegadas 144hz", 1899.90, 15, "informatica"),
    ("Headset Gamer", "Headset com microfone", 199.90, 25, "informatica"),
    ("Cadeira Gamer", "Cadeira ergonômica", 1299.90, 8, "moveis"),
    ("Webcam HD", "Webcam 1080p", 249.90, 20, "informatica"),
    ("Hub USB", "Hub USB 3.0 7 portas", 79.90, 40, "informatica"),
    ("SSD 1TB", "SSD NVMe 1TB", 449.90, 35, "informatica"),
    ("Camiseta Dev", "Camiseta estampa código", 59.90, 100, "vestuario"),
]

USUARIOS = [
    ("Admin", "admin@loja.com", "admin123", "admin"),
    ("João Silva", "joao@email.com", "123456", "cliente"),
    ("Maria Santos", "maria@email.com", "senha123", "cliente"),
]


def main() -> None:
    settings = Settings()
    database = Database(settings.db_path)

    with database.transaction() as conn:
        if conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0] > 0:
            print("Banco já populado; nada a fazer.")
            return
        conn.executemany(
            "INSERT INTO produtos (nome, descricao, preco, estoque, categoria)"
            " VALUES (?, ?, ?, ?, ?)",
            PRODUTOS,
        )
        conn.executemany(
            "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
            [(nome, email, hash_senha(senha), tipo) for nome, email, senha, tipo in USUARIOS],
        )

    print(f"Seed concluído: {len(PRODUTOS)} produtos, {len(USUARIOS)} usuários.")


if __name__ == "__main__":
    main()
