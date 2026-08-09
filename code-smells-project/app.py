"""Entry point de desenvolvimento.

Mantido na raiz para que `python app.py` continue funcionando, como no README
original. Toda a montagem da aplicação está em `src/app.py`; aqui só ficam o
carregamento da configuração e a subida do servidor.

Antes de rodar pela primeira vez:

    python -m scripts.init_db     # cria o schema
    python -m scripts.seed_db     # popula dados de desenvolvimento
"""
import sqlite3
import sys

from src.app import create_app
from src.config.database import Database
from src.config.settings import Settings

settings = Settings()
database = Database(settings.db_path)
app = create_app(settings, database)


def _schema_pronto() -> bool:
    try:
        with database.connection() as conn:
            conn.execute("SELECT 1 FROM produtos LIMIT 1")
        return True
    except sqlite3.OperationalError:
        return False


if __name__ == "__main__":
    if not _schema_pronto():
        print(f"Schema ausente em '{settings.db_path}'. Rode primeiro:")
        print("  python -m scripts.init_db")
        print("  python -m scripts.seed_db")
        sys.exit(1)

    print("=" * 50)
    print("SERVIDOR INICIADO")
    print(f"Rodando em http://{settings.host}:{settings.port}")
    print("=" * 50)
    app.run(host=settings.host, port=settings.port, debug=settings.debug)
