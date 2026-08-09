# Playbook de Refatoração (Fase 3)

> 23 padrões de transformação, um por causa raiz do catálogo. Cada um traz
> **antes → depois** em código real. Os exemplos estão em Python/Flask e
> JS/Express porque são os alvos imediatos; a transformação é a mesma em
> qualquer stack — o que muda é a sintaxe, não o movimento.

Aplique **um padrão por vez** e verifique. Refatoração que muda cinco coisas de
uma vez e quebra não tem culpado óbvio, e você acaba desfazendo tudo.

## Índice

| # | Padrão | Resolve |
|---|---|---|
| [P1](#p1--extrair-configuração-para-o-ambiente) | Extrair configuração para o ambiente | SEC-001 |
| [P2](#p2--parametrizar-queries) | Parametrizar queries | SEC-002 |
| [P3](#p3--hash-de-senha-com-migração-suave) | Hash de senha com migração suave | SEC-003 |
| [P4](#p4--serialização-explícita-por-contexto) | Serialização explícita por contexto | SEC-004 |
| [P5](#p5--neutralizar-endpoint-perigoso) | Neutralizar endpoint perigoso | SEC-005 |
| [P6](#p6--quebrar-god-class-por-domínio) | Quebrar God Class por domínio | ARC-001 |
| [P7](#p7--unificar-o-registro-de-rotas) | Unificar o registro de rotas | ARC-002 |
| [P8](#p8--tirar-o-banco-da-camada-de-apresentação) | Tirar o banco da camada de apresentação | ARC-003 |
| [P9](#p9--mover-regra-de-negócio-para-o-model) | Mover regra de negócio para o model | ARC-004 |
| [P10](#p10--eliminar-estado-global) | Eliminar estado global | ARC-005 |
| [P11](#p11--injetar-dependências) | Injetar dependências | ARC-006 |
| [P12](#p12--mover-código-para-a-camada-certa) | Mover código para a camada certa | ARC-007 |
| [P13](#p13--separar-conexão-schema-e-seed) | Separar conexão, schema e seed | ARC-008 |
| [P14](#p14--centralizar-o-tratamento-de-erro) | Centralizar o tratamento de erro | ARC-009 |
| [P15](#p15--dar-ciclo-de-vida-ao-recurso) | Dar ciclo de vida ao recurso | ARC-010 |
| [P16](#p16--achatar-callbacks-com-asyncawait) | Achatar callbacks com async/await | ARC-011 |
| [P17](#p17--envolver-escritas-relacionadas-em-transação) | Envolver escritas relacionadas em transação | ARC-012 |
| [P18](#p18--eliminar-n1-com-busca-em-lote) | Eliminar N+1 com busca em lote | PERF-001/002 |
| [P19](#p19--agregar-no-banco) | Agregar no banco | PERF-003 |
| [P20](#p20--extrair-o-duplicado) | Extrair o duplicado | QLT-001/007 |
| [P21](#p21--quebrar-função-longa-por-cláusula-de-guarda) | Quebrar função longa por cláusula de guarda | QLT-002 |
| [P22](#p22--renomear-com-critério) | Renomear com critério | QLT-003 |
| [P23](#p23--nomear-constantes) | Nomear constantes | QLT-005 |

---

## P1 — Extrair configuração para o ambiente

**Antes**
```python
app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"
app.config["DEBUG"] = True
db_path = "loja.db"
```

**Depois** — `src/config/settings.py`
```python
import os

class Settings:
    def __init__(self, env=os.environ):
        self.secret_key = env.get("SECRET_KEY") or self._require_in_prod(env, "SECRET_KEY")
        self.debug      = env.get("DEBUG", "false").lower() == "true"
        self.db_path    = env.get("DB_PATH", "loja.db")
        self.host       = env.get("HOST", "127.0.0.1")
        self.port       = int(env.get("PORT", "5000"))

    @staticmethod
    def _require_in_prod(env, key):
        if env.get("APP_ENV") == "production":
            raise RuntimeError(f"{key} é obrigatório em produção")
        return "dev-only-insecure-key"
```

`.env.example` versionado, `.env` no `.gitignore`.

Dois detalhes que fazem diferença. **Default seguro para dev, ausência fatal em
produção:** um `SECRET_KEY` com fallback silencioso em produção é o mesmo bug
com passo extra — melhor a aplicação não subir. E **receber `env` por
parâmetro** transforma configuração em algo testável: um teste constrói
`Settings({"PORT": "9999"})` sem mexer no ambiente do processo.

O segredo antigo continua no histórico do Git. Diga isso ao usuário e recomende
rotacionar a chave — remover do código não revoga nada.

---

## P2 — Parametrizar queries

**Antes**
```python
cursor.execute("SELECT * FROM produtos WHERE id = " + str(id))
query = "SELECT * FROM produtos WHERE 1=1"
if termo:
    query += " AND nome LIKE '%" + termo + "%'"
```

**Depois**
```python
cursor.execute("SELECT * FROM produtos WHERE id = ?", (id,))

sql = "SELECT * FROM produtos WHERE 1=1"
params = []
if termo:
    sql += " AND (nome LIKE ? OR descricao LIKE ?)"
    params.extend([f"%{termo}%", f"%{termo}%"])
cursor.execute(sql, params)
```

Em query dinâmica, o texto SQL cresce **com placeholders**; os valores crescem
em uma lista paralela. O `%` do LIKE vai no valor, não no SQL — e isso não é
detalhe: `LIKE '%' || ? || '%'` também serve, mas colocar o curinga no parâmetro
mantém uma única forma para todos os casos.

O que nunca funciona é escapar à mão. Não existe lista completa de caracteres
perigosos por dialeto; a query parametrizada resolve porque valor e comando
viajam por canais separados.

Identificadores (nome de tabela/coluna) não aceitam placeholder — valide contra
uma allowlist fixa.

---

## P3 — Hash de senha com migração suave

**Antes**
```python
def set_password(self, pwd):
    self.password = hashlib.md5(pwd.encode()).hexdigest()

def check_password(self, pwd):
    return self.password == hashlib.md5(pwd.encode()).hexdigest()
```

**Depois**
```python
from werkzeug.security import generate_password_hash, check_password_hash
import hashlib

class User(db.Model):
    def set_password(self, pwd):
        self.password = generate_password_hash(pwd)

    def check_password(self, pwd):
        # Formato legado (MD5: 32 hex, sem separador) ainda no banco:
        # valida uma última vez e regrava com o algoritmo novo.
        if len(self.password) == 32 and "$" not in self.password:
            if hashlib.md5(pwd.encode()).hexdigest() == self.password:
                self.set_password(pwd)
                return True
            return False
        return check_password_hash(self.password, pwd)
```

**Antes (JS)**
```javascript
function badCrypto(pwd) {
    let hash = "";
    for (let i = 0; i < 10000; i++) hash += Buffer.from(pwd).toString('base64').substring(0, 2);
    return hash.substring(0, 10);
}
```

**Depois**
```javascript
const crypto = require('crypto');

function hashPassword(pwd) {
    const salt = crypto.randomBytes(16).toString('hex');
    const hash = crypto.scryptSync(pwd, salt, 64).toString('hex');
    return `scrypt$${salt}$${hash}`;
}

function verifyPassword(pwd, stored) {
    const [scheme, salt, hash] = String(stored).split('$');
    if (scheme !== 'scrypt') return false;   // formato legado: nunca confere
    const candidate = crypto.scryptSync(pwd, salt, 64);
    return crypto.timingSafeEqual(Buffer.from(hash, 'hex'), candidate);
}
```

Duas coisas que o `badCrypto` original erra e que valem entender, porque o erro
é comum: o loop de 10 000 iterações **parece** custo computacional, mas o
resultado é determinístico a partir dos 2 primeiros caracteres do base64 — e
truncar em 10 caracteres destrói o espaço de busca. Sem salt, senhas iguais
geram hashes iguais; sem função de derivação lenta de verdade, GPU testa o
espaço inteiro em segundos.

`scrypt`/`bcrypt`/`argon2` só entram se já estiverem disponíveis. Se instalar
dependência nova não for aceitável, use `hashlib.scrypt`/`crypto.scryptSync` da
stdlib — como acima — em vez de manter o esquema caseiro.

`timingSafeEqual` evita que o tempo de comparação vaze quantos bytes conferiram.

**Breaking change:** hashes antigos param de validar (no caso Python, no primeiro
login bem-sucedido eles migram sozinhos). Registre no relatório.

---

## P4 — Serialização explícita por contexto

**Antes**
```python
def to_dict(self):
    return {"id": self.id, "name": self.name, "email": self.email,
            "password": self.password, "role": self.role}
```

**Depois**
```python
def to_dict(self):
    """Representação pública — nunca inclui credencial."""
    return {"id": self.id, "name": self.name, "email": self.email,
            "role": self.role, "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None}
```

Allowlist, nunca denylist: liste os campos que saem, em vez de remover os que
não podem sair. Com denylist, a próxima coluna sensível adicionada ao model
vaza por padrão — e ninguém percebe, porque o teste que existe verifica o que
aparece, não o que sumiu.

Se contextos diferentes precisam de campos diferentes, use métodos separados
(`to_dict()` / `to_admin_dict()`). Um parâmetro booleano tipo
`to_dict(include_password=True)` deixa o vazamento a um argumento de distância.

Mesmo raciocínio para endpoints de diagnóstico: `/health` responde
`{"status": "ok", "database": "connected"}` — nunca `secret_key`, `db_path` ou
flags de ambiente.

**Breaking change:** o payload muda. Registre.

---

## P5 — Neutralizar endpoint perigoso

**Antes**
```python
@app.route("/admin/query", methods=["POST"])
def executar_query():
    cursor.execute(request.get_json().get("sql", ""))
```

**Depois** — remover é a resposta padrão:
```python
# Rota /admin/query removida: executava SQL arbitrário sem autenticação.
# Para administração de banco, use um cliente SQL com credenciais próprias.
```

Se a operação for realmente necessária (ex.: `reset-db` usado por testes),
mantenha-a **restrita e específica**, nunca genérica:

```python
@admin_bp.route("/admin/reset-db", methods=["POST"])
@require_admin_token
def reset_database():
    if settings.app_env == "production":
        return jsonify({"erro": "Operação não permitida em produção"}), 403
    admin_controller.reset()   # comandos fixos, não SQL vindo do cliente
    return jsonify({"mensagem": "Banco resetado", "sucesso": True}), 200
```

Reorganizar esse endpoint em um controller não melhora nada — o problema não é
onde ele mora, é ele existir aberto. Sempre diga no relatório qual das duas
saídas você escolheu e por quê; remover uma rota é mudança de contrato e o
usuário precisa saber.

---

## P6 — Quebrar God Class por domínio

**Antes:** `models.py` (315 linhas) com produtos, usuários, pedidos e relatórios.

**Depois**
```
models/
├── produto_model.py     # get_all, get_by_id, create, update, delete, search
├── usuario_model.py     # get_all, get_by_id, create, authenticate
├── pedido_model.py      # create (com transação), get_by_user, update_status
└── relatorio_model.py   # vendas
```

Corte **por entidade, não por tipo de operação**. Um `queries.py` + `rules.py`
parece organizado e não é: para entender "pedido", você passa a precisar dos
dois arquivos abertos, e mudança em pedido continua tocando arquivos
compartilhados com produto.

Ordem prática: mova uma entidade por vez, atualize os imports, verifique que a
aplicação sobe, siga para a próxima. Migrar tudo de uma vez e descobrir um
import circular no fim custa muito mais caro.

---

## P7 — Unificar o registro de rotas

**Antes** — duas convenções competindo no mesmo arquivo:
```python
app.add_url_rule("/produtos", "listar_produtos", controllers.listar_produtos, methods=["GET"])

@app.route("/admin/reset-db", methods=["POST"])   # solta, sem controller
def reset_database():
    ...
```

**Depois** — `src/views/produto_routes.py`
```python
from flask import Blueprint
from controllers.produto_controller import ProdutoController

def create_produto_blueprint(controller: ProdutoController) -> Blueprint:
    bp = Blueprint("produtos", __name__)
    bp.add_url_rule("/produtos", "listar", controller.listar, methods=["GET"])
    bp.add_url_rule("/produtos/<int:id>", "buscar", controller.buscar, methods=["GET"])
    return bp
```

O ganho não é estético. Com um caminho só de registro, a lista de rotas do
sistema é legível de um lugar — e rotas perigosas param de se esconder no meio
do entry point, que é justamente onde `/admin/query` estava.

A factory recebendo o controller pronto é o que permite injetar dependência
(P11) sem que o arquivo de rotas conheça banco nenhum.

---

## P8 — Tirar o banco da camada de apresentação

**Antes** — handler com SQL:
```python
def health_check():
    db = get_db(); cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) FROM produtos")
    produtos = cursor.fetchone()[0]
    return jsonify({"produtos": produtos, "secret_key": "..."}), 200
```

**Depois** — model:
```python
class HealthModel:
    def __init__(self, connection):
        self._conn = connection

    def counts(self) -> dict:
        cur = self._conn.cursor()
        cur.execute("""
            SELECT (SELECT COUNT(*) FROM produtos),
                   (SELECT COUNT(*) FROM usuarios),
                   (SELECT COUNT(*) FROM pedidos)
        """)
        p, u, pe = cur.fetchone()
        return {"produtos": p, "usuarios": u, "pedidos": pe}
```

controller:
```python
class HealthController:
    def __init__(self, model): self._model = model

    def check(self):
        return jsonify({"status": "ok", "database": "connected",
                        "counts": self._model.counts()}), 200
```

O controller ficou testável sem banco e o model ficou testável sem HTTP. Note
de quebra que três `SELECT COUNT` viraram um só (P19) — separar camadas
costuma expor otimizações que estavam escondidas na mistura.

---

## P9 — Mover regra de negócio para o model

**Antes** — controller decidindo desconto e "atrasado":
```python
def relatorio_vendas():
    faturamento = ...
    if faturamento > 10000:  desconto = faturamento * 0.1
    elif faturamento > 5000: desconto = faturamento * 0.05
```

**Depois** — model:
```python
FAIXAS_DESCONTO = ((10_000, 0.10), (5_000, 0.05), (1_000, 0.02))

def desconto_por_faturamento(faturamento: float) -> float:
    for minimo, taxa in FAIXAS_DESCONTO:
        if faturamento > minimo:
            return round(faturamento * taxa, 2)
    return 0.0
```

O teste do "sobrevive sem HTTP" resolve o caso: faixa de desconto continua
valendo em um relatório por e-mail ou em um job noturno.

O mesmo vale para propriedades derivadas. `is_overdue` reimplementado em quatro
handlers vira um método da entidade:

```python
class Task(db.Model):
    ESTADOS_FINAIS = ("done", "cancelled")

    def is_overdue(self) -> bool:
        return (self.due_date is not None
                and self.due_date < datetime.utcnow()
                and self.status not in self.ESTADOS_FINAIS)
```

Quatro cópias com aninhamento triplo viram uma expressão. E quando a definição
de "atrasado" mudar, muda em um lugar.

---

## P10 — Eliminar estado global

**Antes**
```python
db_connection = None

def get_db():
    global db_connection
    if db_connection is None:
        db_connection = sqlite3.connect(db_path, check_same_thread=False)
    return db_connection
```

**Depois**
```python
class Database:
    def __init__(self, db_path: str):
        self._db_path = db_path

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
```

`check_same_thread=False` no código original não era configuração — era o
sintoma. Ele existe para calar o erro que o SQLite levanta ao ver a mesma
conexão em threads diferentes, que é exatamente o que uma conexão global em um
servidor multi-thread produz. Com conexão por escopo, o parâmetro deixa de ser
necessário.

Em JS, o equivalente é `let globalCache = {}` no módulo: sem TTL, sem limite de
tamanho e compartilhado entre requisições. Ou vira uma dependência injetada com
política explícita, ou some.

---

## P11 — Injetar dependências

**Antes** — cada model importa o singleton:
```python
from database import get_db

def get_todos_produtos():
    db = get_db()
```

**Depois** — a dependência entra pelo construtor:
```python
class ProdutoModel:
    def __init__(self, database: Database):
        self._db = database

    def get_all(self) -> list[dict]:
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM produtos").fetchall()
            return [dict(r) for r in rows]
```

composition root:
```python
settings   = Settings()
database   = Database(settings.db_path)
produto_m  = ProdutoModel(database)
produto_c  = ProdutoController(produto_m)
app.register_blueprint(create_produto_blueprint(produto_c))
```

O valor prático: um teste passa um `Database(":memory:")` e o model inteiro
funciona sem tocar em disco nem em variável de ambiente. Nada disso exige
framework de DI — passar o objeto pelo construtor já entrega o essencial.

---

## P12 — Mover código para a camada certa

Sem exemplo de código: a transformação é literalmente recortar e colar no
arquivo certo, ajustar imports e verificar. O que decide o destino é a tabela de
`mvc-guidelines.md`.

Os quatro casos que mais aparecem:

| Estava | Vai para | Por quê |
|---|---|---|
| Validação de payload no model | Controller | Formato de requisição é protocolo |
| Formatação de resposta no model | Controller | Apresentação |
| Envio de e-mail/SMS no controller | Service | Integração externa, reusável |
| `CREATE TABLE` / seed no entry point | Script CLI | Não é caminho de requisição |

Ao mover, resista a "melhorar de passagem". Mover **e** reescrever no mesmo
passo produz um diff impossível de revisar, e quando quebra ninguém sabe se foi
a mudança de lugar ou a de conteúdo.

---

## P13 — Separar conexão, schema e seed

**Antes** — `get_db()` faz as três coisas: conecta, cria 4 tabelas e insere 13
registros de exemplo.

**Depois** — três responsabilidades, três lugares:

```python
# config/database.py      → só conecta (ver P10)
# scripts/init_db.py      → só cria schema
# scripts/seed_db.py      → só popula
```

```python
# scripts/init_db.py
from config.settings import Settings
from config.database import Database

SCHEMA = """
CREATE TABLE IF NOT EXISTS produtos (...);
CREATE TABLE IF NOT EXISTS usuarios (...);
"""

def main():
    db = Database(Settings().db_path)
    with db.connection() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
    print("Schema criado.")

if __name__ == "__main__":
    main()
```

Antes: impossível conectar sem criar schema, impossível criar schema sem semear
dados de exemplo — que assim chegam em produção. Depois: `python -m scripts.init_db`
prepara o banco, `python -m scripts.seed_db` popula dev, e produção roda só o
primeiro.

Se o seed criava usuários com senha em texto puro, o script novo usa o hash de
P3. Semente insegura é a origem silenciosa de credencial fraca em produção.

---

## P14 — Centralizar o tratamento de erro

**Antes** — o mesmo bloco em 18 handlers:
```python
try:
    ...
except Exception as e:
    return jsonify({"erro": str(e)}), 500
```

**Depois** — erros de domínio + um middleware:
```python
# middlewares/errors.py
class AppError(Exception):
    status = 500
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status or self.status

class NotFoundError(AppError):   status = 404
class ValidationError(AppError): status = 400

def register_error_handlers(app, logger):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        return jsonify({"erro": str(err), "sucesso": False}), err.status

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Erro não tratado")
        return jsonify({"erro": "Erro interno", "sucesso": False}), 500
```

O controller volta a ser legível:
```python
def buscar(self, id):
    produto = self._model.get_by_id(id)
    if produto is None:
        raise NotFoundError("Produto não encontrado")
    return jsonify({"dados": produto, "sucesso": True}), 200
```

Além de eliminar 18 cópias, isso corrige um vazamento discreto: `str(e)` de uma
exceção de banco entrega nome de tabela e coluna ao cliente. Agora o detalhe vai
para o log e o cliente recebe uma mensagem genérica.

Em Express, o equivalente é o middleware de 4 argumentos
(`(err, req, res, next)`), registrado **por último**.

Preserve o formato de erro atual (`{"erro": ...}` vs `{"error": ...}`) — o
cliente depende dele.

---

## P15 — Dar ciclo de vida ao recurso

**Antes**
```python
db = sqlite3.connect(db_path)
cursor = db.cursor()
cursor.execute(...)      # nenhum close(); se der exceção, pior ainda
```

**Depois**
```python
with self._db.connection() as conn:      # fecha no finally, mesmo com exceção
    conn.execute(...)
    conn.commit()
```

Em Node com sqlite3, o mesmo princípio com `finally`:
```javascript
const db = new sqlite3.Database(path);
try {
    await run(db, "INSERT ...");
} finally {
    db.close();
}
```

O caso que realmente machuca é o de exceção: sem `with`/`finally`, todo caminho
de erro vaza um recurso. Como erro é raro em desenvolvimento e comum em
produção, o vazamento aparece justamente sob carga.

---

## P16 — Achatar callbacks com async/await

**Antes** — 6 níveis e contadores manuais:
```javascript
this.db.all("SELECT * FROM courses", [], (err, courses) => {
    let coursesPending = courses.length;
    courses.forEach(c => {
        this.db.all("SELECT * FROM enrollments WHERE course_id = ?", [c.id], (err, enrs) => {
            let enrPending = enrs.length;
            enrs.forEach(e => {
                this.db.get("SELECT ... FROM users WHERE id = ?", [e.user_id], (err, user) => {
                    enrPending--;
                    if (enrPending === 0) { coursesPending--; if (coursesPending === 0) res.json(report); }
                });
            });
        });
    });
});
```

**Depois** — prometificar o driver uma vez, depois escrever linear:
```javascript
// config/database.js
const { promisify } = require('util');

function promisifyDb(db) {
    return {
        all: promisify(db.all.bind(db)),
        get: promisify(db.get.bind(db)),
        run: (sql, params = []) => new Promise((resolve, reject) => {
            db.run(sql, params, function (err) {          // function: precisa do this.lastID
                if (err) reject(err); else resolve({ lastID: this.lastID, changes: this.changes });
            });
        }),
        close: promisify(db.close.bind(db)),
    };
}
```

```javascript
async function financialReport() {
    const courses = await db.all("SELECT * FROM courses");
    const rows = await db.all(`
        SELECT e.course_id, u.name AS student, p.amount, p.status
        FROM enrollments e
        LEFT JOIN users u ON u.id = e.user_id
        LEFT JOIN payments p ON p.enrollment_id = e.id
    `);
    return courses.map(c => {
        const dos = rows.filter(r => r.course_id === c.id);
        return {
            course: c.title,
            revenue: dos.filter(r => r.status === 'PAID')
                        .reduce((s, r) => s + r.amount, 0),
            students: dos.map(r => ({ student: r.student ?? 'Unknown', paid: r.amount ?? 0 })),
        };
    });
}
```

O `pending--; if (pending === 0)` não é feiúra de estilo, é uma máquina de
estados escrita à mão — e ela tem bugs reais: se `enrollments` vier vazio o
contador nunca zera e a resposta nunca sai; se um ramo falhar, os outros
continuam e `res.json` pode ser chamado duas vezes. `async/await` faz o
runtime cuidar disso.

Repare que o achatamento também apagou o N+1 (P18): uma query com JOIN no lugar
de 1 + N + 2N.

`run` precisa de `function` em vez de arrow porque o driver expõe `lastID` no
`this` do callback.

---

## P17 — Envolver escritas relacionadas em transação

**Antes** — pedido, itens e estoque em escritas soltas:
```python
cursor.execute("INSERT INTO pedidos ...")
for item in itens:
    cursor.execute("INSERT INTO itens_pedido ...")
    cursor.execute("UPDATE produtos SET estoque = estoque - ...")
db.commit()
```
Falha no terceiro item deixa pedido criado, dois itens gravados e estoque
parcialmente baixado.

**Depois**
```python
def criar(self, usuario_id: int, itens: list[dict]) -> dict:
    with self._db.connection() as conn:
        try:
            conn.execute("BEGIN")
            # ... validações e escritas ...
            conn.commit()
            return {"pedido_id": pedido_id, "total": total}
        except Exception:
            conn.rollback()
            raise
```

Em SQLite, `BEGIN` explícito importa: no modo autocommit padrão do driver
Python, cada `execute` de escrita é sua própria transação, e um `commit()` no
fim não retroage sobre as anteriores.

O caso irmão é a exclusão: apagar um usuário sem tratar matrículas e pagamentos
deixa órfãos. Ou você apaga em cascata na mesma transação, ou declara
`ON DELETE CASCADE` no schema, ou recusa a exclusão enquanto houver dependentes.
Escolher é obrigatório; não escolher é o bug.

---

## P18 — Eliminar N+1 com busca em lote

**Antes** — 1 + N + N×M consultas:
```python
for row in pedidos:
    cursor2.execute("SELECT * FROM itens_pedido WHERE pedido_id = " + str(row["id"]))
    for item in cursor2.fetchall():
        cursor3.execute("SELECT nome FROM produtos WHERE id = " + str(item["produto_id"]))
```

**Depois** — 2 consultas, agrupamento em memória:
```python
def get_all(self) -> list[dict]:
    with self._db.connection() as conn:
        pedidos = [dict(r) for r in conn.execute(
            "SELECT * FROM pedidos ORDER BY id").fetchall()]
        if not pedidos:
            return []

        itens = conn.execute("""
            SELECT i.pedido_id, i.produto_id, i.quantidade,
                   i.preco_unitario, p.nome AS produto_nome
            FROM itens_pedido i
            LEFT JOIN produtos p ON p.id = i.produto_id
        """).fetchall()

    por_pedido = defaultdict(list)
    for i in itens:
        por_pedido[i["pedido_id"]].append({
            "produto_id": i["produto_id"],
            "produto_nome": i["produto_nome"] or "Desconhecido",
            "quantidade": i["quantidade"],
            "preco_unitario": i["preco_unitario"],
        })

    for p in pedidos:
        p["itens"] = por_pedido.get(p["id"], [])
    return pedidos
```

Para o caso "buscar N ids", use `IN` com placeholders gerados:
```python
placeholders = ",".join("?" * len(ids))
rows = conn.execute(f"SELECT * FROM produtos WHERE id IN ({placeholders})", list(ids))
produtos = {r["id"]: dict(r) for r in rows}
```
A f-string aqui é segura porque interpola **placeholders**, não valores. É a
única forma de f-string em SQL que P2 permite.

Isso cobre também PERF-002 (buscar o mesmo dado duas vezes): carregue os
produtos uma vez em um dicionário e use esse dicionário na validação **e** na
escrita. Além de metade das consultas, você elimina a janela em que o preço
lido na validação difere do gravado no item.

Em ORM, o equivalente é eager loading: `selectinload`/`joinedload` no
SQLAlchemy, `include` no Prisma, `populate` no Mongoose.

---

## P19 — Agregar no banco

**Antes**
```python
all_tasks = Task.query.all()
overdue = 0
for t in all_tasks:
    if t.due_date and t.due_date < datetime.utcnow() and t.status not in ('done','cancelled'):
        overdue += 1
```

**Depois**
```python
overdue = db.session.query(func.count(Task.id)).filter(
    Task.due_date.isnot(None),
    Task.due_date < datetime.utcnow(),
    Task.status.notin_(("done", "cancelled")),
).scalar()
```

E onde havia cinco `count()` separados, um `GROUP BY`:
```python
por_status = dict(
    db.session.query(Task.status, func.count(Task.id)).group_by(Task.status).all()
)
```

O banco faz isso com índice; a aplicação faz carregando a tabela inteira na
memória e pagando serialização de cada linha para produzir um inteiro. A
diferença cresce com o volume de dados, então o endpoint passa em dev e cai em
produção.

Exceção honesta: quando a regra é complexa demais para o SQL disponível, agregar
na aplicação é aceitável — mas então limite o `SELECT` às colunas necessárias.

---

## P20 — Extrair o duplicado

**Antes** — serialização de task escrita à mão em 3 handlers, com campos
ligeiramente diferentes em cada um; validação de título repetida em `create` e
`update`.

**Depois** — um lugar para cada regra:
```python
class Task(db.Model):
    TITULO_MIN, TITULO_MAX = 3, 200
    STATUS_VALIDOS = ("pending", "in_progress", "done", "cancelled")

    @classmethod
    def validar_titulo(cls, titulo: str) -> str | None:
        if not titulo or len(titulo) < cls.TITULO_MIN:
            return f"Título deve ter no mínimo {cls.TITULO_MIN} caracteres"
        if len(titulo) > cls.TITULO_MAX:
            return f"Título deve ter no máximo {cls.TITULO_MAX} caracteres"
        return None

    def to_dict(self, *, with_relations: bool = False) -> dict:
        data = { ... }
        if with_relations:
            data["user_name"] = self.user.name if self.user else None
        return data
```

Antes de extrair, confirme que as cópias são a **mesma** regra. Duas validações
parecidas que evoluíram para propósitos diferentes, unificadas à força, viram
uma função cheia de flags — pior que a duplicação. O sinal de que é a mesma
regra: mudar o requisito obrigaria a mudar todas as cópias.

Aqui o parâmetro de contexto (`with_relations`) é legítimo porque controla
enriquecimento, não exposição de segredo — diferente do que P4 proíbe.

---

## P21 — Quebrar função longa por cláusula de guarda

**Antes** — validação aninhada em 4 níveis:
```python
if t.due_date:
    if t.due_date < datetime.utcnow():
        if t.status != 'done' and t.status != 'cancelled':
            data['overdue'] = True
        else:
            data['overdue'] = False
    else:
        data['overdue'] = False
else:
    data['overdue'] = False
```

**Depois** — saída antecipada e a decisão como expressão:
```python
data["overdue"] = task.is_overdue()      # ver P9
```

Para funções longas de verdade (um `create_task` de 70 linhas), o corte segue as
fases naturais que já estão lá: **validar → montar → persistir → responder**.

```python
def create(self):
    payload = request.get_json()
    if erro := self._validar(payload):        # guarda: sai cedo
        raise ValidationError(erro)
    task = self._montar(payload)
    self._model.save(task)
    return jsonify(task.to_dict()), 201
```

O sinal de que um bloco merece virar função é você conseguir nomeá-lo sem usar
"e". Se o nome natural é `validar_e_montar_e_salvar`, o corte está errado.

---

## P22 — Renomear com critério

**Antes** → **Depois**
```
cursor1, cursor2, cursor3   →  cursor_pedidos, cursor_itens, cursor_produtos
u, e, p, cc, cid            →  nome, email, senha, cartao, curso_id
data1, tmp, res2            →  payload_usuario, produtos_por_id, resposta_pagamento
```

Renomear variável local é seguro. **Renomear campo de API não é.** Em
`{"usr": ..., "eml": ..., "c_id": ...}`, os nomes são o contrato público:
mudá-los quebra todo cliente existente. O caminho correto é reportar como
`QLT-003`, manter os nomes na fronteira e traduzir uma única vez na entrada:

```javascript
const { usr: nome, eml: email, pwd: senha, c_id: cursoId, card: cartao } = req.body;
```

Assim o código interno fica legível e o contrato externo intacto. Se o usuário
quiser mudar o contrato, isso é uma decisão de produto — proponha, não execute.

---

## P23 — Nomear constantes

**Antes**
```python
if faturamento > 10000: desconto = faturamento * 0.1
if len(password) < 4:   return erro
if priority < 1 or priority > 5: return erro
```

**Depois** — constante no módulo dono da regra:
```python
FAIXAS_DESCONTO = ((10_000, 0.10), (5_000, 0.05), (1_000, 0.02))
SENHA_TAMANHO_MINIMO = 8
PRIORIDADE_MIN, PRIORIDADE_MAX = 1, 5
```

O nome carrega a intenção que o número sozinho esconde e elimina a chance de
alterar 3 de 4 ocorrências.

Cuidado com o efeito colateral: `SENHA_TAMANHO_MINIMO = 8` **muda a regra**
(era 4). Endurecer validação é uma decisão de produto — se você fizer, ela vai
para "Breaking changes"; se não fizer, mantenha 4 e recomende o aumento no
relatório. O que não pode é mudar em silêncio.

Constante compartilhada por várias camadas vive junto do model dono do conceito,
não em um `constants.py` global — que vira depósito e reintroduz acoplamento
entre domínios que não se conhecem.
