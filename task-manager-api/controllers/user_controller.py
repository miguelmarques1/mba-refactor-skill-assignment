"""Orquestração das operações de usuário e do login."""
from flask import jsonify, request

from database import db
from middlewares.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from models.task import Task
from models.user import User


class UserController:
    def __init__(self, logger):
        self._logger = logger

    def listar(self):
        usuarios = User.listar()
        contagem = Task.produtividade_por_usuario()
        return jsonify([
            {**u.to_dict(), 'task_count': contagem.get(u.id, {}).get('total', 0)}
            for u in usuarios
        ]), 200

    def buscar(self, user_id):
        usuario = self._obrigatorio(user_id)
        dados = usuario.to_dict()
        dados['tasks'] = [t.to_dict() for t in usuario.tasks]
        return jsonify(dados), 200

    def criar(self):
        dados = self._payload()
        nome = dados.get('name')
        email = dados.get('email')
        senha = dados.get('password')
        role = dados.get('role', 'user')

        if not nome:
            raise ValidationError('Nome é obrigatório')
        self._validar(User.validar_email(email))
        self._validar(User.validar_senha(senha))
        if User.por_email(email) is not None:
            raise ConflictError('Email já cadastrado')
        self._validar(User.validar_role(role))

        usuario = User()
        usuario.name = nome
        usuario.email = email
        usuario.set_password(senha)
        usuario.role = role

        db.session.add(usuario)
        db.session.commit()
        self._logger.info("Usuário criado: %s - %s", usuario.id, usuario.name)
        return jsonify(usuario.to_dict()), 201

    def atualizar(self, user_id):
        usuario = self._obrigatorio(user_id)
        dados = self._payload()

        if 'name' in dados:
            usuario.name = dados['name']
        if 'email' in dados:
            self._validar(User.validar_email(dados['email']))
            existente = User.por_email(dados['email'])
            if existente and existente.id != user_id:
                raise ConflictError('Email já cadastrado')
            usuario.email = dados['email']
        if 'password' in dados:
            self._validar(User.validar_senha(dados['password']))
            usuario.set_password(dados['password'])
        if 'role' in dados:
            self._validar(User.validar_role(dados['role']))
            usuario.role = dados['role']
        if 'active' in dados:
            usuario.active = dados['active']

        db.session.commit()
        return jsonify(usuario.to_dict()), 200

    def deletar(self, user_id):
        """As tasks vão junto pela cascata declarada no relacionamento.

        A versão anterior carregava as tasks e as apagava em um laço, fora de
        qualquer bloco transacional — uma falha no meio deixava metade apagada.
        """
        usuario = self._obrigatorio(user_id)
        db.session.delete(usuario)
        db.session.commit()
        self._logger.info("Usuário deletado: %s", user_id)
        return jsonify({'message': 'Usuário deletado com sucesso'}), 200

    def tasks_do_usuario(self, user_id):
        usuario = self._obrigatorio(user_id)
        return jsonify([t.resumo() for t in usuario.tasks]), 200

    def login(self):
        dados = self._payload()
        email = dados.get('email')
        senha = dados.get('password')
        if not email or not senha:
            raise ValidationError('Email e senha são obrigatórios')

        usuario = User.por_email(email)
        # Mensagem idêntica para e-mail inexistente e senha errada: distingui-las
        # permitiria enumerar quais e-mails estão cadastrados.
        if usuario is None or not usuario.check_password(senha):
            self._logger.info("Login falhou para %s", email)
            raise UnauthorizedError('Credenciais inválidas')
        if not usuario.active:
            raise ForbiddenError('Usuário inativo')

        # `check_password` regrava o hash quando encontra o formato MD5 legado.
        db.session.commit()
        return jsonify({
            'message': 'Login realizado com sucesso',
            'user': usuario.to_dict(),
            # ATENÇÃO: token de mentira, mantido para não quebrar o contrato.
            # Não é assinado, não expira e nenhuma outra rota o verifica — as 20
            # rotas restantes continuam anônimas. Emitir um JWT real é uma tarefa
            # própria; este é o único lugar que precisará mudar (SEC-007 no
            # relatório de auditoria).
            'token': 'fake-jwt-token-' + str(usuario.id),
        }), 200

    # ---------- helpers ----------

    @staticmethod
    def _payload() -> dict:
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError('Dados inválidos')
        return dados

    @staticmethod
    def _obrigatorio(user_id) -> User:
        usuario = User.get(user_id)
        if usuario is None:
            raise NotFoundError('Usuário não encontrado')
        return usuario

    @staticmethod
    def _validar(erro: str | None) -> None:
        if erro:
            raise ValidationError(erro)
