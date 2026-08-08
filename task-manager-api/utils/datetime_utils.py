"""Relógio da aplicação.

`datetime.utcnow()` está deprecated no Python 3.12+ e aparecia 18 vezes no
projeto. O substituto direto (`datetime.now(timezone.utc)`) devolve um datetime
*aware*, e as colunas `DateTime` deste schema guardam valores *naive* — misturar
os dois quebraria as comparações de `due_date` e mudaria o formato das datas já
serializadas nas respostas.

Então o passo aqui é o conservador: mesma semântica de antes (UTC naive), sem a
API deprecated. Migrar o schema para colunas timezone-aware é uma tarefa própria,
com a sua própria validação — e está registrada no relatório.
"""
from datetime import datetime, timezone


def utcnow() -> datetime:
    """Instante atual em UTC, sem tzinfo — compatível com as colunas existentes."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
