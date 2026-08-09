"""Relatórios.

Toda a agregação passou para o model. A versão anterior disparava 12 `count()`
separados, carregava a tabela inteira de tasks para contar as atrasadas e ainda
fazia uma consulta por usuário dentro de um laço.
"""
from datetime import timedelta

from flask import jsonify

from middlewares.errors import NotFoundError
from models.category import Category
from models.task import Task, taxa_de_conclusao
from models.user import User
from utils.datetime_utils import utcnow

DIAS_DE_ATIVIDADE_RECENTE = 7


class ReportController:
    def resumo(self):
        por_status = Task.contar_por_status()
        por_prioridade = Task.contar_por_prioridade()
        atrasadas = Task.listar_atrasadas()
        desde = utcnow() - timedelta(days=DIAS_DE_ATIVIDADE_RECENTE)
        produtividade = Task.produtividade_por_usuario()

        return jsonify({
            'generated_at': str(utcnow()),
            'overview': {
                'total_tasks': Task.total(),
                'total_users': User.total(),
                'total_categories': Category.total(),
            },
            'tasks_by_status': por_status,
            'tasks_by_priority': {
                'critical': por_prioridade[1],
                'high': por_prioridade[2],
                'medium': por_prioridade[3],
                'low': por_prioridade[4],
                'minimal': por_prioridade[5],
            },
            'overdue': {
                'count': len(atrasadas),
                'tasks': [{
                    'id': t.id,
                    'title': t.title,
                    'due_date': str(t.due_date),
                    'days_overdue': (utcnow() - t.due_date).days,
                } for t in atrasadas],
            },
            'recent_activity': {
                'tasks_created_last_7_days': Task.contar_criadas_desde(desde),
                'tasks_completed_last_7_days': Task.contar_concluidas_desde(desde),
            },
            'user_productivity': [{
                'user_id': u.id,
                'user_name': u.name,
                'total_tasks': produtividade.get(u.id, {}).get('total', 0),
                'completed_tasks': produtividade.get(u.id, {}).get('done', 0),
                'completion_rate': taxa_de_conclusao(
                    produtividade.get(u.id, {}).get('done', 0),
                    produtividade.get(u.id, {}).get('total', 0),
                ),
            } for u in User.listar()],
        }), 200

    def por_usuario(self, user_id):
        usuario = User.get(user_id)
        if usuario is None:
            raise NotFoundError('Usuário não encontrado')

        stats = Task.estatisticas_do_usuario(user_id)
        por_status = stats['por_status']
        return jsonify({
            'user': {'id': usuario.id, 'name': usuario.name, 'email': usuario.email},
            'statistics': {
                'total_tasks': stats['total'],
                'done': por_status['done'],
                'pending': por_status['pending'],
                'in_progress': por_status['in_progress'],
                'cancelled': por_status['cancelled'],
                'overdue': stats['atrasadas'],
                'high_priority': stats['alta_prioridade'],
                'completion_rate': taxa_de_conclusao(por_status['done'], stats['total']),
            },
        }), 200
