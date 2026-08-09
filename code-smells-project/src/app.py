"""Composition root.

Único trabalho deste arquivo: montar o grafo de objetos e ligar o servidor. Não
há query, regra de negócio, DDL nem seed aqui — criar schema é
`scripts/init_db.py` e popular é `scripts/seed_db.py`.

Como a montagem é explícita, um teste consegue construir a aplicação com
`Database(":memory:")` e outras `Settings` sem que nenhum model ou controller
precise saber disso.
"""
from flask import Flask
from flask_cors import CORS

from src.config.database import Database
from src.config.settings import Settings
from src.controllers.admin_controller import AdminController
from src.controllers.health_controller import HealthController
from src.controllers.pedido_controller import PedidoController
from src.controllers.produto_controller import ProdutoController
from src.controllers.relatorio_controller import RelatorioController
from src.controllers.usuario_controller import UsuarioController
from src.middlewares.errors import register_error_handlers
from src.middlewares.logging_config import configure_logging
from src.models.admin_model import AdminModel
from src.models.pedido_model import PedidoModel
from src.models.produto_model import ProdutoModel
from src.models.relatorio_model import RelatorioModel
from src.models.usuario_model import UsuarioModel
from src.services.notification_service import NotificationService
from src.views.routes import (
    create_admin_blueprint,
    create_health_blueprint,
    create_pedido_blueprint,
    create_produto_blueprint,
    create_relatorio_blueprint,
    create_usuario_blueprint,
)


def create_app(settings: Settings | None = None, database: Database | None = None) -> Flask:
    settings = settings or Settings()
    database = database or Database(settings.db_path)
    logger = configure_logging(settings.log_level)

    app = Flask(__name__)
    app.config["SECRET_KEY"] = settings.secret_key
    app.config["DEBUG"] = settings.debug
    CORS(app, origins=settings.cors_origins)

    notifications = NotificationService(logger)

    produto_model = ProdutoModel(database)
    usuario_model = UsuarioModel(database)
    pedido_model = PedidoModel(database)
    relatorio_model = RelatorioModel(database)
    admin_model = AdminModel(database)

    app.register_blueprint(create_produto_blueprint(
        ProdutoController(produto_model, logger)))
    app.register_blueprint(create_usuario_blueprint(
        UsuarioController(usuario_model, logger)))
    app.register_blueprint(create_pedido_blueprint(
        PedidoController(pedido_model, notifications, logger)))
    app.register_blueprint(create_relatorio_blueprint(
        RelatorioController(relatorio_model)))
    app.register_blueprint(create_health_blueprint(
        HealthController(admin_model)))
    app.register_blueprint(create_admin_blueprint(
        AdminController(admin_model, settings, logger)))

    register_error_handlers(app, logger)
    return app
