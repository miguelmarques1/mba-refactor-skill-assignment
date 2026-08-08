"""Mapa de rotas de categorias.

Extraídas de `report_routes.py`, onde estavam por acidente histórico.
"""
from flask import Blueprint


def create_category_blueprint(controller) -> Blueprint:
    bp = Blueprint('categories', __name__)
    bp.add_url_rule('/categories', 'get_categories', controller.listar, methods=['GET'])
    bp.add_url_rule('/categories', 'create_category', controller.criar, methods=['POST'])
    bp.add_url_rule('/categories/<int:cat_id>', 'update_category',
                    controller.atualizar, methods=['PUT'])
    bp.add_url_rule('/categories/<int:cat_id>', 'delete_category',
                    controller.deletar, methods=['DELETE'])
    return bp
