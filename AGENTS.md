# Projeto: `sistema_ponto` (MVP — Django + DRF)

API RESTful de controle de ponto eletrônico para gerenciamento de usuários (funcionários e administradores), registro de entrada/saída, cálculo de horas trabalhadas e geração de relatórios. Especificação funcional em `system_description.txt`.

## Stack, ambiente e bootstrap
- **Linguagem e Frameworks**: Python 3.13, Django 5.2, Django REST Framework (DRF)
- **Servidor WSGI e Middleware**: `gunicorn` e `django-cors-headers`
- **Banco de dados**: SQLite cujo caminho é configurável via variável de ambiente `SQLITE_PATH` (fallback local: `db.sqlite3`)
- **Repositório e ambiente virtual**: repositório Git inicializado (`git init`), `pip` com ambiente virtual em `.venv`
- **Autenticação e autorização**: JWT (`djangorestframework-simplejwt`) via `Authorization: Bearer <token>` e permissões explícitas baseadas em `role` (`employee` | `admin`)
- **Qualidade e Testes**: `ruff` configurado em `pyproject.toml` (`[tool.ruff]`, Python 3.13) e suíte de testes nativa do Django/DRF (`python manage.py test`)
- **Arquivos de ambiente e Git**: manter `.env.example` versionado apenas com placeholders seguros e garantir `.env` (além de `.venv/` e arquivos SQLite locais) no `.gitignore`

## Configuração 12-Factor (`settings.py`) e Observabilidade
- **`settings.py` orientado a variáveis de ambiente**:
  - `SECRET_KEY`: lida do ambiente (obrigatória em produção; placeholder apenas em `.env.example`).
  - `DEBUG`: lida do ambiente com **padrão `False`** (`DEBUG=False` se ausente).
  - `ALLOWED_HOSTS`: lista de hosts permitidos lida do ambiente.
  - `CORS_ALLOWED_ORIGINS`: origens permitidas para CORS (`django-cors-headers`) lidas do ambiente.
  - `SQLITE_PATH`: caminho do arquivo do banco SQLite lido do ambiente.
- **Logging**: configurar `LOGGING` no `settings.py` para emitir logs diretamente para `stdout` (`logging.StreamHandler` apontando para `sys.stdout`).

## Comandos essenciais (execução local e CI)
Com o ambiente virtual ativado (`source .venv/bin/activate`) — ou prefixando com `.venv/bin/`:
- **Criar ambiente virtual**: `python3 -m venv .venv`
- **Subir API (desenvolvimento)**: `python manage.py runserver` (`.venv/bin/python manage.py runserver`)
- **Subir API (WSGI / Gunicorn)**: `gunicorn config.wsgi:application --bind 0.0.0.0:8000` (ajuste o módulo WSGI conforme o pacote de configuração do projeto)
- **Migrations**: `python manage.py makemigrations` e `python manage.py migrate`
- **Lint**: `ruff check .` (`.venv/bin/ruff check .`)
- **Checagem de formatação**: `ruff format --check .` (`.venv/bin/ruff format --check .`)
- **Testes**: `python manage.py test` (`.venv/bin/python manage.py test`)

## Arquitetura e convenções (MVP)
- Mantenha o design enxuto (foco em MVP, sem over-engineering), dividindo responsabilidades por apps Django (ex.: `users`, `punch_clock`, `work_settings` / `reports`) e atuando em 1 app por vez sempre que possível.
- **Camadas por app**:
  - `models.py`: entidades com `id` em `UUIDField(primary_key=True, default=uuid.uuid4, editable=False)`.
  - `serializers.py`: validação explícita de payload; separe serializers de input e output.
  - `services.py`: regras de negócio (pareamento `check-in`/`check-out`, cálculo de horas por dia/semana/mês, agregação de relatórios JSON/CSV).
  - `views.py` / `urls.py`: views enxutas delegando lógica para `services.py`, status HTTP adequados.
  - `permissions.py`: permissões explícitas (`IsAuthenticated`, `IsAdminRole`).
  - `tests/`: pacotes de testes com `__init__.py` e arquivos `test_*.py` usando `django.test.SimpleTestCase`, `django.test.TestCase` e `rest_framework.test.APITestCase` (100% compatíveis com `python manage.py test`).
- **Configuração de lint/formatação**: centralizar regras do Ruff em `pyproject.toml` (`[tool.ruff]`, `[tool.ruff.lint]`, `[tool.ruff.format]`).
- **Datas e fusos**: use sempre `datetime` *timezone-aware* (`USE_TZ = True`, UTC e formato ISO-8601 nas respostas).

## Domínio e modelos principais
- **`User` (Custom User Model)**: `id` (UUID), `name`, `email` (único, usado no login via `USERNAME_FIELD = "email"`), `password` (hash), `role` (`employee` | `admin`).
  - **Importante**: configure `AUTH_USER_MODEL` antes de gerar/aplicar a primeira migration do projeto.
- **`PunchClock`**: `id` (UUID), `user` (FK para `User`), `type` (`check-in` | `check-out`), `timestamp` (DateTime).
- **`Settings`**: `id` (UUID), `workday_hours` (Decimal, ex.: `8.00`), `overtime_rate` (Decimal).

## Contrato de endpoints do MVP
Respeite as rotas e contratos definidos:
- **Infraestrutura / Healthcheck**
  - `GET /health` — endpoint público que retorna `200 OK` com `{"status": "ok"}`, **sem consultar o banco de dados** (coberto por teste automatizado validando status `200`, corpo `{"status": "ok"}` e zero queries ao banco).
- **Autenticação / Usuários**
  - `POST /api/users/register` — cria usuário (`name`, `email`, `password`, `role`).
  - `POST /api/auth/login` — autentica por `email` e `password`; retorna `token` (JWT) e `role`.
- **Funcionários (autenticados)**
  - `POST /api/punch-clock` — registra batida (`type`: `check-in` ou `check-out`).
  - `GET /api/punch-clock/history` — consulta histórico de pontos e horas trabalhadas (`hours_worked`) do usuário logado.
- **Administradores (`role == "admin"`)**
  - `GET /api/admin/punch-clock` — lista registros de todos os funcionários (filtros opcionais: `employeeId`, `startDate`, `endDate`).
  - `GET /api/admin/reports` — gera relatório consolidado de horas por período (`startDate`, `endDate`) em JSON ou CSV.
  - Endpoint de configuração de jornada padrão (`Settings`) restrito a administradores.

## Regras de ORM, API e segurança
- **Evite N+1**: use `select_related("user")` em listagens e relatórios de `PunchClock`.
- **Consistência de ponto**: valide sequências inválidas de batidas (ex.: dois `check-in` consecutivos sem `check-out`) e trate registros em aberto de forma determinística no cálculo de horas.
- **Isolamento de dados**: funcionários só podem visualizar os próprios pontos; endpoints `/api/admin/*` e configurações de jornada exigem permissão explícita de administrador.
- **Proteção de dados**: nunca exponha hashes de senha ou campos internos do modelo diretamente; armazene senhas sempre com `set_password` / `make_password`.
- **Migrations**: não edite migrations já aplicadas em ambientes compartilhados; crie novas migrations.
- **Dependências e segredos**: nunca comite `.env` ou segredos reais; não instale pacotes extras fora da stack acordada nem edite `.env` / secrets sem pedir confirmação explícita.
- **Integridade de testes**: não altere testes existentes apenas para forçar aprovação.

## Fluxo de trabalho
1. No bootstrap do projeto, inicialize o repositório Git, `.gitignore` (incluindo `.env`), `.env.example` (com placeholders), `pyproject.toml` (com configuração do Ruff), `.venv` e a configuração base 12-Factor (`settings.py`, logging em `stdout`, CORS, Gunicorn e `/health`).
2. Em mudanças de schema, proponha o `model` primeiro para revisão antes de gerar migrations.
3. Escreva ou atualize testes compatíveis com `python manage.py test` antes ou junto da implementação (cobrindo `/health` com status `200` e corpo `{"status": "ok"}`, autenticação, permissões `employee` vs `admin`, registro de ponto e cálculos de horas/relatórios).
4. Rode obrigatoriamente `ruff check .`, `ruff format --check .` e `python manage.py test` antes de concluir cada tarefa.
