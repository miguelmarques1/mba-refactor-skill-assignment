"""User — schema, hash de senha e consultas.

Duas correções de segurança: a senha deixou de ser guardada em MD5 sem salt, e
deixou de sair na serialização pública (`to_dict` a incluía, e era usada em
`GET /users/<id>`, `POST /users`, `PUT /users/<id>` e no corpo do login).
"""
import hashlib
import re

from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from utils.datetime_utils import utcnow

ROLES_VALIDOS = ('user', 'admin', 'manager')
SENHA_TAMANHO_MINIMO = 4
EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+$')


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default='user')
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    # ---------- invariantes ----------

    @staticmethod
    def validar_email(email) -> str | None:
        if not email:
            return 'Email é obrigatório'
        return None if EMAIL_REGEX.match(email) else 'Email inválido'

    @staticmethod
    def validar_senha(senha) -> str | None:
        if not senha:
            return 'Senha é obrigatória'
        if len(senha) < SENHA_TAMANHO_MINIMO:
            return f'Senha deve ter no mínimo {SENHA_TAMANHO_MINIMO} caracteres'
        return None

    @staticmethod
    def validar_role(role) -> str | None:
        return None if role in ROLES_VALIDOS else 'Role inválido'

    # ---------- senha ----------

    def set_password(self, pwd: str) -> None:
        self.password = generate_password_hash(pwd)

    def check_password(self, pwd: str) -> bool:
        """Verifica a senha, migrando o formato MD5 legado quando ele confere.

        Sem essa migração, trocar o algoritmo invalidaria todas as senhas já
        cadastradas. Aqui o usuário entra normalmente e o hash é regravado no
        formato novo — quem chama faz o commit.
        """
        if self._e_hash_md5_legado():
            if hashlib.md5(pwd.encode()).hexdigest() != self.password:
                return False
            self.set_password(pwd)
            return True
        return check_password_hash(self.password, pwd)

    def _e_hash_md5_legado(self) -> bool:
        return len(self.password or '') == 32 and '$' not in (self.password or '')

    def is_admin(self) -> bool:
        return self.role == 'admin'

    # ---------- serialização ----------

    def to_dict(self) -> dict:
        """Allowlist: os campos que saem são listados, não os que ficam.

        Com denylist, a próxima coluna sensível adicionada ao model vazaria por
        padrão — e ninguém perceberia, porque o teste natural verifica o que
        aparece, não o que sumiu.
        """
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'role': self.role,
            'active': self.active,
            'created_at': str(self.created_at),
        }

    # ---------- consultas ----------

    @classmethod
    def get(cls, user_id) -> 'User | None':
        return db.session.get(cls, user_id)

    @classmethod
    def por_email(cls, email) -> 'User | None':
        return db.session.scalars(db.select(cls).where(cls.email == email)).first()

    @classmethod
    def listar(cls) -> list['User']:
        return db.session.scalars(db.select(cls)).all()

    @classmethod
    def total(cls) -> int:
        return db.session.scalar(db.select(func.count(cls.id))) or 0
