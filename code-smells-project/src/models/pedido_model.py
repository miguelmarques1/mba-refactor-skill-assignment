"""Pedido — persistência, cálculo do total e baixa de estoque.

Duas correções estruturais em relação à versão anterior: o fluxo de criação
inteiro roda em uma transação, e a listagem deixou de fazer N+1.
"""
from collections import defaultdict

from src.config.database import Database

STATUS_VALIDOS = ("pendente", "aprovado", "enviado", "entregue", "cancelado")


class PedidoError(Exception):
    """Regra de negócio violada — o controller traduz para HTTP."""


class PedidoModel:
    def __init__(self, database: Database):
        self._db = database

    def criar(self, usuario_id: int, itens: list[dict]) -> dict:
        """Cria pedido, itens e baixa de estoque atomicamente.

        Os produtos são carregados uma única vez em um dicionário indexado por id
        e reusados na validação e na escrita — antes eram dois laços de consultas
        que podiam ler preços diferentes e fechar um pedido cujo total não batia
        com a soma dos itens.
        """
        ids = [int(item["produto_id"]) for item in itens]
        quantidades = [int(item["quantidade"]) for item in itens]

        with self._db.transaction() as conn:
            produtos = self._carregar_produtos(conn, ids)

            total = 0.0
            for produto_id, quantidade in zip(ids, quantidades):
                produto = produtos.get(produto_id)
                if produto is None:
                    raise PedidoError(f"Produto {produto_id} não encontrado")
                if produto["estoque"] < quantidade:
                    raise PedidoError(f"Estoque insuficiente para {produto['nome']}")
                total += produto["preco"] * quantidade

            pedido_id = conn.execute(
                "INSERT INTO pedidos (usuario_id, status, total) VALUES (?, 'pendente', ?)",
                (usuario_id, total),
            ).lastrowid

            for produto_id, quantidade in zip(ids, quantidades):
                conn.execute(
                    "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario)"
                    " VALUES (?, ?, ?, ?)",
                    (pedido_id, produto_id, quantidade, produtos[produto_id]["preco"]),
                )
                # A guarda `estoque >= ?` no próprio UPDATE fecha a janela em que
                # duas requisições simultâneas passam ambas pela validação e
                # deixam o estoque negativo.
                baixa = conn.execute(
                    "UPDATE produtos SET estoque = estoque - ?"
                    " WHERE id = ? AND estoque >= ?",
                    (quantidade, produto_id, quantidade),
                )
                if baixa.rowcount == 0:
                    raise PedidoError(
                        f"Estoque insuficiente para {produtos[produto_id]['nome']}"
                    )

        return {"pedido_id": pedido_id, "total": total}

    def get_by_usuario(self, usuario_id: int) -> list[dict]:
        return self._listar("WHERE usuario_id = ?", (usuario_id,))

    def get_all(self) -> list[dict]:
        return self._listar()

    def atualizar_status(self, pedido_id: int, novo_status: str) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE pedidos SET status = ? WHERE id = ?", (novo_status, pedido_id)
            )
            return cursor.rowcount > 0

    def count(self) -> int:
        with self._db.connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]

    # ---------- internos ----------

    @staticmethod
    def _carregar_produtos(conn, ids: list[int]) -> dict[int, dict]:
        if not ids:
            return {}
        # A f-string interpola apenas os placeholders `?`, nunca os valores —
        # é a única forma segura de montar um IN de tamanho variável.
        placeholders = ",".join("?" * len(ids))
        rows = conn.execute(
            f"SELECT id, nome, preco, estoque FROM produtos WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
        return {row["id"]: dict(row) for row in rows}

    def _listar(self, filtro: str = "", params: tuple = ()) -> list[dict]:
        """Duas consultas no total, independentemente do número de pedidos.

        A versão anterior abria um cursor por pedido e outro por item: 1 + N + N×M
        idas ao banco para montar a mesma resposta.
        """
        with self._db.connection() as conn:
            pedidos = [
                {
                    "id": row["id"],
                    "usuario_id": row["usuario_id"],
                    "status": row["status"],
                    "total": row["total"],
                    "criado_em": row["criado_em"],
                    "itens": [],
                }
                for row in conn.execute(f"SELECT * FROM pedidos {filtro}", params).fetchall()
            ]
            if not pedidos:
                return []

            ids = [pedido["id"] for pedido in pedidos]
            placeholders = ",".join("?" * len(ids))
            itens = conn.execute(
                "SELECT i.pedido_id, i.produto_id, i.quantidade, i.preco_unitario,"
                "       p.nome AS produto_nome"
                "  FROM itens_pedido i"
                "  LEFT JOIN produtos p ON p.id = i.produto_id"
                f" WHERE i.pedido_id IN ({placeholders})",
                ids,
            ).fetchall()

        por_pedido = defaultdict(list)
        for item in itens:
            por_pedido[item["pedido_id"]].append({
                "produto_id": item["produto_id"],
                "produto_nome": item["produto_nome"] or "Desconhecido",
                "quantidade": item["quantidade"],
                "preco_unitario": item["preco_unitario"],
            })

        for pedido in pedidos:
            pedido["itens"] = por_pedido.get(pedido["id"], [])
        return pedidos
