"""Mapa de rotas de tasks. Caminho, método e destino — nada além disso.

Este arquivo tinha 300 linhas: validava, consultava, calculava "atrasada" e
formatava resposta. Agora ele pode ser lido como um índice.

A factory recebe o controller pronto: é isso que mantém a camada de rotas sem
nenhum conhecimento de banco.
"""
from flask import Blueprint


def create_task_blueprint(controller) -> Blueprint:
    bp = Blueprint('tasks', __name__)
    # /tasks/search e /tasks/stats vêm antes por clareza; o conversor <int:> já
    # impede que "search" seja capturado como id.
    bp.add_url_rule('/tasks/search', 'search_tasks', controller.procurar, methods=['GET'])
    bp.add_url_rule('/tasks/stats', 'task_stats', controller.estatisticas, methods=['GET'])
    bp.add_url_rule('/tasks', 'get_tasks', controller.listar, methods=['GET'])
    bp.add_url_rule('/tasks', 'create_task', controller.criar, methods=['POST'])
    bp.add_url_rule('/tasks/<int:task_id>', 'get_task', controller.buscar, methods=['GET'])
    bp.add_url_rule('/tasks/<int:task_id>', 'update_task', controller.atualizar, methods=['PUT'])
    bp.add_url_rule('/tasks/<int:task_id>', 'delete_task', controller.deletar, methods=['DELETE'])
    return bp
