"""CRUD de categorias.

Estava dentro de `report_routes.py` — um arquivo cujo nome e cujo blueprint
dizem respeito a relatórios. Ninguém procurando o CRUD de categorias abriria
aquele arquivo.
"""
from flask import jsonify, request

from database import db
from middlewares.errors import NotFoundError, ValidationError
from models.category import COR_PADRAO, Category


class CategoryController:
    def __init__(self, logger):
        self._logger = logger

    def listar(self):
        contagem = Category.contagem_de_tasks()
        return jsonify([
            {**c.to_dict(), 'task_count': contagem.get(c.id, 0)}
            for c in Category.listar()
        ]), 200

    def criar(self):
        dados = self._payload()
        nome = dados.get('name')
        if not nome:
            raise ValidationError('Nome é obrigatório')

        categoria = Category()
        categoria.name = nome
        categoria.description = dados.get('description', '')
        categoria.color = dados.get('color', COR_PADRAO)

        db.session.add(categoria)
        db.session.commit()
        self._logger.info("Categoria criada: %s", categoria.id)
        return jsonify(categoria.to_dict()), 201

    def atualizar(self, cat_id):
        categoria = self._obrigatoria(cat_id)
        dados = self._payload()

        for campo in ('name', 'description', 'color'):
            if campo in dados:
                setattr(categoria, campo, dados[campo])

        db.session.commit()
        return jsonify(categoria.to_dict()), 200

    def deletar(self, cat_id):
        categoria = self._obrigatoria(cat_id)
        db.session.delete(categoria)
        db.session.commit()
        self._logger.info("Categoria deletada: %s", cat_id)
        return jsonify({'message': 'Categoria deletada'}), 200

    @staticmethod
    def _payload() -> dict:
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError('Dados inválidos')
        return dados

    @staticmethod
    def _obrigatoria(cat_id) -> Category:
        categoria = Category.get(cat_id)
        if categoria is None:
            raise NotFoundError('Categoria não encontrada')
        return categoria
