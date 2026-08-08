"""Índice da API e health check.

Eram duas funções soltas dentro de `app.py`, fora de qualquer blueprint — uma
segunda convenção de roteamento competindo com a dos blueprints.
"""
from flask import jsonify

from utils.datetime_utils import utcnow

VERSAO = '1.0'


class HealthController:
    def index(self):
        return jsonify({'message': 'Task Manager API', 'version': VERSAO}), 200

    def health(self):
        return jsonify({'status': 'ok', 'timestamp': str(utcnow())}), 200
