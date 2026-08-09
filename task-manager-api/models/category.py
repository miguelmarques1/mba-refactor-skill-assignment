"""Category — schema, serialização e consultas."""
from sqlalchemy import func

from database import db
from utils.datetime_utils import utcnow

COR_PADRAO = '#000000'


class Category(db.Model):
    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300), nullable=True)
    color = db.Column(db.String(7), default=COR_PADRAO)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'color': self.color,
            'created_at': str(self.created_at),
        }

    @classmethod
    def get(cls, category_id) -> 'Category | None':
        return db.session.get(cls, category_id)

    @classmethod
    def listar(cls) -> list['Category']:
        return db.session.scalars(db.select(cls)).all()

    @classmethod
    def total(cls) -> int:
        return db.session.scalar(db.select(func.count(cls.id))) or 0

    @classmethod
    def contagem_de_tasks(cls) -> dict[int, int]:
        """Contagem por categoria em uma consulta.

        A listagem antes disparava um `count()` por categoria dentro do laço.
        """
        from models.task import Task
        linhas = db.session.execute(
            db.select(Task.category_id, func.count(Task.id))
              .where(Task.category_id.isnot(None))
              .group_by(Task.category_id)
        ).all()
        return dict(linhas)
