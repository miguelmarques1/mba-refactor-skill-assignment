"""Logging da aplicação, com nível vindo da configuração.

Substitui as 15 chamadas de `print()` no caminho de requisição — que eram, na
prática, o único registro de erro que o projeto tinha.
"""
import logging


def configure_logging(level: str = "INFO") -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    )
    return logging.getLogger("task-manager")
