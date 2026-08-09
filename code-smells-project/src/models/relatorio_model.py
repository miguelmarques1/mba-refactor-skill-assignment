"""Relatório de vendas — agregação e regra de desconto.

A regra de desconto vive aqui, e não no controller, porque ela continua valendo
fora de uma requisição HTTP: um relatório enviado por e-mail ou um job noturno
usam exatamente a mesma faixa.
"""
from src.config.database import Database

# (faturamento mínimo, taxa) — avaliadas em ordem decrescente.
FAIXAS_DESCONTO = ((10_000, 0.10), (5_000, 0.05), (1_000, 0.02))


def desconto_por_faturamento(faturamento: float) -> float:
    for minimo, taxa in FAIXAS_DESCONTO:
        if faturamento > minimo:
            return faturamento * taxa
    return 0.0


class RelatorioModel:
    def __init__(self, database: Database):
        self._db = database

    def vendas(self) -> dict:
        """Uma consulta agregada no lugar de cinco `SELECT COUNT` separados."""
        with self._db.connection() as conn:
            row = conn.execute("""
                SELECT COUNT(*)                                          AS total_pedidos,
                       COALESCE(SUM(total), 0)                           AS faturamento,
                       SUM(CASE WHEN status = 'pendente'  THEN 1 ELSE 0 END) AS pendentes,
                       SUM(CASE WHEN status = 'aprovado'  THEN 1 ELSE 0 END) AS aprovados,
                       SUM(CASE WHEN status = 'cancelado' THEN 1 ELSE 0 END) AS cancelados
                  FROM pedidos
            """).fetchone()

        total_pedidos = row["total_pedidos"]
        faturamento = row["faturamento"] or 0
        desconto = desconto_por_faturamento(faturamento)

        return {
            "total_pedidos": total_pedidos,
            "faturamento_bruto": round(faturamento, 2),
            "desconto_aplicavel": round(desconto, 2),
            "faturamento_liquido": round(faturamento - desconto, 2),
            "pedidos_pendentes": row["pendentes"] or 0,
            "pedidos_aprovados": row["aprovados"] or 0,
            "pedidos_cancelados": row["cancelados"] or 0,
            "ticket_medio": round(faturamento / total_pedidos, 2) if total_pedidos else 0,
        }
