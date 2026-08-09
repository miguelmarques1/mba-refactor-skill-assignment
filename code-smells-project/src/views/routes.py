"""Mapa de rotas — caminho, método e destino. Nada além disso.

Um único caminho de registro para todas as rotas. Na versão anterior conviviam
duas convenções (`add_url_rule` para 16 rotas e `@app.route` para outras 3), e as
rotas soltas eram justamente as mais perigosas — ficavam invisíveis para quem lia
o bloco de registro.

Cada blueprint é criado por uma factory que recebe o controller já montado: é
isso que permite injetar dependências sem que a camada de rotas conheça o banco.
"""
from flask import Blueprint


def create_produto_blueprint(controller) -> Blueprint:
    bp = Blueprint("produtos", __name__)
    bp.add_url_rule("/produtos", "listar_produtos", controller.listar, methods=["GET"])
    bp.add_url_rule("/produtos/busca", "buscar_produtos", controller.procurar, methods=["GET"])
    bp.add_url_rule("/produtos/<int:id>", "buscar_produto", controller.buscar, methods=["GET"])
    bp.add_url_rule("/produtos", "criar_produto", controller.criar, methods=["POST"])
    bp.add_url_rule("/produtos/<int:id>", "atualizar_produto", controller.atualizar, methods=["PUT"])
    bp.add_url_rule("/produtos/<int:id>", "deletar_produto", controller.deletar, methods=["DELETE"])
    return bp


def create_usuario_blueprint(controller) -> Blueprint:
    bp = Blueprint("usuarios", __name__)
    bp.add_url_rule("/usuarios", "listar_usuarios", controller.listar, methods=["GET"])
    bp.add_url_rule("/usuarios/<int:id>", "buscar_usuario", controller.buscar, methods=["GET"])
    bp.add_url_rule("/usuarios", "criar_usuario", controller.criar, methods=["POST"])
    bp.add_url_rule("/login", "login", controller.login, methods=["POST"])
    return bp


def create_pedido_blueprint(controller) -> Blueprint:
    bp = Blueprint("pedidos", __name__)
    bp.add_url_rule("/pedidos", "criar_pedido", controller.criar, methods=["POST"])
    bp.add_url_rule("/pedidos", "listar_todos_pedidos", controller.listar_todos, methods=["GET"])
    bp.add_url_rule("/pedidos/usuario/<int:usuario_id>", "listar_pedidos_usuario",
                    controller.listar_do_usuario, methods=["GET"])
    bp.add_url_rule("/pedidos/<int:pedido_id>/status", "atualizar_status_pedido",
                    controller.atualizar_status, methods=["PUT"])
    return bp


def create_relatorio_blueprint(controller) -> Blueprint:
    bp = Blueprint("relatorios", __name__)
    bp.add_url_rule("/relatorios/vendas", "relatorio_vendas", controller.vendas, methods=["GET"])
    return bp


def create_health_blueprint(controller) -> Blueprint:
    bp = Blueprint("health", __name__)
    bp.add_url_rule("/", "index", controller.index, methods=["GET"])
    bp.add_url_rule("/health", "health_check", controller.check, methods=["GET"])
    return bp


def create_admin_blueprint(controller) -> Blueprint:
    bp = Blueprint("admin", __name__)
    bp.add_url_rule("/admin/reset-db", "reset_database", controller.reset, methods=["POST"])
    # POST /admin/query foi removido: executava SQL arbitrário vindo do corpo da
    # requisição, sem autenticação. Ver reports/audit-project-1.md (SEC-005).
    return bp
