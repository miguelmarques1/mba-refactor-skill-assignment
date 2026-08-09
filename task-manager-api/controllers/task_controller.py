"""Orquestração das operações de task.

Valida o formato do payload, delega regra e persistência ao model e traduz o
resultado em resposta HTTP. Nenhuma consulta é montada aqui.
"""
from flask import jsonify, request

from database import db
from middlewares.errors import NotFoundError, ValidationError
from models.category import Category
from models.task import Task, taxa_de_conclusao
from models.user import User
from utils.datetime_utils import utcnow


class TaskController:
    def __init__(self, logger):
        self._logger = logger

    def listar(self):
        tasks = Task.listar_com_relacoes()
        return jsonify([t.to_dict(with_overdue=True, with_relations=True) for t in tasks]), 200

    def buscar(self, task_id):
        return jsonify(self._obrigatoria(task_id).to_dict(with_overdue=True)), 200

    def criar(self):
        dados = self._payload()

        task = Task()
        task.title = self._titulo_valido(dados.get('title'))
        task.description = dados.get('description', '')
        task.status = self._status_valido(dados.get('status', 'pending'))
        task.priority = self._prioridade_valida(dados.get('priority', 3))
        task.user_id = self._usuario_existente(dados.get('user_id'))
        task.category_id = self._categoria_existente(dados.get('category_id'))
        if dados.get('due_date'):
            task.due_date = self._data_valida(dados['due_date'])
        if dados.get('tags'):
            task.tags = self._tags(dados['tags'])

        db.session.add(task)
        db.session.commit()
        self._logger.info("Task criada: %s - %s", task.id, task.title)
        return jsonify(task.to_dict()), 201

    def atualizar(self, task_id):
        task = self._obrigatoria(task_id)
        dados = self._payload()

        # Só os campos presentes no payload são tocados — atualização parcial,
        # como na versão anterior. As regras, porém, agora são as mesmas da
        # criação: antes as duas rotas tinham cópias que já divergiam.
        if 'title' in dados:
            task.title = self._titulo_valido(dados['title'])
        if 'description' in dados:
            task.description = dados['description']
        if 'status' in dados:
            task.status = self._status_valido(dados['status'])
        if 'priority' in dados:
            task.priority = self._prioridade_valida(dados['priority'])
        if 'user_id' in dados:
            task.user_id = self._usuario_existente(dados['user_id'])
        if 'category_id' in dados:
            task.category_id = self._categoria_existente(dados['category_id'])
        if 'due_date' in dados:
            task.due_date = self._data_valida(dados['due_date']) if dados['due_date'] else None
        if 'tags' in dados:
            task.tags = self._tags(dados['tags'])

        task.updated_at = utcnow()
        db.session.commit()
        self._logger.info("Task atualizada: %s", task.id)
        return jsonify(task.to_dict()), 200

    def deletar(self, task_id):
        task = self._obrigatoria(task_id)
        db.session.delete(task)
        db.session.commit()
        self._logger.info("Task deletada: %s", task_id)
        return jsonify({'message': 'Task deletada com sucesso'}), 200

    def procurar(self):
        tasks = Task.buscar(
            termo=request.args.get('q', ''),
            status=request.args.get('status', ''),
            priority=request.args.get('priority', ''),
            user_id=request.args.get('user_id', ''),
        )
        return jsonify([t.to_dict() for t in tasks]), 200

    def estatisticas(self):
        por_status = Task.contar_por_status()
        total = sum(por_status.values())
        return jsonify({
            'total': total,
            'pending': por_status['pending'],
            'in_progress': por_status['in_progress'],
            'done': por_status['done'],
            'cancelled': por_status['cancelled'],
            'overdue': Task.contar_atrasadas(),
            'completion_rate': taxa_de_conclusao(por_status['done'], total),
        }), 200

    # ---------- helpers de entrada ----------

    @staticmethod
    def _payload() -> dict:
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError('Dados inválidos')
        return dados

    @staticmethod
    def _obrigatoria(task_id) -> Task:
        task = db.session.get(Task, task_id)
        if task is None:
            raise NotFoundError('Task não encontrada')
        return task

    @staticmethod
    def _titulo_valido(titulo):
        if erro := Task.validar_titulo(titulo):
            raise ValidationError(erro)
        return titulo

    @staticmethod
    def _status_valido(status):
        if erro := Task.validar_status(status):
            raise ValidationError(erro)
        return status

    @staticmethod
    def _prioridade_valida(prioridade):
        if erro := Task.validar_prioridade(prioridade):
            raise ValidationError(erro)
        return prioridade

    @staticmethod
    def _usuario_existente(user_id):
        if user_id and User.get(user_id) is None:
            raise NotFoundError('Usuário não encontrado')
        return user_id

    @staticmethod
    def _categoria_existente(category_id):
        if category_id and Category.get(category_id) is None:
            raise NotFoundError('Categoria não encontrada')
        return category_id

    @staticmethod
    def _data_valida(valor):
        from datetime import datetime
        try:
            return datetime.strptime(valor, '%Y-%m-%d')
        except (TypeError, ValueError):
            raise ValidationError('Formato de data inválido. Use YYYY-MM-DD') from None

    @staticmethod
    def _tags(tags):
        return ','.join(tags) if isinstance(tags, list) else tags
