"""Notificações de pedido.

Estavam inline no controller, o que impedia reuso por qualquer outro fluxo
(job, importação em lote). Como service, o ponto de troca por uma integração
real — fila, e-mail transacional — é um só.
"""


class NotificationService:
    def __init__(self, logger):
        self._logger = logger

    def pedido_criado(self, pedido_id: int, usuario_id: int) -> None:
        self._logger.info("EMAIL: pedido %s criado para o usuário %s", pedido_id, usuario_id)
        self._logger.info("SMS: pedido %s recebido", pedido_id)
        self._logger.info("PUSH: novo pedido %s recebido pelo sistema", pedido_id)

    def status_alterado(self, pedido_id: int, status: str) -> None:
        if status == "aprovado":
            self._logger.info("NOTIFICAÇÃO: pedido %s aprovado, preparar envio", pedido_id)
        elif status == "cancelado":
            self._logger.info("NOTIFICAÇÃO: pedido %s cancelado, devolver estoque", pedido_id)
