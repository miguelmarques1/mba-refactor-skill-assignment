"""Logging da aplicação, com nível vindo da configuração.

Substitui os 12 `print()` espalhados pelo caminho de requisição, que não tinham
nível, timestamp nem destino configurável.
"""
import logging


def configure_logging(level: str = "INFO") -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    )
    return logging.getLogger("loja")
