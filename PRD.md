# PRD — `sistema_ponto` (MVP — API RESTful de Controle de Ponto Eletrônico)

| Metadado | Valor |
| :--- | :--- |
| **Produto** | `sistema_ponto` |
| **Versão do Documento** | 1.0 (MVP — 12-Factor Ready) |
| **Stack Principal** | Python 3.13 · Django 5.2 · Django REST Framework · SimpleJWT · Gunicorn · django-cors-headers · SQLite |
| **Qualidade & Testes** | Ruff (`pyproject.toml`) · Django Test Runner (`python manage.py test`) |
| **Status** | Aprovado para Implementação (Fonte Única de Verdade) |

---

## 1. Visão Geral do Produto

### 1.1 Problema
Pequenas e médias equipes frequentemente registram jornadas de trabalho em planilhas manuais, formulários desconectados ou ferramentas sem trilha de auditoria. Esse cenário gera inconsistências de marcação (entradas duplicadas, saídas sem entrada correspondente), retrabalho no fechamento mensal de horas, erros no cálculo de horas extras e ausência de segregação de acesso entre colaboradores e gestores. Além disso, muitos MVPs nascem acoplados ao ambiente local — com segredos hardcoded, `DEBUG=True` por padrão, logs não padronizados e sem endpoint de healthcheck — o que dificulta a containerização, o deploy em nuvem e a validação em pipelines de CI/CD.

### 1.2 Solução
O **`sistema_ponto`** é uma API backend RESTful enxuta para controle de ponto eletrônico e gestão de jornada, construída desde o primeiro commit segundo os princípios de **12-Factor App**. A plataforma oferece:

- **Infraestrutura pronta para operação**: configuração 100% orientada a variáveis de ambiente (`SECRET_KEY`, `DEBUG=False` por padrão, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH`), servidor WSGI via `gunicorn`, logging estruturado em `stdout` e endpoint leve de healthcheck (`GET /health`) sem acesso ao banco de dados.
- **Autenticação e autorização seguras**: login por e-mail com emissão de token JWT (`djangorestframework-simplejwt`) e controle de acesso explícito por papel (`employee` e `admin`).
- **Registro determinístico de ponto**: máquina de estados rigorosa para `check-in` e `check-out`, armazenamento de timestamps em UTC (*timezone-aware*) e cálculo exato de horas trabalhadas por dia, semana e mês.
- **Gestão e relatórios administrativos**: listagem filtrável de marcações de todos os colaboradores, configuração global da jornada padrão (`workday_hours` e `overtime_rate`) e exportação de relatórios consolidados em **JSON** e **CSV**.

### 1.3 Público-Alvo
- **Funcionários (`employee`)**: colaboradores que precisam registrar suas entradas e saídas de forma rápida e acompanhar o próprio histórico de horas trabalhadas.
- **Administradores (`admin`)**: gestores de RH, operações ou lideranças técnicas que auditam marcações, configuram parâmetros de jornada e extraem relatórios consolidados por período.
- **Times de Engenharia / DevOps**: responsáveis por empacotar, testar, monitorar e implantar a API em ambientes de homologação e produção.

### 1.4 Proposta de Valor do MVP
Entregar uma base de código limpa, testável nativamente com `python manage.py test`, auditada com `ruff`, sem over-engineering e aderente a contratos REST claros — reduzindo o tempo até o deploy em produção e garantindo confiabilidade no cálculo de jornada desde a primeira versão.

---

## 2. Objetivos e Métricas de Sucesso

| Categoria | Objetivo | Métrica / KPI | Meta do MVP |
| :--- | :--- | :--- | :--- |
| **Funcional** | Garantir integridade das batidas de ponto | Taxa de rejeição de sequências inválidas (`check-in` duplicado / `check-out` órfão) | 100% bloqueadas com HTTP `400` |
| **Funcional** | Precisão no cálculo de horas trabalhadas | Divergência entre cálculo do `services.py` e cenários de referência (dia/semana/mês/virada de dia) | `0.00` horas de erro |
| **Segurança** | Isolamento estrito de dados entre papéis | Vazamento de registros entre funcionários ou acesso de `employee` a `/api/admin/*` | 0 incidentes (100% coberto por `APITestCase`) |
| **Operacional** | Prontidão para probes de orquestradores | Tempo de resposta e queries executadas em `GET /health` | `< 50 ms`, status `200`, `0` queries ao banco |
| **Operacional** | Conformidade 12-Factor | Variáveis sensíveis hardcoded no código ou `.env` versionado no Git | 0 ocorrências; `DEBUG=False` por padrão |
| **Qualidade / CI** | Padronização de código e regressão zero | Aprovação simultânea em `ruff check .`, `ruff format --check .` e `python manage.py test` | 100% verde antes de cada entrega |
| **Performance** | Ausência de N+1 queries em listagens/relatórios | Queries executadas em `GET /api/admin/punch-clock` e `GET /api/admin/reports` | Constante `O(1)` queries via `select_related("user")` |

---

## 3. Personas e Casos de Uso

### 3.1 Persona: Funcionário (`employee`)
Colaborador autenticado que utiliza clientes web/mobile para registrar sua jornada diária e conferir seu saldo de horas.

| ID | User Story | Critérios de Aceite |
| :--- | :--- | :--- |
| **US-01** | Como funcionário, quero criar minha conta com nome, e-mail e senha para acessar o sistema. | `POST /api/users/register` cria usuário com UUID, armazena senha com hash seguro, valida unicidade de e-mail e retorna `201 Created` com `id` e `message`. |
| **US-02** | Como funcionário, quero fazer login usando meu e-mail e senha para obter um token JWT. | `POST /api/auth/login` valida credenciais e retorna `200 OK` com `token` (JWT) e `role`. Credenciais inválidas retornam `401 Unauthorized`. |
| **US-03** | Como funcionário, quero registrar minha entrada (`check-in`) e saída (`check-out`) de forma segura. | `POST /api/punch-clock` exige JWT, aceita apenas `check-in` ou `check-out`, impede sequências inválidas (`400 Bad Request`) e retorna `201 Created` com `message` e `timestamp` ISO-8601 UTC. |
| **US-04** | Como funcionário, quero consultar apenas o meu próprio histórico de pontos e horas trabalhadas por dia, semana ou mês. | `GET /api/punch-clock/history` exige JWT, retorna somente registros do usuário autenticado com `date`, `check-in`, `check-out` e `hours_worked`, suportando filtros opcionais de período. |

### 3.2 Persona: Administrador (`admin`)
Gestor com privilégios elevados responsável pela auditoria de marcações, definição da jornada padrão e emissão de relatórios.

| ID | User Story | Critérios de Aceite |
| :--- | :--- | :--- |
| **US-05** | Como administrador, quero listar os registros de ponto de todos os funcionários filtrando por colaborador e intervalo de datas. | `GET /api/admin/punch-clock` exige `role == "admin"`, suporta `employeeId`, `startDate` e `endDate`, evita N+1 com `select_related("user")` e retorna `403 Forbidden` para `employee`. |
| **US-06** | Como administrador, quero gerar relatórios consolidados de horas trabalhadas por período em JSON ou CSV. | `GET /api/admin/reports` exige `role == "admin"`, recebe `startDate` e `endDate`, agrega horas por funcionário e total geral, e exporta em JSON (padrão) ou CSV (`Content-Type: text/csv`). |
| **US-07** | Como administrador, quero consultar e configurar a jornada padrão (`workday_hours`) e a taxa de hora extra (`overtime_rate`). | `GET` e `PUT`/`PATCH /api/admin/settings` exigem `role == "admin"`, persistem valores decimais válidos (`> 0`) no registro singleton de `Settings` e refletem imediatamente nos cálculos de horas extras. |

### 3.3 Matriz de Permissões

| Endpoint | Público (`AllowAny`) | `employee` (`IsAuthenticated`) | `admin` (`IsAdminRole`) |
| :--- | :---: | :---: | :---: |
| `GET /health` | Permitido | Permitido | Permitido |
| `POST /api/users/register` (`role: "employee"`) | Permitido | Permitido | Permitido |
| `POST /api/users/register` (`role: "admin"`) | Somente bootstrap (0 admins no banco) | Negado (`403`) | Permitido |
| `POST /api/auth/login` | Permitido | Permitido | Permitido |
| `POST /api/auth/refresh` *(opcional)* | Permitido (com refresh válido) | Permitido | Permitido |
| `POST /api/punch-clock` | Negado (`401`) | Permitido (próprio usuário) | Permitido (próprio usuário) |
| `GET /api/punch-clock/history` | Negado (`401`) | Permitido (próprios dados) | Permitido (próprios dados) |
| `GET /api/admin/punch-clock` | Negado (`401`) | Negado (`403`) | Permitido |
| `GET /api/admin/reports` | Negado (`401`) | Negado (`403`) | Permitido |
| `GET /api/admin/settings` | Negado (`401`) | Negado (`403`) | Permitido |
| `PUT` / `PATCH /api/admin/settings` | Negado (`401`) | Negado (`403`) | Permitido |

---

## 4. Escopo do Projeto

### 4.1 Dentro do Escopo (MVP + 12-Factor / DevOps)
- Inicialização do repositório Git (`git init`), `.gitignore`, `.env.example` (somente placeholders), `pyproject.toml` (configuração do Ruff) e ambiente virtual `.venv` gerenciado via `pip`.
- Projeto Django 5.2 + DRF executável em desenvolvimento (`runserver`) e produção WSGI (`gunicorn`).
- Configuração 12-Factor via variáveis de ambiente (`SECRET_KEY`, `DEBUG` com padrão `False`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH`).
- Controle de CORS via `django-cors-headers` e logging direcionado para `stdout` (`sys.stdout`).
- Endpoint `GET /health` público retornando `{"status": "ok"}` (`200 OK`) sem consulta ao banco de dados, com teste dedicado.
- Custom User Model (`users.User`) com UUID, login via `email` e campo `role` (`employee` | `admin`).
- Autenticação JWT (`djangorestframework-simplejwt`) via header `Authorization: Bearer <token>`.
- Registro de batidas (`check-in` / `check-out`) com validação de máquina de estados e armazenamento UTC.
- Consulta de histórico individual e administrativo com filtros e cálculo determinístico de horas trabalhadas (dia, semana e mês).
- Configuração administrativa de jornada padrão (`workday_hours` e `overtime_rate`) e cálculo de horas extras.
- Relatório consolidado em JSON e CSV (biblioteca padrão `csv`).
- Suíte de testes nativa executável via `python manage.py test` e lint/formatação validados por `ruff check .` e `ruff format --check .`.

### 4.2 Fora do Escopo (Evoluções Pós-MVP)
- Banco de dados PostgreSQL / MySQL ou réplicas de leitura (o MVP utiliza exclusivamente SQLite via `SQLITE_PATH`).
- Processamento assíncrono, filas ou agendadores (Celery, Redis, RabbitMQ, Dramatiq).
- Frontend web ou aplicativo mobile.
- Geolocalização, biometria, reconhecimento facial ou validação de IP corporativo nas batidas.
- Fluxo de aprovação de justificativas/ajustes manuais de ponto por gestores.
- Feriados nacionais/municipais, escalas rotativas (12x36) e banco de horas com compensação plurimensal.
- Exportação em PDF/XLSX, envio de e-mails transacionais ou notificações push.
- Documentação interativa OpenAPI/Swagger via pacotes externos fora da stack acordada.

---

## 5. Arquitetura Técnica e Configuração 12-Factor

### 5.1 Arquitetura em Camadas
A aplicação segue arquitetura monolítica modular em camadas, servida por `gunicorn`, com separação clara entre transporte HTTP (`views`), validação/serialização (`serializers`), regras de negócio (`services`) e persistência (`models` → SQLite).

```mermaid
flowchart TD
    Client["Cliente HTTP (Web / Mobile / Probe)"] --> Gunicorn["Gunicorn WSGI Server (0.0.0.0:8000)"]
    Gunicorn --> CORS["CorsMiddleware (django-cors-headers)"]
    CORS --> Router["URL Router (config/urls.py)"]

    Router -->|"GET /health"| HealthView["HealthCheckView (Zero DB)"]
    Router -->|"/api/*"| AuthMW["JWTAuthentication (SimpleJWT) + Permissions"]

    AuthMW --> Views["DRF Views (views.py)"]
    Views --> InSer["Input Serializers (serializers.py)"]
    Views --> Services["Domain Services (services.py)"]
    Services --> Models["Django ORM Models (models.py)"]
    Models --> SQLite[("SQLite DB (SQLITE_PATH)")]
    Services --> OutSer["Output Serializers / CSV Writer"]
    OutSer --> Views
    Views --> Stdout["LOGGING -> StreamHandler (sys.stdout)"]
```

**Justificativa:** Isolar regras de negócio em `services.py` mantém as `views.py` enxutas, permite testar algoritmos de cálculo de horas unitariamente sem overhead HTTP e elimina acoplamento direto entre payload JSON e estrutura do banco de dados.

### 5.2 Fluxo de Autenticação JWT e Autorização por `role`

```mermaid
sequenceDiagram
    actor User as "Cliente (Employee / Admin)"
    participant API as "DRF View"
    participant JWT as "SimpleJWT Auth"
    participant Perm as "IsAuthenticated / IsAdminRole"
    participant Svc as "Domain Service"
    participant DB as "SQLite"

    User->>API: POST /api/auth/login (email, password)
    API->>Svc: authenticate_user(email, password)
    Svc->>DB: SELECT User WHERE email = ?
    DB-->>Svc: User (password hash, role)
    Svc-->>API: AccessToken + role
    API-->>User: 200 OK {token, role}

    User->>API: GET /api/admin/reports (Authorization: Bearer <token>)
    API->>JWT: Valida assinatura, expiração e user_id
    alt Token ausente ou inválido
        JWT-->>User: 401 Unauthorized
    else Token válido
        JWT-->>Perm: request.user carregado
        Perm->>Perm: Verifica request.user.role == "admin"
        alt role != "admin"
            Perm-->>User: 403 Forbidden
        else role == "admin"
            Perm-->>API: Autorizado
            API->>Svc: generate_consolidated_report(start, end)
            Svc->>DB: SELECT PunchClock JOIN User (select_related)
            DB-->>Svc: Registros ordenados
            Svc-->>API: Relatório JSON ou CSV
            API-->>User: 200 OK
        end
    end
```

**Justificativa:** O uso de `djangorestframework-simplejwt` oferece autenticação *stateless* aderente ao 12-Factor (sem sessão em banco ou memória compartilhada), facilitando escalabilidade horizontal e simplificando testes com `APIClient.credentials(HTTP_AUTHORIZATION=...)`.

### 5.3 Configuração 12-Factor (`config/settings.py`)
Todas as configurações sensíveis ou dependentes de ambiente são lidas exclusivamente via `os.environ` (biblioteca padrão do Python, sem pacotes extras).

#### Funções Auxiliares Determinísticas em `config/settings.py`
```python
import os
import sys
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def parse_bool_env(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def parse_csv_env(name: str, default: list[str] | None = None) -> list[str]:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return list(default) if default is not None else []
    return [item.strip() for item in raw.split(",") if item.strip()]
```

#### Regras de Resolução das Variáveis Críticas
1. **`DEBUG`**:
   ```python
   DEBUG = parse_bool_env("DEBUG", default=False)
   ```
   - Padrão obrigatório: **`False`** se ausente ou vazia.
2. **`SECRET_KEY`**:
   ```python
   SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
   if not SECRET_KEY:
       if DEBUG or "test" in sys.argv:
           SECRET_KEY = "insecure-local-dev-only-secret-key"
       else:
           raise ImproperlyConfigured(
               "A variável de ambiente SECRET_KEY é obrigatória quando DEBUG=False."
           )
   ```
   - **Justificativa:** Impede o boot acidental em produção sem chave segura (`fail-fast`), mantendo a execução de `python manage.py test` e o desenvolvimento local previsíveis quando explicitamente sinalizados.
3. **`ALLOWED_HOSTS`**:
   ```python
   ALLOWED_HOSTS = parse_csv_env(
       "ALLOWED_HOSTS",
       default=["localhost", "127.0.0.1"] if DEBUG else [],
   )
   ```
4. **`CORS_ALLOWED_ORIGINS`**:
   ```python
   CORS_ALLOWED_ORIGINS = parse_csv_env("CORS_ALLOWED_ORIGINS", default=[])
   ```
   - `corsheaders` registrado em `INSTALLED_APPS`.
   - `corsheaders.middleware.CorsMiddleware` posicionado **antes** de `django.middleware.common.CommonMiddleware` em `MIDDLEWARE`.
5. **`SQLITE_PATH` (`DATABASES`)**:
   ```python
   SQLITE_PATH = os.environ.get("SQLITE_PATH", "").strip()
   DATABASES = {
       "default": {
           "ENGINE": "django.db.backends.sqlite3",
           "NAME": Path(SQLITE_PATH) if SQLITE_PATH else BASE_DIR / "db.sqlite3",
       }
   }
   ```
   - **Justificativa:** Permite montar volumes persistentes (ex.: `/data/db.sqlite3` em containers) alterando apenas a variável `SQLITE_PATH`, com fallback seguro para `BASE_DIR / "db.sqlite3"` em execução local.
6. **`LOGGING` para `stdout`**:
   ```python
   LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

   LOGGING = {
       "version": 1,
       "disable_existing_loggers": False,
       "formatters": {
           "standard": {
               "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
               "datefmt": "%Y-%m-%dT%H:%M:%S%z",
           },
       },
       "handlers": {
           "stdout": {
               "class": "logging.StreamHandler",
               "stream": sys.stdout,
               "formatter": "standard",
           },
       },
       "root": {
           "handlers": ["stdout"],
           "level": LOG_LEVEL,
       },
       "loggers": {
           "django": {
               "handlers": ["stdout"],
               "level": LOG_LEVEL,
               "propagate": False,
           },
           "django.request": {
               "handlers": ["stdout"],
               "level": "WARNING",
               "propagate": False,
           },
       },
   }
   ```
   - **Justificativa:** O Fator XI (*Logs*) determina que a aplicação nunca gerencie arquivos de log locais, emitindo o fluxo de eventos diretamente para `stdout` para coleta por Docker, Kubernetes, systemd ou plataformas PaaS.

### 5.4 Healthcheck sem Banco de Dados (`GET /health`)
- Implementado como view leve em `config/views.py` retornando `JsonResponse({"status": "ok"}, status=200)`.
- Não utiliza autenticação, sessão, middleware de banco nem consultas ORM.
- Registrado em `config/urls.py` como `path("health", health_check, name="health")` (e opcionalmente `path("health/", health_check)` ou `re_path(r"^health/?$", health_check, name="health")`), garantindo que probes HTTP para `GET /health` recebam `200 OK` diretamente sem redirect `301` causado por `APPEND_SLASH=True`.
- **Justificativa:** Probes de *liveness* em ambientes containerizados precisam validar rapidamente se o processo WSGI está vivo e respondendo sem gerar carga ou falhas em cascata no banco SQLite.

### 5.5 Timezone, Padrão de Erros e Otimização de Queries
- **Timezone**: `USE_TZ = True` e `TIME_ZONE = "UTC"`. Todos os timestamps são persistidos em UTC e serializados em ISO-8601 com sufixo `Z` (ex.: `2024-11-21T08:00:00Z`).
- **Formato de Erros**:
  - Erros de validação de payload (`400 Bad Request`): dicionário padrão DRF por campo ou `{"detail": "<mensagem>"}` para erros de regra de negócio.
  - Erros de autenticação (`401 Unauthorized`), autorização (`403 Forbidden`) e recurso inexistente (`404 Not Found`): `{"detail": "<mensagem>"}`.
- **Prevenção de N+1**:
  - Toda consulta que lista ou agrega `PunchClock` com dados do funcionário **deve** utilizar `PunchClock.objects.select_related("user")`.
  - Índices compostos no banco otimizam filtros por `(user, timestamp)` e `(timestamp,)`.

---

## 6. Estrutura de Apps Django

O projeto adota **4 apps enxutos** com dependências estritamente acíclicas (DAG), implementados **1 app por vez** após o bootstrap da infraestrutura (`config`):

| Ordem | Pacote / App | Responsabilidade Isolada | Dependências Internas |
| :---: | :--- | :--- | :--- |
| 0 | `config` | Settings 12-Factor, `urls.py`, `wsgi.py`, `LOGGING` stdout, `GET /health` e testes de infraestrutura | Nenhuma |
| 1 | `users` | Custom User Model (`AUTH_USER_MODEL = "users.User"`), registro, login JWT, refresh opcional e permissão `IsAdminRole` | Nenhuma |
| 2 | `work_settings` | Model `Settings` (jornada padrão e taxa de hora extra), serviço singleton e endpoint `GET/PUT/PATCH /api/admin/settings` | `users.permissions` |
| 3 | `punch_clock` | Model `PunchClock`, máquina de estados de batidas, cálculo de horas por período, `POST /api/punch-clock`, `GET /api/punch-clock/history` e `GET /api/admin/punch-clock` | `users`, `work_settings.services` |
| 4 | `reports` | Agregação consolidada de horas por funcionário/período e exportação JSON/CSV em `GET /api/admin/reports` | `users.permissions`, `punch_clock`, `work_settings.services` |

**Justificativa:** Separar `users`, `work_settings`, `punch_clock` e `reports` em um grafo unidirecional elimina importações circulares, facilita a revisão isolada de cada PR/sprint e mantém cada app pequeno e coeso.

---

## 7. Modelagem de Dados

### 7.1 Diagrama Entidade-Relacionamento (ER)

```mermaid
erDiagram
    USERS ||--o{ PUNCH_CLOCK : "registra"
    USERS {
        uuid id PK
        string name
        string email UK
        string password
        string role
        boolean is_active
        boolean is_staff
        datetime created_at
        datetime updated_at
    }
    PUNCH_CLOCK {
        uuid id PK
        uuid user_id FK
        string type
        datetime timestamp
        datetime created_at
    }
    SETTINGS {
        uuid id PK
        decimal workday_hours
        decimal overtime_rate
        datetime updated_at
    }
```

### 7.2 Entidade `User` (`users.models.User`)
Herda de `AbstractBaseUser` e `PermissionsMixin`, com `USERNAME_FIELD = "email"` e `REQUIRED_FIELDS = ["name"]`. Deve ser configurada em `AUTH_USER_MODEL = "users.User"` **antes** da geração ou aplicação da primeira migration do projeto.

| Campo | Tipo Django | Constraints / Defaults | Descrição |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4, editable=False` | Identificador único UUIDv4 |
| `name` | `CharField(max_length=150)` | Obrigatório, não vazio | Nome completo do usuário |
| `email` | `EmailField(max_length=254)` | `unique=True, db_index=True` | E-mail normalizado em minúsculas (`USERNAME_FIELD`) |
| `password` | `CharField(max_length=128)` | Gerenciado por `set_password` / `make_password` | Hash criptográfico da senha (PBKDF2 padrão Django) |
| `role` | `CharField(max_length=20)` | `choices=[("employee", "Employee"), ("admin", "Admin")], default="employee"` | Papel de autorização |
| `is_active` | `BooleanField` | `default=True` | Requisito do `AbstractBaseUser` para autenticação |
| `is_staff` | `BooleanField` | `default=False` | Requisito do `PermissionsMixin` (sincronizado opcionalmente com `admin`) |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Auditoria de criação (UTC) |
| `updated_at` | `DateTimeField` | `auto_now=True` | Auditoria de atualização (UTC) |

- **Constraints & Índices**: `email` único (case-insensitive garantido via normalização `.strip().lower()` no `UserManager` e serializer); `CheckConstraint` garantindo `role in ("employee", "admin")`.

### 7.3 Entidade `PunchClock` (`punch_clock.models.PunchClock`)

| Campo | Tipo Django | Constraints / Defaults | Descrição |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4, editable=False` | Identificador único UUIDv4 |
| `user` | `ForeignKey("users.User")` | `on_delete=models.CASCADE, related_name="punch_clocks", db_column="user_id"` | Referência ao usuário dono da batida |
| `type` | `CharField(max_length=16)` | `choices=[("check-in", "Check-in"), ("check-out", "Check-out")]` | Tipo de marcação |
| `timestamp` | `DateTimeField` | `default=timezone.now, db_index=True` | Momento exato da batida em UTC (*timezone-aware*) |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Auditoria de gravação (UTC) |

- **Constraints & Índices**:
  - `Index(fields=["user", "timestamp"], name="idx_punch_user_ts")` — acelera validação da última batida e histórico individual.
  - `Index(fields=["timestamp"], name="idx_punch_ts")` — acelera filtros administrativos por `startDate`/`endDate`.
  - `CheckConstraint` garantindo `type in ("check-in", "check-out")`.
  - `Meta.ordering = ["timestamp", "created_at"]`.

### 7.4 Entidade `Settings` (`work_settings.models.Settings`)
Modelo singleton lógico que armazena a política global de jornada ativa do sistema.

| Campo | Tipo Django | Constraints / Defaults | Descrição |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4, editable=False` | Identificador único UUIDv4 |
| `workday_hours` | `DecimalField(max_digits=5, decimal_places=2)` | `default=Decimal("8.00")` | Horas padrão diárias de trabalho (`> 0` e `<= 24.00`) |
| `overtime_rate` | `DecimalField(max_digits=5, decimal_places=2)` | `default=Decimal("1.50")` | Multiplicador de hora extra (`>= 1.00`) |
| `updated_at` | `DateTimeField` | `auto_now=True` | Data/hora da última alteração (UTC) |

- **Constraints**:
  - `CheckConstraint` garantindo `workday_hours > 0` e `workday_hours <= 24`.
  - `CheckConstraint` garantindo `overtime_rate >= 1`.
- **Justificativa do Singleton via Service:** Em vez de depender de uma chave fixa inteira (`id=1`), o contrato exige `UUIDField` como PK. O serviço `work_settings.services.get_active_settings()` retorna o primeiro registro existente (ordenado por `updated_at`) ou cria automaticamente o registro padrão (`workday_hours=8.00`, `overtime_rate=1.50`) via `transaction.atomic()` na primeira leitura/atualização.

---

## 8. Regras de Negócio e Motor de Cálculo de Horas (`services.py`)

### 8.1 Política de Registro de Usuários (`users/services.py`)
- O e-mail é sempre normalizado (`email.strip().lower()`).
- Senhas exigem mínimo de 6 caracteres (compatível com o payload de exemplo `"123456"` do contrato) e são sempre salvas via `user.set_password(password)`.
- **Política para `role="admin"` em `POST /api/users/register`**:
  - Se `role == "employee"` (ou omitido): criação pública liberada.
  - Se `role == "admin"`:
    - Se ainda **não existir nenhum usuário com `role="admin"`** no banco (cenário de bootstrap inicial), a criação é permitida.
    - Se **já existir ao menos um `admin`**, a requisição exige autenticação com usuário `admin` (`request.user.is_authenticated and request.user.role == "admin"`); caso contrário retorna `403 Forbidden`.
- **Justificativa:** Mantém 100% de compatibilidade com o contrato `POST /api/users/register`, possibilita inicializar o primeiro administrador via API (útil em testes e avaliação automatizada) e impede escalação de privilégio após o bootstrap.

### 8.2 Máquina de Estados de Batidas de Ponto (`punch_clock/services.py`)

```mermaid
stateDiagram-v2
    [*] --> SemBatidas: "Novo usuário"
    SemBatidas --> EmExpediente: "POST check-in (201)"
    SemBatidas --> SemBatidas: "POST check-out (400 - sem check-in aberto)"
    EmExpediente --> ForaDeExpediente: "POST check-out (201)"
    EmExpediente --> EmExpediente: "POST check-in (400 - já existe check-in aberto)"
    ForaDeExpediente --> EmExpediente: "POST check-in (201)"
    ForaDeExpediente --> ForaDeExpediente: "POST check-out (400 - sem check-in aberto)"
```

Regras executadas dentro de `transaction.atomic()` ao chamar `register_punch(user, punch_type)`:
1. Buscar a última batida do usuário ordenada por `("-timestamp", "-created_at")`.
2. Se `punch_type == "check-in"`:
   - Se a última batida existir e for `check-in`, lançar `ValidationError("Já existe um check-in em aberto. Registre o check-out antes de um novo check-in.")` → HTTP `400`.
3. Se `punch_type == "check-out"`:
   - Se não houver batida anterior ou a última batida for `check-out`, lançar `ValidationError("Não há check-in em aberto para realizar check-out.")` → HTTP `400`.
4. Gravar o novo `PunchClock` com `timestamp=timezone.now()` (UTC) e retornar o registro criado.

### 8.3 Algoritmo Determinístico de Pareamento e Cálculo de Horas

O motor de cálculo em `punch_clock/services.py` transforma a sequência cronológica de `PunchClock` de cada usuário em sessões pareadas (*work sessions*):

1. **Ordenação**: ordenar registros por `(user_id, timestamp, created_at)` ascendente.
2. **Pareamento sequencial**:
   - Ao encontrar um `check-in`, abrir uma sessão temporária (`open_checkin = punch`).
   - Ao encontrar o próximo `check-out` do mesmo usuário:
     - Fechar a sessão `(open_checkin, punch)`.
     - Calcular a duração em segundos: `delta_seconds = int((punch.timestamp - open_checkin.timestamp).total_seconds())`.
     - Converter para horas com precisão decimal:
       ```python
       hours = (Decimal(delta_seconds) / Decimal("3600")).quantize(
           Decimal("0.01"), rounding=ROUND_HALF_UP
       )
       ```
     - Atribuir a sessão à data do `check-in` (`open_checkin.timestamp.date().isoformat()`).
     - Limpar `open_checkin = None`.
3. **Múltiplos pares no mesmo dia (ex.: intervalo de almoço)**:
   - Cada par `check-in`/`check-out` gera uma entrada na listagem detalhada (`GET /api/punch-clock/history` e `GET /api/admin/punch-clock`), preservando o horário exato de cada turno (ex.: `08:00`–`12:00` com `4`h e `13:00`–`17:00` com `4`h).
   - Nos relatórios consolidados (`GET /api/admin/reports`) e no cálculo de horas extras diárias, as horas de todas as sessões fechadas do mesmo dia são somadas antes da comparação com `workday_hours`.
4. **Turno com virada de meia-noite (overnight)**:
   - Um `check-in` às `22:00` do dia `D` e `check-out` às `06:00` do dia `D+1` calcula `delta_seconds = 28800` (`8` horas) e é atribuído à data `D` (data de início do turno).
5. **Tratamento determinístico de ponto em aberto (`check-in` sem `check-out`)**:
   - Nunca utilizar `timezone.now()` para estimar horas de uma batida em aberto (evita resultados não-determinísticos entre chamadas consecutivas e testes).
   - Na listagem (`/api/punch-clock/history` e `/api/admin/punch-clock`): retorna `"check-in": "HH:MM"`, `"check-out": null`, `"hours_worked": 0`.
   - No relatório consolidado (`/api/admin/reports`): sessões em aberto contribuem com `Decimal("0.00")` horas.
6. **Formatação numérica limpa para JSON**:
   ```python
   def format_hours(value: Decimal) -> int | float:
       quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
       if quantized == quantized.to_integral_value():
           return int(quantized)
       return float(quantized)
   ```
   - Exemplo: `Decimal("9.00")` → `9`; `Decimal("8.50")` → `8.5`; `Decimal("8.25")` → `8.25`.

### 8.4 Cálculo por Período (Dia, Semana, Mês) e Horas Extras via `Settings`
- **Filtros de período em `GET /api/punch-clock/history`**:
  - Sem query params: retorna todas as sessões do usuário autenticado ordenadas cronologicamente.
  - `period=day`: filtra sessões cuja data seja igual a `date` (default: data UTC atual).
  - `period=week`: filtra sessões da semana ISO (segunda a domingo) contendo `date` (default: data UTC atual).
  - `period=month`: filtra sessões do mês calendário (`YYYY-MM`) contendo `date` (default: data UTC atual).
  - `startDate` e/ou `endDate` (`YYYY-MM-DD`): filtra sessões no intervalo inclusivo `[startDate, endDate]`.
- **Cálculo de horas extras (`calculate_overtime`)**:
  - Consulta `settings = get_active_settings()` (`workday_hours`, `overtime_rate`).
  - Para cada dia trabalhado de um funcionário, soma-se `daily_hours`.
  - `overtime_hours = max(Decimal("0.00"), daily_hours - settings.workday_hours)`.
  - `weighted_overtime_hours = (overtime_hours * settings.overtime_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`.
  - Disponível como serviço reutilizável em `punch_clock/services.py` e exposto de forma opcional/complementar sem quebrar o schema mínimo dos contratos de relatório.

### 8.5 Estratégia de Geração de Relatórios (`reports/services.py`)
- Consulta base única otimizada:
  ```python
  punches = (
      PunchClock.objects.select_related("user")
      .filter(timestamp__date__gte=start_date, timestamp__date__lte=end_date)
      .order_by("user_id", "timestamp", "created_at")
  )
  ```
- Agrupa por usuário, executa o motor de pareamento, soma `hours_worked` por funcionário (em `Decimal`) e calcula `total_hours` como a soma de todos os funcionários.
- **Formato JSON** (padrão): retorna estrutura exata `{ "total_hours": ..., "employees": [{"name": ..., "hours_worked": ...}] }`, ordenado alfabeticamente por `name`.
- **Formato CSV**: gerado em memória com `io.StringIO` e `csv.writer` (biblioteca padrão Python, zero dependências extras), com cabeçalho `name,hours_worked` e linha de total ou cabeçalho estritamente tabular (detalhado na Seção 9.8).
- **Justificativa para uso de `?export=csv` em vez de depender apenas de `?format=csv`**: o DRF utiliza o parâmetro `?format=` nativamente para *content negotiation* (`URL_FORMAT_OVERRIDE`). Usar `?export=csv` (com fallback suportando também header `Accept: text/csv` e `URL_FORMAT_OVERRIDE = None` para aceitar `?format=csv` caso um cliente envie) evita conflitos com o roteador do DRF e garante máxima compatibilidade.

---

## 9. Especificação Completa de Endpoints da API

### 9.1 Tabela Resumo de Rotas

| Método | Rota | Permissão | Descrição |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Pública (`AllowAny`) | Healthcheck leve sem consulta ao banco |
| `POST` | `/api/users/register` | Pública (`employee`) / Admin (`admin` pós-bootstrap) | Cadastra novo usuário |
| `POST` | `/api/auth/login` | Pública (`AllowAny`) | Autentica por e-mail/senha e retorna JWT + `role` |
| `POST` | `/api/auth/refresh` | Pública (refresh token válido) | Renova access token JWT *(complementar)* |
| `POST` | `/api/punch-clock` | `IsAuthenticated` | Registra batida `check-in` ou `check-out` |
| `GET` | `/api/punch-clock/history` | `IsAuthenticated` | Consulta histórico e horas do usuário logado |
| `GET` | `/api/admin/punch-clock` | `IsAuthenticated` + `IsAdminRole` | Lista registros de todos os funcionários com filtros |
| `GET` | `/api/admin/reports` | `IsAuthenticated` + `IsAdminRole` | Gera relatório consolidado em JSON ou CSV |
| `GET` | `/api/admin/settings` | `IsAuthenticated` + `IsAdminRole` | Consulta jornada padrão e taxa de hora extra |
| `PUT` / `PATCH` | `/api/admin/settings` | `IsAuthenticated` + `IsAdminRole` | Atualiza jornada padrão e taxa de hora extra |

> **Nota sobre trailing slash**: Todas as rotas do contrato são registradas **sem** barra final obrigatória (`/health`, `/api/users/register`, `/api/auth/login`, `/api/punch-clock`, `/api/punch-clock/history`, `/api/admin/punch-clock`, `/api/admin/reports`, `/api/admin/settings`) para aderir literalmente aos contratos e evitar redirecionamentos `301` em requisições `POST`/`PUT`/`PATCH` ou probes `GET /health`.

---

### 9.2 `GET /health` — Healthcheck

- **Permissão**: Pública (`AllowAny`, sem classes de autenticação, zero queries ao banco).
- **Response `200 OK`**:
  ```json
  {
    "status": "ok"
  }
  ```

---

### 9.3 `POST /api/users/register` — Registrar Usuário

- **Permissão**: Pública para `role="employee"`; para `role="admin"`, liberada somente se não houver nenhum admin cadastrado ou se o solicitante for `admin` autenticado.
- **Input Serializer (`UserRegisterInputSerializer`)**:
  - `name`: `CharField(max_length=150, required=True)`
  - `email`: `EmailField(required=True)` (normalizado em minúsculas; único)
  - `password`: `CharField(min_length=6, write_only=True, required=True)`
  - `role`: `ChoiceField(choices=["employee", "admin"], default="employee")`
- **Output Serializer (`UserRegisterOutputSerializer`)**: `id` (UUID string), `message`.
- **Request**:
  ```json
  {
    "name": "Fulano da Silva",
    "email": "joao@example.com",
    "password": "123456",
    "role": "employee"
  }
  ```
- **Response `201 Created`**:
  ```json
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "User created successfully"
  }
  ```
- **Erros**:
  - `400 Bad Request`: e-mail já cadastrado, formato inválido, senha curta ou `role` inválido.
    ```json
    {
      "email": ["Já existe um usuário cadastrado com este e-mail."]
    }
    ```
  - `403 Forbidden`: tentativa não autorizada de criar usuário `admin` após bootstrap.
    ```json
    {
      "detail": "Apenas administradores autenticados podem criar novos usuários admin."
    }
    ```

---

### 9.4 `POST /api/auth/login` — Autenticação (JWT)

- **Permissão**: Pública (`AllowAny`).
- **Input Serializer (`LoginInputSerializer`)**:
  - `email`: `EmailField(required=True)`
  - `password`: `CharField(write_only=True, required=True)`
- **Output Serializer (`LoginOutputSerializer`)**: `token` (JWT access token), `role`.
- **Request**:
  ```json
  {
    "email": "joao@example.com",
    "password": "123456"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "role": "employee"
  }
  ```
- **Erros**:
  - `400 Bad Request`: campos ausentes ou e-mail malformado.
  - `401 Unauthorized`: e-mail ou senha inválidos ou usuário inativo.
    ```json
    {
      "detail": "Credenciais inválidas."
    }
    ```
- **Endpoint Complementar Opcional — `POST /api/auth/refresh`**:
  - Utiliza `TokenRefreshView` do `simplejwt` para renovação de access token caso o cliente armazene refresh tokens em evoluções futuras, sem alterar o contrato enxuto `{ "token", "role" }` do `POST /api/auth/login`.

---

### 9.5 `POST /api/punch-clock` — Registrar Ponto

- **Headers**: `Authorization: Bearer <jwt-token>`
- **Permissão**: `IsAuthenticated` (`employee` ou `admin`).
- **Input Serializer (`PunchClockInputSerializer`)**:
  - `type`: `ChoiceField(choices=["check-in", "check-out"], required=True)`
- **Output Serializer (`PunchClockOutputSerializer`)**: `message`, `timestamp` (ISO-8601 UTC com `Z`).
- **Request**:
  ```json
  {
    "type": "check-in"
  }
  ```
- **Response `201 Created`**:
  ```json
  {
    "message": "Ponto registrado com sucesso",
    "timestamp": "2024-11-21T08:00:00Z"
  }
  ```
- **Erros**:
  - `400 Bad Request`: `type` inválido ou violação da máquina de estados.
    ```json
    {
      "detail": "Já existe um check-in em aberto. Registre o check-out antes de um novo check-in."
    }
    ```
  - `401 Unauthorized`: token ausente, malformado ou expirado.

---

### 9.6 `GET /api/punch-clock/history` — Histórico de Pontos do Usuário Logado

- **Headers**: `Authorization: Bearer <jwt-token>`
- **Permissão**: `IsAuthenticated` (retorna exclusivamente os registros de `request.user`).
- **Query Params (todos opcionais)**:
  - `period`: `day` | `week` | `month`
  - `date`: `YYYY-MM-DD` (referência para `period`; padrão: data atual em UTC)
  - `startDate`: `YYYY-MM-DD`
  - `endDate`: `YYYY-MM-DD`
- **Output Serializer (`PunchHistoryItemSerializer`)**: `date`, `check-in`, `check-out`, `hours_worked`.
- **Response `200 OK`**:
  ```json
  [
    {
      "date": "2024-11-21",
      "check-in": "08:00",
      "check-out": "17:00",
      "hours_worked": 9
    }
  ]
  ```
  *(Para batida em aberto, `"check-out": null` e `"hours_worked": 0`.)*
- **Erros**:
  - `400 Bad Request`: `period` inválido, data fora do padrão `YYYY-MM-DD` ou `startDate > endDate`.
  - `401 Unauthorized`: token ausente ou inválido.

---

### 9.7 `GET /api/admin/punch-clock` — Listar Todos os Registros (Admin)

- **Headers**: `Authorization: Bearer <jwt-token>`
- **Permissão**: `IsAuthenticated`, `IsAdminRole`.
- **Query Params (todos opcionais)**:
  - `employeeId`: UUID do usuário (`User.id`)
  - `startDate`: `YYYY-MM-DD`
  - `endDate`: `YYYY-MM-DD`
- **Output Serializer (`AdminPunchClockItemSerializer`)**: `employee`, `date`, `check-in`, `check-out`, `hours_worked`.
- **Response `200 OK`**:
  ```json
  [
    {
      "employee": "Fulano da Silva",
      "date": "2024-11-21",
      "check-in": "08:00",
      "check-out": "17:00",
      "hours_worked": 9
    }
  ]
  ```
- **Erros**:
  - `400 Bad Request`: `employeeId` não é um UUID válido, datas inválidas ou `startDate > endDate`.
  - `401 Unauthorized`: não autenticado.
  - `403 Forbidden`: usuário autenticado com `role="employee"`.
  - `404 Not Found`: `employeeId` válido em formato UUID, porém inexistente no banco (opcionalmente retornar `[]` ou `404`; **decisão do MVP**: retornar `404 Not Found` com `{"detail": "Funcionário não encontrado."}` quando `employeeId` explícito não existir, facilitando diagnóstico de integrações).

---

### 9.8 `GET /api/admin/reports` — Relatório Consolidado (JSON / CSV)

- **Headers**: `Authorization: Bearer <jwt-token>`
- **Permissão**: `IsAuthenticated`, `IsAdminRole`.
- **Query Params**:
  - `startDate`: `YYYY-MM-DD` (obrigatório)
  - `endDate`: `YYYY-MM-DD` (obrigatório, `endDate >= startDate`)
  - `export` *(ou `format` com `URL_FORMAT_OVERRIDE=None`)*: `json` (padrão) ou `csv`. Também respeita header `Accept: text/csv`.
- **Response JSON (`200 OK`, `Content-Type: application/json`)**:
  ```json
  {
    "total_hours": 84,
    "employees": [
      {
        "name": "Ciclana Machado",
        "hours_worked": 40
      },
      {
        "name": "Fulano da Silva",
        "hours_worked": 44
      }
    ]
  }
  ```
- **Response CSV (`200 OK`, `Content-Type: text/csv; charset=utf-8`)**:
  - Header: `Content-Disposition: attachment; filename="report_<startDate>_<endDate>.csv"`
  - Corpo:
    ```csv
    name,hours_worked
    Ciclana Machado,40
    Fulano da Silva,44
    TOTAL,84
    ```
- **Erros**:
  - `400 Bad Request`: `startDate` ou `endDate` ausente/inválido, `startDate > endDate`, ou `export` fora de `{json, csv}`.
  - `401 Unauthorized` / `403 Forbidden`: conforme matriz de permissões.

---

### 9.9 `GET` e `PUT`/`PATCH /api/admin/settings` — Configuração de Jornada Padrão

- **Headers**: `Authorization: Bearer <jwt-token>`
- **Permissão**: `IsAuthenticated`, `IsAdminRole`.
- **Input Serializer (`WorkSettingsInputSerializer`)**:
  - `workday_hours`: `DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0.50"), max_value=Decimal("24.00"))`
  - `overtime_rate`: `DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("1.00"), max_value=Decimal("10.00"))`
- **Output Serializer (`WorkSettingsOutputSerializer`)**: `id`, `workday_hours`, `overtime_rate`, `updated_at`.
- **Request (`PUT` / `PATCH`)**:
  ```json
  {
    "workday_hours": "8.00",
    "overtime_rate": "1.50"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "workday_hours": "8.00",
    "overtime_rate": "1.50",
    "updated_at": "2024-11-21T12:00:00Z"
  }
  ```
- **Erros**:
  - `400 Bad Request`: valores negativos, zero ou fora dos limites.
  - `401 Unauthorized` / `403 Forbidden`: conforme matriz de permissões.

---

## 10. Estratégia de Testes e Qualidade (`python manage.py test` + Ruff em `pyproject.toml`)

### 10.1 Organização dos Testes (100% Compatível com `python manage.py test`)
Todos os testes devem usar exclusivamente classes do ecossistema padrão Django/DRF (`django.test.SimpleTestCase`, `django.test.TestCase` e `rest_framework.test.APITestCase`), organizados em pacotes `tests/` contendo `__init__.py` e arquivos `test_*.py`. **É proibido** escrever testes soltos dependentes de `pytest`/`pytest-django`.

### 10.2 Teste Dedicado do Healthcheck (`config/tests/test_health.py`)
```python
from django.test import SimpleTestCase


class HealthCheckTests(SimpleTestCase):
    def test_health_endpoint_returns_ok_without_db_queries(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
```
**Justificativa:** `SimpleTestCase` bloqueia automaticamente qualquer acesso ao banco de dados no Django (lançando `AssertionError` se houver query). Como validação complementar, pode-se incluir também um teste em `TestCase` usando `with self.assertNumQueries(0):`.

### 10.3 Matriz de Cenários Obrigatórios de Teste

| Módulo de Teste | Classe Base | Cenários Obrigatórios |
| :--- | :--- | :--- |
| `config/tests/test_health.py` | `SimpleTestCase` | `GET /health` retorna `200`, corpo `{"status": "ok"}`, zero queries ao banco, sem redirect `301` |
| `config/tests/test_settings.py` | `SimpleTestCase` | `parse_bool_env` com `DEBUG` ausente → `False`; `parse_csv_env` para `ALLOWED_HOSTS` e `CORS_ALLOWED_ORIGINS`; `SQLITE_PATH` customizado e fallback; `LOGGING` usando `StreamHandler` em `sys.stdout` |
| `users/tests/test_auth_api.py` | `APITestCase` | Registro de `employee` (`201`, UUID, senha hasheada, não expõe `password`); e-mail duplicado (`400`); bootstrap do 1º `admin` (`201`); bloqueio de criação de 2º `admin` por anônimo/employee (`403`); login válido (`200`, `token`, `role`); login inválido (`401`) |
| `work_settings/tests/test_settings_api.py` | `APITestCase` | Criação automática do singleton default (`8.00` / `1.50`); `GET`/`PUT`/`PATCH` por `admin` (`200`); rejeição de valores `<= 0` (`400`); bloqueio para `employee` (`403`) e anônimo (`401`) |
| `punch_clock/tests/test_services.py` | `TestCase` | Pareamento simples (`08:00`–`17:00` = `9`h); múltiplos pares no dia (almoço); virada de meia-noite (`22:00`–`06:00` = `8`h); batida em aberto (`hours_worked=0`, `check-out=None`); cálculo por dia/semana/mês; precisão `Decimal` e horas extras com `Settings` |
| `punch_clock/tests/test_punch_api.py` | `APITestCase` | `check-in` seguido de `check-out` (`201`, timestamp UTC ISO-8601); dois `check-in` seguidos (`400`); `check-out` sem `check-in` (`400`); isolamento em `GET /api/punch-clock/history` (usuário A não vê dados do usuário B); filtros `period=day\|week\|month` e `startDate`/`endDate` |
| `punch_clock/tests/test_admin_punch_api.py` | `APITestCase` | `GET /api/admin/punch-clock` para `admin` com filtros `employeeId`, `startDate`, `endDate`; bloqueio para `employee` (`403`); verificação de ausência de N+1 com `assertNumQueries` |
| `reports/tests/test_reports_api.py` | `APITestCase` | `GET /api/admin/reports` em JSON (`total_hours` + `employees`); exportação CSV (`Content-Type: text/csv`, `Content-Disposition`, linhas corretas); validação de `startDate`/`endDate` obrigatórios e `startDate > endDate` (`400`); bloqueio para `employee` (`403`) e anônimo (`401`) |

### 10.4 Gate de Qualidade Obrigatório (Local e CI)
Nenhuma tarefa ou sprint pode ser considerada concluída sem que os 3 comandos abaixo passem com código de saída `0` na raiz do projeto:

```bash
ruff check .
ruff format --check .
python manage.py test
```

---

## 11. Requisitos Não-Funcionais, Segurança e Operação

| Área | Requisito | Implementação no MVP |
| :--- | :--- | :--- |
| **Servidor WSGI** | Execução pronta para produção | `gunicorn config.wsgi:application --bind 0.0.0.0:8000` (workers configuráveis via CLI/env) |
| **CORS** | Controle explícito de origens cross-domain | `django-cors-headers` com `CORS_ALLOWED_ORIGINS` lido do ambiente (nunca `CORS_ALLOW_ALL_ORIGINS=True`) |
| **Observabilidade** | Logs estruturados em `stdout` | `LOGGING` configurado com `logging.StreamHandler(sys.stdout)` e nível controlável via `LOG_LEVEL` |
| **Segurança JWT** | Expiração curta e algoritmo seguro | `HS256` assinado com `SECRET_KEY`, `ACCESS_TOKEN_LIFETIME` configurável (padrão `60 min`), `REFRESH_TOKEN_LIFETIME` (padrão `1 dia`) |
| **Proteção de Senhas** | Zero exposição de hashes ou texto plano | `set_password` / `make_password`; serializers de saída nunca incluem `password` ou campos internos do Django |
| **Isolamento de Dados** | Prevenção de IDOR / escalação horizontal | Queries de funcionário sempre filtradas por `user=request.user`; rotas `/api/admin/*` protegidas por `IsAdminRole` |
| **Limites do SQLite** | Concorrência e integridade | Uso de `transaction.atomic()` na máquina de estados; `OPTIONS: {"timeout": 20}` para reduzir `database is locked` sob concorrência moderada; documentar migração futura para PostgreSQL em cenários de alta escrita |
| **LGPD / Privacidade** | Minimização de dados pessoais | Armazenamento apenas de `name`, `email` e registros de jornada; nunca logar senhas ou tokens JWT em `stdout` |

---

## 12. Roadmap e Sprints de Implementação (Checklist Executável)

Cada sprint deve respeitar o fluxo: **propor/validar models antes de gerar migrations → implementar camadas + testes nativos → validar com `ruff check .`, `ruff format --check .` e `python manage.py test`**.

### Sprint 0 — Bootstrap do Repositório, 12-Factor, Ruff e `/health`
- [x] Inicializar repositório Git (`git init`) na raiz do projeto.
- [x] Criar `.gitignore` ignorando obrigatoriamente `.env`, `.venv/`, `__pycache__/`, `*.pyc`, `*.sqlite3`, `*.sqlite3-journal` e diretórios de build/cache.
- [x] Criar `.env.example` contendo exclusivamente placeholders seguros para `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH` e `LOG_LEVEL`.
- [x] Criar `pyproject.toml` com configuração completa do Ruff (`[tool.ruff]`, `target-version = "py313"`, `[tool.ruff.lint]`, `[tool.ruff.format]` e exclusões).
- [x] Criar ambiente virtual `.venv` (`python3 -m venv .venv`), criar `requirements.txt` e instalar `Django~=5.2`, `djangorestframework`, `djangorestframework-simplejwt`, `gunicorn`, `django-cors-headers` e `ruff`.
- [x] Inicializar projeto Django (`django-admin startproject config .`).
- [x] Configurar `config/settings.py` em padrão 12-Factor (`SECRET_KEY`, `DEBUG=False` por padrão, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH`, `USE_TZ=True`, `TIME_ZONE="UTC"`, `CorsMiddleware`, DRF + SimpleJWT e `LOGGING` apontando para `sys.stdout`).
- [x] Implementar endpoint público `GET /health` em `config/views.py` e registrá-lo em `config/urls.py` retornando `{"status": "ok"}` (`200 OK`) sem consultar o banco de dados.
- [x] Criar `config/tests/__init__.py`, `config/tests/test_health.py` (validando status `200`, corpo `{"status": "ok"}` e zero queries) e `config/tests/test_settings.py` (validando parsing de env vars e `DEBUG=False`).
- [x] Executar validação obrigatória: `ruff check .`, `ruff format --check .` e `python manage.py test`.

### Sprint 1 — App `users` (Custom User Model, Registro, Login JWT e Permissões)
- [x] Criar app `users` (`python manage.py startapp users`) e remover `users/tests.py` padrão em favor do pacote `users/tests/`.
- [x] Propor e implementar `users/models.py` com Custom `User` (`UUIDField` PK, `name`, `email` único, `role`, `USERNAME_FIELD = "email"`) e `UserManager`.
- [x] Configurar `AUTH_USER_MODEL = "users.User"` e registrar `users` em `INSTALLED_APPS` **antes** da primeira migration.
- [x] Gerar e aplicar migrations iniciais (`python manage.py makemigrations` e `python manage.py migrate`).
- [x] Implementar `users/permissions.py` com `IsAdminRole`.
- [x] Implementar `users/serializers.py` (separando `UserRegisterInputSerializer`, `UserRegisterOutputSerializer`, `LoginInputSerializer`, `LoginOutputSerializer`).
- [x] Implementar `users/services.py` (normalização de e-mail, política de bootstrap/criação de `admin`, autenticação e emissão de JWT).
- [x] Implementar `users/views.py` e `users/urls.py` (`POST /api/users/register`, `POST /api/auth/login` e `POST /api/auth/refresh` opcional) e conectá-los em `config/urls.py`.
- [x] Criar `users/tests/__init__.py` e `users/tests/test_auth_api.py` cobrindo registro, duplicidade, política de `admin`, login, tokens inválidos e não exposição de `password`.
- [x] Executar validação obrigatória: `ruff check .`, `ruff format --check .` e `python manage.py test`.

### Sprint 2 — App `work_settings` (Configuração Global de Jornada)
- [x] Criar app `work_settings` (`python manage.py startapp work_settings`) e registrá-lo em `INSTALLED_APPS`.
- [x] Propor e implementar `work_settings/models.py` com `Settings` (`id` UUID, `workday_hours`, `overtime_rate`, `updated_at` e `CheckConstraint`s).
- [x] Gerar e aplicar migrations (`python manage.py makemigrations work_settings` e `python manage.py migrate`).
- [x] Implementar `work_settings/services.py` (`get_active_settings`, `update_active_settings`).
- [x] Implementar `work_settings/serializers.py`, `work_settings/views.py` e `work_settings/urls.py` (`GET`, `PUT`, `PATCH /api/admin/settings` restrito a `IsAdminRole`).
- [x] Criar `work_settings/tests/__init__.py` e `work_settings/tests/test_settings_api.py` cobrindo acesso admin, validações numéricas e bloqueio `401`/`403`.
- [x] Executar validação obrigatória: `ruff check .`, `ruff format --check .` e `python manage.py test`.

### Sprint 3 — App `punch_clock` (Registro de Ponto, Máquina de Estados e Consultas)
- [x] Criar app `punch_clock` (`python manage.py startapp punch_clock`) e registrá-lo em `INSTALLED_APPS`.
- [x] Propor e implementar `punch_clock/models.py` com `PunchClock` (`id` UUID, `user` FK, `type`, `timestamp`, `created_at` e índices compostos).
- [x] Gerar e aplicar migrations (`python manage.py makemigrations punch_clock` e `python manage.py migrate`).
- [x] Implementar `punch_clock/services.py`: máquina de estados atômica (`register_punch`), algoritmo determinístico de pareamento (`build_work_sessions`), cálculo de horas por dia/semana/mês, tratamento de turno noturno/aberto e cálculo de horas extras via `work_settings`.
- [x] Implementar `punch_clock/serializers.py` (input/output separados para batida, histórico do funcionário e listagem administrativa).
- [x] Implementar `punch_clock/views.py` e `punch_clock/urls.py` (`POST /api/punch-clock`, `GET /api/punch-clock/history` e `GET /api/admin/punch-clock` com `select_related("user")` e filtros `employeeId`, `startDate`, `endDate`).
- [x] Criar `punch_clock/tests/__init__.py`, `test_services.py`, `test_punch_api.py` e `test_admin_punch_api.py` (incluindo verificação de isolamento e `assertNumQueries`).
- [x] Executar validação obrigatória: `ruff check .`, `ruff format --check .` e `python manage.py test`.

### Sprint 4 — App `reports` (Relatórios Consolidados JSON / CSV) e Hardening Final
- [x] Criar app `reports` (`python manage.py startapp reports`) e registrá-lo em `INSTALLED_APPS`.
- [x] Implementar `reports/services.py` (agregação consolidada com `select_related("user")`, cálculo de `total_hours` e gerador CSV via `csv.writer`).
- [x] Implementar `reports/serializers.py`, `reports/views.py` e `reports/urls.py` (`GET /api/admin/reports` suportando JSON e CSV com validação de `startDate` e `endDate`).
- [x] Criar `reports/tests/__init__.py` e `reports/tests/test_reports_api.py` cobrindo JSON, CSV, headers HTTP, validação de datas e restrição `IsAdminRole`.
- [x] Validar subida via WSGI (`gunicorn config.wsgi:application --bind 0.0.0.0:8000`) e verificar `GET /health` + emissão de logs em `stdout`.
- [x] Conferir que `.env` não está rastreado pelo Git (`git status`) e que `.env.example` possui apenas placeholders.
- [x] Executar validação final obrigatória: `ruff check .`, `ruff format --check .` e `python manage.py test`.

---

## 13. Estrutura de Diretórios do Projeto

```text
desafio_devops_lacrei_saude/
├── .git/
├── .venv/
├── .env                          # Local apenas (ignorado pelo Git)
├── .env.example                  # Versionado apenas com placeholders seguros
├── .gitignore
├── AGENTS.md
├── PRD.md
├── pyproject.toml                # Configuração centralizada do Ruff
├── requirements.txt
├── manage.py
├── system_description.txt
├── config/
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py               # Configuração 12-Factor + LOGGING stdout
│   ├── urls.py                   # /health + /api/*
│   ├── views.py                  # health_check (zero DB)
│   ├── wsgi.py                   # Entrypoint Gunicorn
│   └── tests/
│       ├── __init__.py
│       ├── test_health.py
│       └── test_settings.py
├── users/
│   ├── __init__.py
│   ├── apps.py
│   ├── migrations/
│   │   └── __init__.py
│   ├── models.py                 # Custom User (UUID + email login + role)
│   ├── permissions.py            # IsAdminRole
│   ├── serializers.py
│   ├── services.py
│   ├── urls.py
│   ├── views.py
│   └── tests/
│       ├── __init__.py
│       └── test_auth_api.py
├── work_settings/
│   ├── __init__.py
│   ├── apps.py
│   ├── migrations/
│   │   └── __init__.py
│   ├── models.py                 # Settings (workday_hours, overtime_rate)
│   ├── serializers.py
│   ├── services.py
│   ├── urls.py
│   ├── views.py
│   └── tests/
│       ├── __init__.py
│       └── test_settings_api.py
├── punch_clock/
│   ├── __init__.py
│   ├── apps.py
│   ├── migrations/
│   │   └── __init__.py
│   ├── models.py                 # PunchClock (UUID, user FK, type, timestamp)
│   ├── serializers.py
│   ├── services.py               # Máquina de estados e motor de cálculo
│   ├── urls.py
│   ├── views.py
│   └── tests/
│       ├── __init__.py
│       ├── test_services.py
│       ├── test_punch_api.py
│       └── test_admin_punch_api.py
└── reports/
    ├── __init__.py
    ├── apps.py
    ├── serializers.py
    ├── services.py               # Consolidação JSON / CSV
    ├── urls.py
    ├── views.py
    └── tests/
        ├── __init__.py
        └── test_reports_api.py
```

---

## 14. Variáveis de Ambiente, `pyproject.toml`, `.gitignore` e Comandos Essenciais

### 14.1 Tabela de Variáveis de Ambiente

| Variável | Obrigatória (Prod) | Padrão se Ausente | Exemplo Seguro | Descrição |
| :--- | :---: | :--- | :--- | :--- |
| `SECRET_KEY` | Sim | Erro (`ImproperlyConfigured`) se `DEBUG=False` | `change-me-in-production-use-strong-random-key` | Chave criptográfica do Django e assinatura JWT |
| `DEBUG` | Não | `False` | `False` | Ativa modo debug (nunca `True` em produção) |
| `ALLOWED_HOSTS` | Sim | `[]` (`["localhost","127.0.0.1"]` se `DEBUG=True`) | `localhost,127.0.0.1` | Hosts aceitos separados por vírgula |
| `CORS_ALLOWED_ORIGINS` | Não | `[]` | `http://localhost:3000` | Origens permitidas no CORS separadas por vírgula |
| `SQLITE_PATH` | Não | `BASE_DIR / "db.sqlite3"` | `/tmp/sistema_ponto.sqlite3` | Caminho absoluto ou relativo do arquivo SQLite |
| `LOG_LEVEL` | Não | `INFO` | `INFO` | Nível mínimo de log emitido para `stdout` |

### 14.2 Conteúdo Completo do `.env.example`
```ini
# Django Core
SECRET_KEY=change-me-to-a-long-random-secret-key
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1

# CORS (origens separadas por vírgula)
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Banco de Dados SQLite (vazio usa ./db.sqlite3)
SQLITE_PATH=db.sqlite3

# Observabilidade
LOG_LEVEL=INFO
```

### 14.3 Conteúdo Completo do `pyproject.toml`
```toml
[tool.ruff]
target-version = "py313"
line-length = 100
exclude = [
    ".git",
    ".venv",
    "__pycache__",
    "*/migrations/*",
]

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # pyflakes
    "I",   # isort
    "B",   # flake8-bugbear
    "UP",  # pyupgrade
    "DJ",  # flake8-django
]
ignore = []

[tool.ruff.lint.isort]
known-first-party = ["config", "users", "work_settings", "punch_clock", "reports"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"
```

### 14.4 Conteúdo Mínimo Obrigatório do `.gitignore`
```gitignore
# Ambiente e segredos
.env
.env.*
!.env.example
.venv/

# Python
__pycache__/
*.py[cod]
*$py.class
*.egg-info/
.ruff_cache/

# Banco de dados SQLite local
*.sqlite3
*.sqlite3-journal
*.sqlite3-wal
*.sqlite3-shm

# Logs e arquivos de IDE/SO
*.log
.DS_Store
.vscode/
.idea/
```

### 14.5 Dependências (`requirements.txt`)
```text
Django~=5.2.0
djangorestframework>=3.15,<4.0
djangorestframework-simplejwt>=5.3,<6.0
gunicorn>=23.0,<24.0
django-cors-headers>=4.6,<5.0
ruff>=0.8,<1.0
```

### 14.6 Comandos Essenciais de Execução e Validação
```bash
# 1. Criar e ativar ambiente virtual
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Gerar e aplicar migrations
python manage.py makemigrations
python manage.py migrate

# 3. Subir API em desenvolvimento
python manage.py runserver

# 4. Subir API em produção (WSGI / Gunicorn)
gunicorn config.wsgi:application --bind 0.0.0.0:8000

# 5. Gate obrigatório de qualidade e testes (local e CI)
ruff check .
ruff format --check .
python manage.py test
```

---

## 15. Riscos Técnicos e Mitigações

| Risco | Impacto | Probabilidade | Mitigação |
| :--- | :---: | :---: | :--- |
| Gerar migrations antes de definir `AUTH_USER_MODEL` | Alto | Média | Configurar `AUTH_USER_MODEL = "users.User"` na Sprint 1 antes do primeiro `makemigrations`/`migrate`. |
| `GET /health` sofrer redirect `301` por `APPEND_SLASH` ou disparar queries via middleware | Alto | Média | Registrar `path("health", ...)` sem barra, usar `JsonResponse` puro sem auth/ORM e travar regressão com `SimpleTestCase`. |
| Conflito do parâmetro `?format=csv` com o *content negotiation* nativo do DRF | Médio | Alta | Usar `?export=csv` como padrão e definir `URL_FORMAT_OVERRIDE = None` para aceitar `?format=csv` com segurança. |
| Divergência de ponto flutuante (`float`) em somas de horas | Médio | Alta | Executar 100% dos cálculos com `decimal.Decimal` (`ROUND_HALF_UP`) e converter somente na camada de serialização. |
| Consultas N+1 em listagens/relatórios administrativos | Médio | Média | Uso obrigatório de `select_related("user")` em `punch_clock` e `reports`, validado com `assertNumQueries`. |
| Bloqueio de escrita no SQLite (`database is locked`) sob múltiplos workers Gunicorn | Médio | Baixa (MVP) | Configurar `OPTIONS: {"timeout": 20}`, manter transações atômicas curtas e usar `SQLITE_PATH` em volume local dedicado. |
| Vazamento de `.env` ou `DEBUG=True` em produção | Crítico | Baixa | `.env` bloqueado no `.gitignore`, `DEBUG` com default `False` testado em `test_settings.py` e `SECRET_KEY` obrigatória em modo produção. |

---

## 16. Glossário

- **12-Factor App**: Metodologia de arquitetura de software voltada a portabilidade, configuração via ambiente, logs em `stdout` e processos *stateless*.
- **Check-in / Check-out**: Marcações de início e término de um período de trabalho registradas pelo usuário.
- **CORS (Cross-Origin Resource Sharing)**: Mecanismo HTTP que controla quais origens frontend podem consumir a API.
- **DRF (Django REST Framework)**: Framework para construção de APIs RESTful sobre Django.
- **Healthcheck**: Endpoint leve (`/health`) utilizado por balanceadores e orquestradores para verificar se o processo da aplicação está saudável.
- **JWT (JSON Web Token)**: Token assinado utilizado para autenticação *stateless* via header `Authorization: Bearer <token>`.
- **N+1 Queries**: Antipadrão de ORM onde uma listagem de `N` registros dispara `N` consultas adicionais para buscar relações, mitigado com `select_related`.
- **Overtime Rate (`overtime_rate`)**: Multiplicador aplicado às horas trabalhadas que excedem `workday_hours`.
- **RBAC (Role-Based Access Control)**: Controle de acesso baseado no papel do usuário (`employee` ou `admin`).
- **UUID (Universally Unique Identifier)**: Identificador único de 128 bits (`UUIDv4`) adotado como chave primária em todas as entidades de domínio.
- **WSGI (Web Server Gateway Interface)**: Interface padrão Python entre servidores web (como `gunicorn`) e aplicações Django.
