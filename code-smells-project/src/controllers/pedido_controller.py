"""Orquestração do fluxo de pedidos."""
from flask import jsonify, request

from src.middlewares.errors import ValidationError
from src.models.pedido_model import STATUS_VALIDOS, PedidoError, PedidoModel
from src.services.notification_service import NotificationService


class PedidoController:
    def __init__(self, model: PedidoModel, notifications: NotificationService, logger):
        self._model = model
        self._notifications = notifications
        self._logger = logger

    def criar(self):
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError("Dados inválidos")

        usuario_id = dados.get("usuario_id")
        itens = dados.get("itens", [])
        if not usuario_id:
            raise ValidationError("Usuario ID é obrigatório")
        if not itens:
            raise ValidationError("Pedido deve ter pelo menos 1 item")

        try:
            resultado = self._model.criar(usuario_id, itens)
        except PedidoError as erro:
            # Regra de negócio violada (produto inexistente, estoque insuficiente):
            # 400 com o mesmo envelope da versão anterior.
            raise ValidationError(str(erro), with_success=True) from erro

        self._notifications.pedido_criado(resultado["pedido_id"], usuario_id)
        return jsonify({"dados": resultado, "sucesso": True,
                        "mensagem": "Pedido criado com sucesso"}), 201

    def listar_todos(self):
        return jsonify({"dados": self._model.get_all(), "sucesso": True}), 200

    def listar_do_usuario(self, usuario_id):
        return jsonify({"dados": self._model.get_by_usuario(usuario_id), "sucesso": True}), 200

    def atualizar_status(self, pedido_id):
        dados = request.get_json(silent=True) or {}
        novo_status = dados.get("status", "")
        if novo_status not in STATUS_VALIDOS:
            raise ValidationError("Status inválido")

        self._model.atualizar_status(pedido_id, novo_status)
        self._notifications.status_alterado(pedido_id, novo_status)
        return jsonify({"sucesso": True, "mensagem": "Status atualizado"}), 200
