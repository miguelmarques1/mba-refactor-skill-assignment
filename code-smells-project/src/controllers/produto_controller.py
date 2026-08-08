"""Orquestração das operações de produto.

Valida o formato do payload (assunto de protocolo), delega regra e persistência
ao model e traduz o resultado em resposta HTTP. Nenhuma linha de SQL.
"""
from flask import jsonify, request

from src.middlewares.errors import NotFoundError, ValidationError
from src.models.produto_model import ProdutoModel

CAMPOS_OBRIGATORIOS = (("nome", "Nome é obrigatório"),
                       ("preco", "Preço é obrigatório"),
                       ("estoque", "Estoque é obrigatório"))


class ProdutoController:
    def __init__(self, model: ProdutoModel, logger):
        self._model = model
        self._logger = logger

    def listar(self):
        produtos = self._model.get_all()
        self._logger.info("Listando %s produtos", len(produtos))
        return jsonify({"dados": produtos, "sucesso": True}), 200

    def buscar(self, id):
        produto = self._model.get_by_id(id)
        if produto is None:
            raise NotFoundError("Produto não encontrado", with_success=True)
        return jsonify({"dados": produto, "sucesso": True}), 200

    def criar(self):
        dados = self._payload()
        campos = self._extrair(dados)

        erro = self._model.validar(campos["nome"], campos["preco"],
                                   campos["estoque"], campos["categoria"])
        if erro:
            raise ValidationError(erro)

        produto_id = self._model.create(**campos)
        self._logger.info("Produto criado com ID %s", produto_id)
        return jsonify({"dados": {"id": produto_id}, "sucesso": True,
                        "mensagem": "Produto criado"}), 201

    def atualizar(self, id):
        if self._model.get_by_id(id) is None:
            raise NotFoundError("Produto não encontrado")

        dados = self._payload()
        campos = self._extrair(dados)

        # A versão anterior não validava tamanho de nome nem categoria na
        # atualização, então `PUT` aceitava o que `POST` rejeitava. Agora as duas
        # rotas passam pela mesma regra do model.
        erro = self._model.validar(campos["nome"], campos["preco"],
                                   campos["estoque"], campos["categoria"])
        if erro:
            raise ValidationError(erro)

        self._model.update(id, **campos)
        return jsonify({"sucesso": True, "mensagem": "Produto atualizado"}), 200

    def deletar(self, id):
        if self._model.get_by_id(id) is None:
            raise NotFoundError("Produto não encontrado")
        self._model.delete(id)
        self._logger.info("Produto %s deletado", id)
        return jsonify({"sucesso": True, "mensagem": "Produto deletado"}), 200

    def procurar(self):
        termo = request.args.get("q", "")
        categoria = request.args.get("categoria")
        preco_min = self._como_float(request.args.get("preco_min"), "preco_min")
        preco_max = self._como_float(request.args.get("preco_max"), "preco_max")

        resultados = self._model.search(termo, categoria, preco_min, preco_max)
        return jsonify({"dados": resultados, "total": len(resultados), "sucesso": True}), 200

    # ---------- helpers de entrada ----------

    @staticmethod
    def _payload() -> dict:
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError("Dados inválidos")
        return dados

    @staticmethod
    def _extrair(dados: dict) -> dict:
        for campo, mensagem in CAMPOS_OBRIGATORIOS:
            if campo not in dados:
                raise ValidationError(mensagem)
        return {
            "nome": dados["nome"],
            "descricao": dados.get("descricao", ""),
            "preco": dados["preco"],
            "estoque": dados["estoque"],
            "categoria": dados.get("categoria", "geral"),
        }

    @staticmethod
    def _como_float(valor, campo):
        if valor in (None, ""):
            return None
        try:
            return float(valor)
        except (TypeError, ValueError):
            raise ValidationError(f"Parâmetro {campo} inválido") from None
