"""Cria o schema do banco. Só isso.

Antes, `db.create_all()` rodava no nível do módulo de `app.py`, ou seja, no
import — qualquer teste que importasse a aplicação já teria criado o banco antes
de conseguir configurá-lo.

    python -m scripts.init_db
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app  # noqa: E402
from database import db  # noqa: E402


def main() -> None:
    with app.app_context():
        db.create_all()
    print(f"Schema criado em {app.config['SQLALCHEMY_DATABASE_URI']}")


if __name__ == '__main__':
    main()
