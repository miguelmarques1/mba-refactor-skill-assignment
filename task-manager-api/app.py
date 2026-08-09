"""Composition root.

Único trabalho deste arquivo: montar o grafo de objetos e ligar o servidor.

O `db.create_all()` que rodava no nível do módulo saiu daqui: qualquer
`import app` — inclusive o de um teste ou o do `seed.py` — criava o banco como
efeito colateral, antes de ter a chance de apontar para outro. Criar o schema é
`python -m scripts.init_db`.

`create_app()` recebe `settings` para que um teste possa construir a aplicação
apontando para um banco em memória sem tocar em variável de ambiente.
"""
from flask import Flask
from flask_cors import CORS

from config.settings import Settings
from controllers.category_controller import CategoryController
from controllers.health_controller import HealthController
from controllers.report_controller import ReportController
from controllers.task_controller import TaskController
from controllers.user_controller import UserController
from database import db
from middlewares.errors import register_error_handlers
from middlewares.logging_config import configure_logging
from routes.category_routes import create_category_blueprint
from routes.health_routes import create_health_blueprint
from routes.report_routes import create_report_blueprint
from routes.task_routes import create_task_blueprint
from routes.user_routes import create_user_blueprint

# Importados para que o SQLAlchemy registre os mapeamentos antes de create_all.
from models import category, task, user  # noqa: F401


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or Settings()
    logger = configure_logging(settings.log_level)

    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = settings.database_uri
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = settings.secret_key

    CORS(app, origins=settings.cors_origins)
    db.init_app(app)

    app.register_blueprint(create_task_blueprint(TaskController(logger)))
    app.register_blueprint(create_user_blueprint(UserController(logger)))
    app.register_blueprint(create_category_blueprint(CategoryController(logger)))
    app.register_blueprint(create_report_blueprint(ReportController()))
    app.register_blueprint(create_health_blueprint(HealthController()))

    register_error_handlers(app, db, logger)
    return app


settings = Settings()
app = create_app(settings)


if __name__ == '__main__':
    app.run(debug=settings.debug, host=settings.host, port=settings.port)
