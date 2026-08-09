"""Orquestração das operações de usuário e do login."""
from flask import jsonify, request

from src.middlewares.errors import NotFoundError, UnauthorizedError, ValidationError
from src.models.usuario_model import UsuarioModel


class UsuarioController:
    def __init__(self, model: UsuarioModel, logger):
        self._model = model
        self._logger = logger

    def listar(self):
        return jsonify({"dados": self._model.get_all(), "sucesso": True}), 200

    def buscar(self, id):
        usuario = self._model.get_by_id(id)
        if usuario is None:
            raise NotFoundError("Usuário não encontrado")
        return jsonify({"dados": usuario, "sucesso": True}), 200

    def criar(self):
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError("Dados inválidos")

        nome = dados.get("nome", "")
        email = dados.get("email", "")
        senha = dados.get("senha", "")
        if not nome or not email or not senha:
            raise ValidationError("Nome, email e senha são obrigatórios")

        usuario_id = self._model.create(nome, email, senha)
        self._logger.info("Usuário criado: %s", email)
        return jsonify({"dados": {"id": usuario_id}, "sucesso": True}), 201

    def login(self):
        dados = request.get_json(silent=True) or {}
        email = dados.get("email", "")
        senha = dados.get("senha", "")
        if not email or not senha:
            raise ValidationError("Email e senha são obrigatórios")

        usuario = self._model.authenticate(email, senha)
        if usuario is None:
            # Mensagem idêntica para e-mail inexistente e senha errada: distingui-las
            # permitiria enumerar quais e-mails estão cadastrados.
            self._logger.info("Login falhou para %s", email)
            raise UnauthorizedError("Email ou senha inválidos", with_success=True)

        self._logger.info("Login bem-sucedido para %s", email)
        return jsonify({"dados": usuario, "sucesso": True, "mensagem": "Login OK"}), 200
