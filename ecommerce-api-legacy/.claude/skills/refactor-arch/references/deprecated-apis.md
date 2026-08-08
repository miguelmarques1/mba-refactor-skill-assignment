# Catálogo de APIs Deprecated

> Arquivo de referência da skill `refactor-arch`.
> Carregar na **Fase 2 (Auditoria)**, depois de a Fase 1 ter determinado ecossistema e versões.
> Complementa `antipattern-catalog.md` — aqui mora a família `DEP` das regras.

## Índice

- [Regras de ouro](#regras-de-ouro)
- [Procedimento de detecção em 3 camadas](#procedimento-de-detecção-em-3-camadas)
- [Formato do finding](#formato-do-finding)
- [Catálogo — Python / stdlib](#catálogo--python--stdlib)
- [Catálogo — Flask e ecossistema](#catálogo--flask-e-ecossistema)
- [Catálogo — SQLAlchemy / Flask-SQLAlchemy](#catálogo--sqlalchemy--flask-sqlalchemy)
- [Catálogo — Node.js / stdlib](#catálogo--nodejs--stdlib)
- [Catálogo — Express e ecossistema](#catálogo--express-e-ecossistema)
- [Catálogo — Criptografia obsoleta (cross-stack)](#catálogo--criptografia-obsoleta-cross-stack)
- [Regras de correção na Fase 3](#regras-de-correção-na-fase-3)
- [Validação por delta de warnings](#validação-por-delta-de-warnings)

---

## Regras de ouro

Estas quatro regras têm precedência sobre qualquer entrada do catálogo.

1. **Nenhum finding de deprecated sem `arquivo:linha`.** Se não conseguir localizar a ocorrência exata, não reporte.
2. **Nenhum finding de deprecated sem versão confirmada.** Leia a versão real em `requirements.txt`, `pyproject.toml`, `package.json`, `package-lock.json`, `pip freeze` ou `npm ls`. Se a versão instalada estiver fora da janela `Aplica-se quando`, **não é finding**.
3. **Nunca reporte deprecation de memória.** Se a biblioteca não está no catálogo e não há warning de runtime nem tool de documentação disponível, registre em `## Fora do escopo do catálogo` como `UNVERIFIED` — nunca na lista de findings.
4. **Todo finding carrega o campo `Evidence:`** indicando qual camada o produziu (`catalog` | `runtime-warning` | `tooling` | `docs-lookup`). Em caso de conflito entre camadas, **runtime-warning vence o catálogo**.

---

## Procedimento de detecção em 3 camadas

Execute na ordem. As camadas se complementam: a 1 é rápida e ampla, a 2 é a verdade de campo, a 3 é escape hatch.

### Camada 1 — Catálogo estático (sempre)

Para cada entrada aplicável ao ecossistema detectado, rode o `Sinal de detecção` com `grep -rnE`:

```bash
# Python
grep -rnE "SINAL" --include="*.py" . | grep -v -E "(venv|\.venv|site-packages|__pycache__)"

# Node
grep -rnE "SINAL" --include="*.js" --include="*.mjs" --include="*.ts" . | grep -v node_modules
```

Depois filtre pela janela de versão. Ocorrência fora da janela = descartar silenciosamente.

### Camada 2 — Ferramentas do ecossistema (sempre que possível)

Esta é a camada mais confiável porque lê o projeto real, não a memória do modelo. Warnings de runtime já vêm com arquivo e linha.

```bash
# Python — inventário e vulnerabilidades
pip list --outdated
pip-audit            # se disponível; senão, pule sem falhar

# Python — deprecations reais no boot (NÃO usar -W error na primeira passada:
# derruba o processo no primeiro warning e esconde os demais)
python -W always::DeprecationWarning -c "import app" 2>&1 | tee /tmp/dep_before.txt

# Node — inventário
npm outdated
npm audit

# Node — deprecations reais no boot
node --pending-deprecation --trace-deprecation src/app.js 2>&1 | tee /tmp/dep_before.txt
```

Se o comando falhar por dependência ausente ou entry point diferente, registre no relatório que a Camada 2 não pôde ser executada e siga com as Camadas 1 e 3 — **não invente o resultado**.

### Camada 3 — Consulta a documentação (opcional, condicional)

> **Só execute se** a lib apareceu na Camada 2 como desatualizada **e** não consta no catálogo **e** existe uma tool de documentação disponível (Context7, MCP de docs, WebFetch).

Consulte a doc da **versão exata pinada**, nunca a `latest`. Sem tool disponível → `UNVERIFIED`, conforme a Regra de ouro 3.

**Por que essa camada é opcional:** a skill precisa ser copiável entre os 3 projetos e funcionar em qualquer máquina. Depender de MCP externo para a auditoria funcionar quebra a portabilidade. A Camada 3 melhora a cobertura; ela nunca é pré-requisito.

---

## Formato do finding

```markdown
### [SEVERIDADE] Deprecated API — <nome da API>
File: caminho/arquivo.py:LINHA
Rule: PY-004
Evidence: runtime-warning
Description: <API> está deprecated desde <versão> e removida em <versão>. Versão do projeto: <versão lida do lockfile>.
Impact: <quebra em runtime | quebra no próximo major | warning ruidoso | risco de segurança>
Recommendation: substituir por `<equivalente moderno>`.
```

---

## Catálogo — Python / stdlib

### PY-001 | `datetime.utcnow()` / `datetime.utcfromtimestamp()`
- **Deprecated em:** Python 3.12 · **Remoção prevista:** futura
- **Aplica-se quando:** `python_requires >= 3.12` ou runtime detectado 3.12+
- **Sinal:** `datetime\.(utcnow|utcfromtimestamp)\s*\(`
- **Substituto:** `datetime.now(datetime.UTC)` / `datetime.fromtimestamp(ts, datetime.UTC)`
- **Severidade:** MEDIUM (LOW se < 3.12 — nesse caso normalmente descartar)
- **Nota:** retorna naive datetime, fonte comum de bug de timezone. Vale corrigir mesmo em versões antigas.

### PY-002 | Adaptadores implícitos de data no `sqlite3`
- **Deprecated em:** Python 3.12
- **Aplica-se quando:** 3.12+ **e** existe coluna date/datetime passada direto ao driver
- **Sinal:** `import sqlite3` combinado com `datetime` em parâmetros de `execute(`
- **Substituto:** converter explicitamente com `.isoformat()` na escrita e `datetime.fromisoformat()` na leitura
- **Severidade:** MEDIUM

### PY-003 | `distutils`
- **Deprecated em:** 3.10 · **Removido em:** 3.12
- **Sinal:** `^\s*(import|from)\s+distutils`
- **Substituto:** `setuptools` / `packaging`
- **Severidade:** CRITICAL se runtime 3.12+ (ImportError no boot), senão MEDIUM

### PY-004 | `imp`
- **Deprecated em:** 3.4 · **Removido em:** 3.12
- **Sinal:** `^\s*import\s+imp\b`
- **Substituto:** `importlib`
- **Severidade:** CRITICAL se 3.12+, senão MEDIUM

### PY-005 | `cgi` / `cgitb`
- **Deprecated em:** 3.11 · **Removido em:** 3.13
- **Sinal:** `^\s*(import|from)\s+cgi(tb)?\b`
- **Substituto:** parsing do próprio framework (`request.form`, `request.files`) ou `urllib.parse`
- **Severidade:** CRITICAL se 3.13+, senão MEDIUM

### PY-006 | `pkg_resources`
- **Deprecated em:** setuptools 67+ · emite `UserWarning` ruidoso
- **Sinal:** `pkg_resources`
- **Substituto:** `importlib.metadata` / `importlib.resources`
- **Severidade:** LOW

---

## Catálogo — Flask e ecossistema

### FL-001 | `@app.before_first_request`
- **Deprecated em:** Flask 2.2 · **Removido em:** Flask 2.3
- **Aplica-se quando:** `flask >= 2.3`
- **Sinal:** `before_first_request`
- **Substituto:** inicialização explícita na factory (`create_app()`) ou `with app.app_context():` no bootstrap
- **Severidade:** CRITICAL se Flask >= 2.3 (AttributeError no boot), senão HIGH
- **Nota:** ocorrência muito comum em código que faz seed de banco no startup — cruzar com o anti-pattern `ARC-008 Bootstrap com múltiplas responsabilidades`.

### FL-002 | `from flask import Markup` / `escape`
- **Deprecated em:** Flask 2.3 · **Removido em:** Flask 3.0
- **Sinal:** `from flask import .*\b(Markup|escape)\b`
- **Substituto:** `from markupsafe import Markup, escape`
- **Severidade:** CRITICAL se Flask >= 3.0, senão MEDIUM

### FL-003 | `flask.json.JSONEncoder` / `app.json_encoder`
- **Deprecated em:** Flask 2.2 · **Removido em:** Flask 2.3
- **Sinal:** `json_encoder|JSONEncoder|json_decoder`
- **Substituto:** `app.json = CustomJSONProvider(app)` (interface `DefaultJSONProvider`)
- **Severidade:** CRITICAL se Flask >= 2.3, senão MEDIUM

### FL-004 | `flask.__version__`
- **Deprecated em:** Flask 2.3 · **Removido em:** Flask 3.1
- **Sinal:** `flask\.__version__`
- **Substituto:** `importlib.metadata.version("flask")`
- **Severidade:** MEDIUM

### FL-005 | `app.run()` como servidor em produção
- Não é deprecation formal, mas é uso desaconselhado pela própria doc.
- **Sinal:** `app\.run\(.*debug\s*=\s*True` ou `app.run()` sem guard de ambiente
- **Substituto:** `gunicorn` / `waitress`; `debug` vindo de config, nunca literal
- **Severidade:** HIGH quando `debug=True` está hardcoded — cruzar com `SEC-001`.

---

## Catálogo — SQLAlchemy / Flask-SQLAlchemy

### SA-001 | Query API legada (`Model.query`, `session.query()`)
- **Legacy desde:** SQLAlchemy 2.0 (mantida, mas desencorajada)
- **Sinal:** `\.query\.(filter_by|filter|get|all|first)\(`
- **Substituto:** `db.session.execute(db.select(Model).where(...))`
- **Severidade:** LOW (MEDIUM se o projeto já declara SQLAlchemy 2.x e mistura os dois estilos)

### SA-002 | `Query.get()`
- **Deprecated em:** SQLAlchemy 2.0
- **Sinal:** `\.query\.get\(`
- **Substituto:** `db.session.get(Model, pk)`
- **Severidade:** MEDIUM

### SA-003 | `SQLALCHEMY_TRACK_MODIFICATIONS` não definido
- Emite warning no boot desde Flask-SQLAlchemy 2.x
- **Sinal:** ausência de `SQLALCHEMY_TRACK_MODIFICATIONS` na config
- **Substituto:** definir `False` explicitamente no módulo de config
- **Severidade:** LOW

---

## Catálogo — Node.js / stdlib

### ND-001 | `new Buffer()` / `Buffer()`
- **Deprecated em:** Node 6 (DEP0005) · risco de segurança (memória não inicializada)
- **Sinal:** `new\s+Buffer\s*\(`
- **Substituto:** `Buffer.from()`, `Buffer.alloc()`, `Buffer.allocUnsafe()`
- **Severidade:** HIGH

### ND-002 | `url.parse()` / `url.resolve()`
- **Deprecated em:** Node 11 (DEP0169) · parsing divergente da spec WHATWG
- **Sinal:** `url\.(parse|resolve)\s*\(`
- **Substituto:** `new URL()` / `URLSearchParams`
- **Severidade:** MEDIUM

### ND-003 | `crypto.createCipher()` / `createDecipher()`
- **Deprecated em:** Node 10 · **Removido em:** Node 22
- **Sinal:** `crypto\.create(Cipher|Decipher)\s*\(`
- **Substituto:** `crypto.createCipheriv()` com IV aleatório por operação
- **Severidade:** CRITICAL — deriva chave de forma insegura e usa IV fixo. Trate também como finding de segurança, não só de deprecation.

### ND-004 | `fs.exists()`
- **Deprecated em:** Node 1.0 (DEP0018/DEP0103)
- **Sinal:** `fs\.exists\s*\(`
- **Substituto:** `fs.existsSync()` ou `fs.promises.access()`
- **Severidade:** LOW

### ND-005 | `util.isArray` / `util.isObject` e afins
- **Deprecated em:** Node 4 · **Removido em:** Node 22
- **Sinal:** `util\.is[A-Z]`
- **Substituto:** `Array.isArray()`, `typeof`, `instanceof`
- **Severidade:** MEDIUM

### ND-006 | `domain`
- **Deprecated em:** Node 4 (DEP0009)
- **Sinal:** `require\(['"]domain['"]\)`
- **Substituto:** `AsyncLocalStorage` / tratamento de erro no próprio middleware
- **Severidade:** MEDIUM

---

## Catálogo — Express e ecossistema

### EX-001 | `body-parser` como dependência avulsa
- **Redundante desde:** Express 4.16 (parsers embutidos)
- **Aplica-se quando:** `express >= 4.16`
- **Sinal:** `require\(['"]body-parser['"]\)`
- **Substituto:** `express.json()` / `express.urlencoded({ extended: true })`
- **Severidade:** LOW

### EX-002 | Assinatura legada `res.send(status, body)`
- **Deprecated em:** Express 4 · **Removido em:** Express 5
- **Sinal:** `res\.send\(\s*\d{3}\s*,`
- **Substituto:** `res.status(404).send(body)`
- **Severidade:** CRITICAL se Express 5, senão MEDIUM

### EX-003 | `res.json(status, obj)` / `res.jsonp(status, obj)`
- Mesma janela e substituto de EX-002: `res.status(code).json(obj)`
- **Sinal:** `res\.json\(\s*\d{3}\s*,`
- **Severidade:** CRITICAL se Express 5, senão MEDIUM

### EX-004 | `req.param(name)`
- **Deprecated em:** Express 4 · **Removido em:** Express 5
- **Sinal:** `req\.param\s*\(`
- **Substituto:** `req.params.x`, `req.body.x`, `req.query.x` — explicitando a origem
- **Severidade:** MEDIUM (ambiguidade de origem também é risco de validação)

### EX-005 | `app.del()`
- **Removido em:** Express 5 · **Sinal:** `app\.del\s*\(`
- **Substituto:** `app.delete()` · **Severidade:** MEDIUM

### EX-006 | Pacote `request` / `request-promise`
- **Deprecated (unmaintained) desde:** 2020
- **Sinal:** `require\(['"]request(-promise)?['"]\)` ou entrada em `package.json`
- **Substituto:** `fetch` nativo (Node 18+), `undici` ou `axios`
- **Severidade:** MEDIUM (HIGH se `npm audit` acusar vulnerabilidade na árvore)

---

## Catálogo — Criptografia obsoleta (cross-stack)

Estas entradas ficam aqui porque quase sempre aparecem como "API antiga", mas devem ser reportadas **como falha de segurança**, com a severidade abaixo.

### CR-001 | MD5 / SHA-1 para senha
- **Sinal:** `hashlib\.(md5|sha1)` · `crypto\.createHash\(['"](md5|sha1)['"]\)`
- **Substituto:** `bcrypt`, `argon2` ou `werkzeug.security.generate_password_hash`
- **Severidade:** CRITICAL

### CR-002 | Hash caseiro / esquema proprietário
- **Sinal:** funções com nome `hash*`, `encrypt*`, `scramble*` que fazem `ord()`, `chr()`, `charCodeAt`, XOR, `reverse()`, soma de bytes ou concatenação de salt fixo
- **Substituto:** `bcrypt` / `argon2` — nunca criptografia artesanal
- **Severidade:** CRITICAL
- **Nota:** cobre o caso "hash customizado inseguro". Um algoritmo caseiro é pior que MD5, porque também não tem custo computacional ajustável.

### CR-003 | RNG não criptográfico para token/senha/reset
- **Sinal:** `random\.(random|randint|choice)` ou `Math\.random\(\)` no mesmo escopo de `token|secret|reset|session|api_key`
- **Substituto:** `secrets.token_urlsafe()` / `crypto.randomBytes()`
- **Severidade:** HIGH

---

## Regras de correção na Fase 3

1. **Não faça bump de major para resolver deprecation.** Corrija no nível do código, compatível com a versão já pinada. Misturar upgrade de major com reestruturação MVC transforma "a aplicação continua funcionando" em aposta — e a validação deixa de isolar a causa de qualquer quebra.
2. **Deprecations que quebram o boot têm prioridade sobre reestruturação.** Se `PY-003`, `FL-001` ou `FL-003` estão ativos na versão instalada, corrija-os **antes** de mover arquivos: caso contrário a validação final falha e não dá para saber se a culpa foi da API antiga ou do refactor.
3. **Correção mecânica ≠ mudança de comportamento.** `Buffer.from` no lugar de `new Buffer` é substituição direta. Já `CR-001`/`CR-002` mudam o formato do hash armazenado: hashes antigos deixam de bater. Sinalize isso explicitamente no relatório e implemente rehash no login (verifica formato legado → valida → regrava com o algoritmo novo) em vez de invalidar a base.
4. **Uma correção por commit lógico.** Se a validação quebrar, o culpado é óbvio.

---

## Validação por delta de warnings

Métrica objetiva para o checklist da Fase 3 — melhor que a skill *afirmar* que corrigiu.

```bash
# ANTES de qualquer alteração (Fase 1 ou início da Fase 2)
python -W always::DeprecationWarning -c "import app" 2>&1 \
  | grep -c DeprecationWarning > /tmp/dep_before.count

# DEPOIS da Fase 3
python -W always::DeprecationWarning -c "import app" 2>&1 \
  | grep -c DeprecationWarning > /tmp/dep_after.count
```

Reporte no relatório final:

```
## Deprecated APIs
  Warnings no boot antes:  7
  Warnings no boot depois: 0
  Findings de deprecation corrigidos: 5/5
  Não corrigidos (justificativa): SA-001 — migração para select() 2.0 fora de escopo
```

Se `depois > antes`, a Fase 3 **introduziu** deprecation nova: trate como falha de validação e corrija antes de encerrar.