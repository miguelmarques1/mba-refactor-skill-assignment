"""Mapa de rotas de relatórios."""
from flask import Blueprint


def create_report_blueprint(controller) -> Blueprint:
    bp = Blueprint('reports', __name__)
    bp.add_url_rule('/reports/summary', 'summary_report', controller.resumo, methods=['GET'])
    bp.add_url_rule('/reports/user/<int:user_id>', 'user_report',
                    controller.por_usuario, methods=['GET'])
    return bp
