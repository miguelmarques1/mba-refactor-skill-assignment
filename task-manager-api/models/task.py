"""Task — schema, invariantes e consultas da entidade.

As validações e o cálculo de "atrasado" já existiam aqui e nunca eram chamados:
as rotas reimplementavam tudo à mão, em cinco cópias que já divergiam entre si.
Agora esta é a única definição, e os controllers a consomem.
"""
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from database import db
from utils.datetime_utils import utcnow

STATUS_VALIDOS = ("pending", "in_progress", "done", "cancelled")
STATUS_FINAIS = ("done", "cancelled")
TITULO_MIN, TITULO_MAX = 3, 200
PRIORIDADE_MIN, PRIORIDADE_MAX = 1, 5
PRIORIDADE_PADRAO = 3


class Task(db.Model):
    __tablename__ = 'tasks'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default='pending')
    priority = db.Column(db.Integer, default=PRIORIDADE_PADRAO)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    due_date = db.Column(db.DateTime, nullable=True)
    tags = db.Column(db.String(500), nullable=True)

    # `cascade` declarado no lado dono do relacionamento: apagar um usuário passa
    # a levar as tasks junto, em uma operação, em vez de um laço de DELETEs.
    user = db.relationship('User', backref=db.backref('tasks', cascade='all, delete-orphan'))
    category = db.relationship('Category', backref='tasks')

    # ---------- invariantes ----------

    @classmethod
    def validar_titulo(cls, titulo) -> str | None:
        if not titulo:
            return 'Título é obrigatório'
        if len(titulo) < TITULO_MIN:
            return 'Título muito curto'
        if len(titulo) > TITULO_MAX:
            return 'Título muito longo'
        return None

    @classmethod
    def validar_status(cls, status) -> str | None:
        return None if status in STATUS_VALIDOS else 'Status inválido'

    @classmethod
    def validar_prioridade(cls, prioridade) -> str | None:
        if not isinstance(prioridade, int) or isinstance(prioridade, bool):
            return 'Prioridade deve ser entre 1 e 5'
        if prioridade < PRIORIDADE_MIN or prioridade > PRIORIDADE_MAX:
            return 'Prioridade deve ser entre 1 e 5'
        return None

    def is_overdue(self) -> bool:
        """Definição única de 'atrasada'.

        Estava escrita à mão em cinco lugares, com três níveis de if aninhados
        em cada um — e as cópias já discordavam sobre quando expor o campo.
        """
        return (self.due_date is not None
                and self.due_date < utcnow()
                and self.status not in STATUS_FINAIS)

    # ---------- serialização ----------

    def to_dict(self, *, with_overdue: bool = False, with_relations: bool = False) -> dict:
        data = {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'user_id': self.user_id,
            'category_id': self.category_id,
            'created_at': str(self.created_at),
            'updated_at': str(self.updated_at),
            'due_date': str(self.due_date) if self.due_date else None,
            'tags': self.tags.split(',') if self.tags else [],
        }
        if with_overdue:
            data['overdue'] = self.is_overdue()
        if with_relations:
            data['user_name'] = self.user.name if self.user else None
            data['category_name'] = self.category.name if self.category else None
        return data

    def resumo(self) -> dict:
        """Projeção reduzida usada em `GET /users/<id>/tasks`."""
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'created_at': str(self.created_at),
            'due_date': str(self.due_date) if self.due_date else None,
            'overdue': self.is_overdue(),
        }

    # ---------- consultas ----------

    @classmethod
    def listar_com_relacoes(cls) -> list['Task']:
        """Eager loading: uma consulta extra por relacionamento, não por linha.

        A versão anterior fazia `User.query.get()` e `Category.query.get()` dentro
        do laço — 1 + 2N consultas para montar a listagem.
        """
        return db.session.scalars(
            db.select(cls).options(selectinload(cls.user), selectinload(cls.category))
        ).all()

    @classmethod
    def buscar(cls, termo=None, status=None, priority=None, user_id=None) -> list['Task']:
        consulta = db.select(cls)
        if termo:
            consulta = consulta.where(
                db.or_(cls.title.like(f'%{termo}%'), cls.description.like(f'%{termo}%'))
            )
        if status:
            consulta = consulta.where(cls.status == status)
        if priority:
            consulta = consulta.where(cls.priority == int(priority))
        if user_id:
            consulta = consulta.where(cls.user_id == int(user_id))
        return db.session.scalars(consulta).all()

    @classmethod
    def contar_por_status(cls) -> dict[str, int]:
        """Um GROUP BY no lugar de cinco COUNT separados."""
        linhas = db.session.execute(
            db.select(cls.status, func.count(cls.id)).group_by(cls.status)
        ).all()
        contagens = {status: 0 for status in STATUS_VALIDOS}
        contagens.update({status: total for status, total in linhas})
        return contagens

    @classmethod
    def contar_por_prioridade(cls) -> dict[int, int]:
        linhas = db.session.execute(
            db.select(cls.priority, func.count(cls.id)).group_by(cls.priority)
        ).all()
        contagens = {p: 0 for p in range(PRIORIDADE_MIN, PRIORIDADE_MAX + 1)}
        contagens.update({p: total for p, total in linhas})
        return contagens

    @classmethod
    def _filtro_atrasadas(cls):
        return (cls.due_date.isnot(None),
                cls.due_date < utcnow(),
                cls.status.notin_(STATUS_FINAIS))

    @classmethod
    def contar_atrasadas(cls) -> int:
        """Conta no banco em vez de carregar a tabela inteira para contar em Python."""
        return db.session.scalar(
            db.select(func.count(cls.id)).where(*cls._filtro_atrasadas())
        ) or 0

    @classmethod
    def listar_atrasadas(cls) -> list['Task']:
        return db.session.scalars(
            db.select(cls).where(*cls._filtro_atrasadas())
        ).all()

    @classmethod
    def total(cls) -> int:
        return db.session.scalar(db.select(func.count(cls.id))) or 0

    @classmethod
    def contar_criadas_desde(cls, momento) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(cls.created_at >= momento)
        ) or 0

    @classmethod
    def contar_concluidas_desde(cls, momento) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(cls.status == 'done',
                                                cls.updated_at >= momento)
        ) or 0

    @classmethod
    def produtividade_por_usuario(cls) -> dict[int, dict[str, int]]:
        """Total e concluídas por usuário em uma consulta.

        Antes, o relatório carregava todos os usuários e disparava um
        `filter_by(user_id=...).all()` por usuário — 1 + N consultas trazendo
        todas as colunas de todas as tasks para produzir dois inteiros.
        """
        linhas = db.session.execute(
            db.select(
                cls.user_id,
                func.count(cls.id),
                func.sum(db.case((cls.status == 'done', 1), else_=0)),
            ).where(cls.user_id.isnot(None)).group_by(cls.user_id)
        ).all()
        return {user_id: {'total': total, 'done': int(done or 0)}
                for user_id, total, done in linhas}

    @classmethod
    def estatisticas_do_usuario(cls, user_id: int) -> dict:
        linhas = db.session.execute(
            db.select(cls.status, func.count(cls.id))
              .where(cls.user_id == user_id).group_by(cls.status)
        ).all()
        por_status = {status: 0 for status in STATUS_VALIDOS}
        por_status.update({status: total for status, total in linhas})

        alta_prioridade = db.session.scalar(
            db.select(func.count(cls.id)).where(cls.user_id == user_id, cls.priority <= 2)
        ) or 0
        atrasadas = db.session.scalar(
            db.select(func.count(cls.id)).where(cls.user_id == user_id,
                                                *cls._filtro_atrasadas())
        ) or 0
        return {'por_status': por_status, 'alta_prioridade': alta_prioridade,
                'atrasadas': atrasadas, 'total': sum(por_status.values())}


def taxa_de_conclusao(concluidas: int, total: int) -> float:
    """Regra única — estava recalculada em três lugares diferentes."""
    return round((concluidas / total) * 100, 2) if total > 0 else 0
