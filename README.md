# Desafio Técnico DevOps — Lacrei Saúde (`sistema_ponto`)

[![CI](https://github.com/marcelovalada/desafio_devops_lacrei_saude/actions/workflows/ci.yml/badge.svg)](https://github.com/marcelovalada/desafio_devops_lacrei_saude/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django 5.2](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Multi--Stage%20%7C%20Non--Root-2496ED?logo=docker&logoColor=white)
![Ruff](https://img.shields.io/badge/Lint-Ruff-D7FF64?logo=ruff&logoColor=black)

API RESTful de controle de ponto eletrônico (**`sistema_ponto`**) construída em **Python 3.13 + Django 5.2 + Django REST Framework**, seguindo os princípios **12-Factor App**, containerizada com **Docker** (multi-stage build, usuário não-root e healthcheck nativo) e automatizada por um pipeline **DevSecOps no GitHub Actions** (detecção de segredos, lint, auditoria de dependências, testes automatizados, scan de vulnerabilidades de imagem e publicação imutável).

Este repositório foi desenvolvido para o **Desafio Técnico de Analista DevOps Voluntário na Lacrei Saúde**, onde segurança, confiabilidade e proteção de dados sensíveis (LGPD) são tratados como pilares desde o primeiro commit.

---

## Sumário

- [1. Aderência aos Critérios de Aceite](#1-aderência-aos-critérios-de-aceite)
- [2. Visão Geral da Aplicação e Arquitetura](#2-visão-geral-da-aplicação-e-arquitetura)
- [3. Como Rodar a Aplicação (Local e com Docker)](#3-como-rodar-a-aplicação-local-e-com-docker)
- [4. Containerização (Dockerfile, `.dockerignore` e `entrypoint.sh`)](#4-containerização-dockerfile-dockerignore-e-entrypointsh)
- [5. Fluxo de CI/CD (GitHub Actions)](#5-fluxo-de-cicd-github-actions)
- [6. Observabilidade (Logs e Healthcheck)](#6-observabilidade-logs-e-healthcheck)
- [7. Checklist de Segurança Aplicado](#7-checklist-de-segurança-aplicado)
- [8. Estratégia de Deploy (Arquitetura AWS)](#8-estratégia-de-deploy-arquitetura-aws)
- [9. Proposta de Rollback Seguro](#9-proposta-de-rollback-seguro)
- [10. Erros Encontrados, Decisões Técnicas e Melhorias Futuras](#10-erros-encontrados-decisões-técnicas-e-melhorias-futuras)
- [11. Uso de IA e Refatoração](#11-uso-de-ia-e-refatoração)

---

## 1. Aderência aos Critérios de Aceite

| Critério do Desafio | Status | Evidência no Repositório |
|---|---|---|
| API Django (Python 3.13 + Django 5) com `/health` | ✅ Implementado | [`config/views.py`](config/views.py), [`config/settings.py`](config/settings.py) + 52 testes automatizados |
| Containerização (Dockerfile + `.dockerignore`, imagem enxuta e não-root) | ✅ Implementado | [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore), [`entrypoint.sh`](entrypoint.sh), [`docker-compose.yml`](docker-compose.yml) |
| Pipeline CI/CD no GitHub Actions (Ruff, testes, build Docker) | ✅ Implementado | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (+ Gitleaks, `pip-audit`, Trivy e push por SHA) |
| Segurança (`.env` fora do Git, Secrets, CORS, HTTPS/TLS, menor privilégio/IAM) | ✅ Implementado + Arquitetado | [`.gitignore`](.gitignore), [`.env.example`](.env.example), CORS via env, `permissions: contents: read`, [Seção 7](#7-checklist-de-segurança-aplicado) |
| Observabilidade (logs da aplicação e do pipeline) | ✅ Implementado | Logs em `stdout/stderr` (Django + Gunicorn + `PYTHONUNBUFFERED=1`) e logs no GitHub Actions ([Seção 6](#6-observabilidade-logs-e-healthcheck)) |
| Documentação completa (execução, CI/CD, deploy, segurança, erros/decisões, IA) | ✅ Implementado | Este `README.md` |
| Proposta escrita de Rollback | ✅ Documentado | [Seção 9 — Proposta de Rollback Seguro](#9-proposta-de-rollback-seguro) |
| Deploy na AWS (opcional) | 🟨 Arquitetado | Não provisionado para evitar custos; arquitetura completa na [Seção 8](#8-estratégia-de-deploy-arquitetura-aws) |
| Terraform / Monitoramento e Alertas (bônus) | 🟨 Mapeado no Roadmap | Detalhado nas [Seções 8](#8-estratégia-de-deploy-arquitetura-aws) e [10.3](#103-melhorias-futuras-propostas) |

---

## 2. Visão Geral da Aplicação e Arquitetura

A API **`sistema_ponto`** gerencia usuários (`employee` e `admin`), autenticação via JWT, registro de batidas (`check-in` / `check-out`), cálculo de horas trabalhadas, configuração de jornada e geração de relatórios (JSON e CSV), além de um endpoint dedicado de healthcheck sem dependência de banco de dados.

### Endpoints principais

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| `GET` | `/health` | Público | Healthcheck da API (`200 OK`, `{"status": "ok"}`, **0 queries** no banco) |
| `POST` | `/api/users/register` | Público / Admin | Cadastro de usuário (`name`, `email`, `password`, `role`) |
| `POST` | `/api/auth/login` | Público | Autenticação por `email` e `password` (retorna JWT e `role`) |
| `POST` | `/api/auth/refresh` | Público (refresh token) | Renovação do token JWT |
| `POST` | `/api/punch-clock` | Autenticado | Registra batida (`check-in` ou `check-out`) com validação de sequência |
| `GET` | `/api/punch-clock/history` | Autenticado | Consulta histórico e `hours_worked` do próprio usuário |
| `GET` | `/api/admin/punch-clock` | Admin | Lista registros de todos os funcionários (filtros: `employeeId`, `startDate`, `endDate`) |
| `GET` | `/api/admin/reports` | Admin | Relatório consolidado de horas por período em JSON ou CSV |
| `GET/PUT/PATCH` | `/api/admin/settings` | Admin | Consulta e atualização de jornada padrão (`workday_hours`, `overtime_rate`) |

### Estrutura do repositório

```text
.
├── .github/workflows/ci.yml   # Pipeline CI/CD (Gitleaks, Ruff, pip-audit, testes, Docker + Trivy + push)
├── config/                    # Configurações Django 12-Factor, URLs, WSGI/ASGI, /health e testes
├── users/                     # Custom User Model (UUID + email), JWT auth e permissões RBAC
├── punch_clock/               # Registro de pontos, validação de sequência e cálculo de horas
├── work_settings/             # Configurações de jornada e hora extra (restrito a admin)
├── reports/                   # Agregação e exportação de relatórios (JSON/CSV)
├── Dockerfile                 # Multi-stage build (python:3.13-slim, venv, não-root, HEALTHCHECK)
├── .dockerignore              # Exclusão de segredos, venv, bancos locais, .git e meta-arquivos
├── docker-compose.yml         # Orquestração local com volume persistente para SQLite
├── entrypoint.sh              # Migrations idempotentes + exec Gunicorn (PID 1)
├── pyproject.toml             # Configuração centralizada do Ruff (lint e formatação)
├── requirements.txt           # Dependências de runtime (as únicas que entram na imagem)
├── requirements-dev.txt       # Dependências de desenvolvimento/CI (Ruff) — fora da imagem
└── .env.example               # Template de variáveis de ambiente (apenas placeholders)
```

---

## 3. Como Rodar a Aplicação (Local e com Docker)

### Pré-requisitos

- **Execução local:** Python 3.13+, `pip` e `git`
- **Execução containerizada (recomendado):** Docker Engine 24+ e Docker Compose v2

### Passo 1 — Configurar variáveis de ambiente

Copie o template `.env.example` para `.env` e defina uma `SECRET_KEY` forte (obrigatória quando `DEBUG=False`, que é o padrão seguro da aplicação):

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Cole o valor gerado na chave `SECRET_KEY` dentro do seu `.env` (o arquivo `.env` está listado no `.gitignore` e no `.dockerignore` e nunca é versionado).

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `SECRET_KEY` | Sim (se `DEBUG=False`) | — | Chave criptográfica do Django e assinatura JWT (mín. 32 bytes) |
| `DEBUG` | Não | `False` | Modo de depuração (sempre `False` em produção) |
| `ALLOWED_HOSTS` | Sim (se `DEBUG=False`) | `[]` | Lista CSV de hosts autorizados (proteção contra Host Header Injection) |
| `CORS_ALLOWED_ORIGINS` | Não | `[]` | Lista CSV de origens permitidas pelo `django-cors-headers` |
| `SQLITE_PATH` | Não | `./db.sqlite3` | Caminho do arquivo SQLite (no Docker: `/app/data/db.sqlite3`) |
| `LOG_LEVEL` | Não | `INFO` | Nível dos logs emitidos em `stdout` (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `USE_X_FORWARDED_PROTO` | Não | `False` | Confia no header `X-Forwarded-Proto` do ALB/proxy TLS (`SECURE_PROXY_SSL_HEADER`). Só habilite atrás de um proxy que sobrescreva o header |
| `SECURE_SSL_REDIRECT` | Não | `False` | Redireciona HTTP → HTTPS (`301`); `/health` é isento para as sondas internas |
| `SECURE_HSTS_SECONDS` | Não | `0` | Ativa HSTS (produção: `31536000`); inclui subdomínios quando > 0 |
| `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` | Não | `True` se `DEBUG=False` | Cookies enviados apenas por HTTPS |

---

### Opção A — Rodando com Docker (Recomendado)

```bash
# 1. Construir a imagem e subir o container em segundo plano
docker compose up --build -d

# 2. Verificar status e healthcheck (aguarde ~15-30s para "(healthy)")
docker compose ps

# 3. Validar o endpoint de saúde
curl -i http://localhost:8000/health
# HTTP/1.1 200 OK
# {"status": "ok"}

# 4. Acompanhar os logs da aplicação em tempo real (stdout/stderr)
docker compose logs -f api

# 5. Confirmar execução com usuário não-root
docker compose exec api id
# uid=...(appuser) gid=...(appuser) groups=...(appuser)
```

Para encerrar preservando o volume de dados:

```bash
docker compose down
# Use `docker compose down -v` apenas se quiser apagar também o volume do banco local.
```

#### Smoke test rápido da API

```bash
# Registrar usuário
curl -s -X POST http://localhost:8000/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Pessoa Usuaria","email":"usuario@exemplo.com","password":"SenhaForte123!","role":"employee"}'

# Autenticar e obter o token JWT
curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"usuario@exemplo.com","password":"SenhaForte123!"}'

# Registrar check-in (substitua <TOKEN> pelo token retornado acima)
curl -s -X POST http://localhost:8000/api/punch-clock \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"type":"check-in"}'
```

#### Rodando a imagem publicada pelo CI (Docker Hub)

```bash
docker pull <dockerhub-username>/sistema-ponto:<commit-sha>
docker run --rm -p 8000:8000 \
  -e SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" \
  -e DEBUG=False \
  -e ALLOWED_HOSTS="localhost,127.0.0.1" \
  <dockerhub-username>/sistema-ponto:<commit-sha>
```

---

### Opção B — Rodando Localmente (Ambiente Virtual Python)

```bash
# 1. Criar e ativar o ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar dependências (runtime + Ruff para lint/formatação)
pip install --upgrade pip
pip install -r requirements-dev.txt

# 3. Aplicar migrations
python manage.py migrate

# 4. Subir a API (desenvolvimento ou WSGI Gunicorn)
python manage.py runserver 0.0.0.0:8000
# ou em modo WSGI:
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --access-logfile - --error-logfile -
```

### Validações locais de qualidade e testes

```bash
ruff check .
ruff format --check .
python manage.py check
python manage.py test --verbosity=2
```

---

## 4. Containerização (`Dockerfile`, `.dockerignore` e `entrypoint.sh`)

A containerização foi desenhada priorizando **imagem enxuta, reprodutibilidade, menor superfície de ataque e operação previsível**:

- **Multi-stage build (`python:3.13-slim`)**:
  - **Stage 1 (`builder`)**: cria um virtualenv isolado em `/opt/venv`, instala `requirements.txt` com `PIP_NO_CACHE_DIR=1` e remove o `pip` do virtualenv ao final do build.
  - **Stage 2 (`runtime`)**: parte de uma nova imagem limpa `python:3.13-slim`, aplica `apt-get update && apt-get upgrade -y` (com limpeza de `/var/lib/apt/lists/*`) para fechar CVEs de pacotes do SO, remove `pip` e `ensurepip` de `/usr/local` (desnecessários em runtime) e copia apenas `/opt/venv` e o código da aplicação. Ferramentas temporárias e caches do build são descartados.
- **Otimização de cache de camadas**: `COPY requirements.txt .` e `pip install` ocorrem antes da cópia do código-fonte, evitando reinstalar dependências a cada mudança no código.
- **Execução como usuário não-root**: criação do usuário de sistema `appuser` sem shell (`/usr/sbin/nologin`), cópia de arquivos com `--chown=appuser:appuser` e preparação prévia de `/app/data` com permissão de escrita para o volume do banco.
- **Healthcheck nativo sem dependências extras**: `HEALTHCHECK` definido diretamente no `Dockerfile` consultando `http://127.0.0.1:8000/health` via `urllib.request` do próprio Python (sem necessidade de instalar `curl` ou `wget`).
- **Shutdown gracioso (PID 1)**: `ENTRYPOINT ["/app/entrypoint.sh"]` em formato EXEC + `exec gunicorn ...` no `entrypoint.sh`, garantindo que o Gunicorn receba sinais `SIGTERM` diretamente do Docker/orquestrador.
- **Imagem só com dependências de runtime**: o `Dockerfile` instala apenas `requirements.txt`; ferramentas de desenvolvimento (Ruff) ficam em `requirements-dev.txt`, que nem entra no contexto de build.
- **Proteção no contexto de build (`.dockerignore`)**: bloqueia explicitamente `.env` e qualquer variante `.env.*` (ex.: `.env.prod`), `.venv/`, `*.sqlite3`, `.git/`, `.github/`, caches e arquivos de documentação, evitando vazamento de credenciais dentro de camadas da imagem.

---

## 5. Fluxo de CI/CD (GitHub Actions)

O workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) implementa uma esteira **fail-fast** em 3 jobs encadeados (`needs:`), disparada em `push` para `main`, `pull_request` para `main` e `workflow_dispatch`:

```mermaid
flowchart TD
    T["Gatilhos: push (main) | pull_request (main) | workflow_dispatch"] --> J1

    subgraph J1["Job 1: lint (Qualidade & Segurança Estática)"]
        direction TB
        L1["Checkout completo (fetch-depth: 0)"] --> L2["Gitleaks (detecção de segredos no histórico Git)"]
        L2 --> L3["Ruff check & Ruff format --check"]
        L3 --> L4["pip-audit (CVEs em requirements.txt)"]
    end

    J1 -->|"needs: lint"| J2

    subgraph J2["Job 2: test (Testes Automatizados)"]
        direction TB
        T1["Config não sensível versionada + SECRET_KEY efêmera mascarada"] --> T2["Python 3.13 + cache de pip"]
        T2 --> T3["python manage.py check"]
        T3 --> T4["python manage.py test --verbosity=2 (52 testes)"]
    end

    J2 -->|"needs: test"| J3

    subgraph J3["Job 3: build (Imagem Docker, Scan & Publicação)"]
        direction TB
        B1["Docker Buildx (load: true, cache GHA)"] --> B2["Trivy Scan (OS + libs | falha em CRITICAL/HIGH)"]
        B2 --> B3{"Evento == push na main?"}
        B3 -->|"Sim"| B4["Login Docker Hub + Tag & Push imutável (github.sha)"]
        B3 -->|"Não (PR / manual)"| B5["Push ignorado (Skipped)"]
    end
```

### Destaques de engenharia no pipeline

- **Princípio do menor privilégio**: `permissions: contents: read` declarado no topo do workflow restringe o `GITHUB_TOKEN` apenas à leitura do código.
- **Controle de concorrência**: `concurrency` cancela automaticamente execuções antigas em Pull Requests (`cancel-in-progress: true`), mas **nunca** cancela builds em andamento na `main`.
- **Supply-chain e reprodutibilidade**: todas as Actions estão fixadas por versão explícita (`@v6`, `@v3`, `@v1.1.0`, `@v0.36.0`, `@v4`, `@v7`) — nunca `@main` ou `@latest`. Como tags podem ser movidas, o próximo passo é fixá-las por commit SHA (ver [10.3](#103-melhorias-futuras-propostas)).
- **SECRET_KEY efêmera nos testes**: o job `test` gera uma chave aleatória por execução (`secrets.token_urlsafe(50)`), mascarada com `::add-mask::`. Nenhuma chave de teste fica armazenada e a suíte roda também em PRs de forks (que não recebem GitHub Secrets).
- **Gate de segurança antes do push**: a imagem é construída localmente (`load: true, push: false`), escaneada pelo **Trivy** (`exit-code: "1"` para `CRITICAL` e `HIGH` corrigíveis) e **somente a mesma imagem aprovada** recebe tag e push.
- **Tag imutável por SHA do commit**: imagens são publicadas como `<user>/sistema-ponto:<github.sha>`, garantindo rastreabilidade 1:1 entre imagem e commit Git e viabilizando rollbacks determinísticos (sem depender de `:latest`).
- **Prevenção de script injection**: variáveis de contexto do GitHub são passadas via `env:` nos steps `run:`, em vez de interpolação direta no shell.

### GitHub Secrets utilizados

Critério adotado: **só é secret o que é sigiloso**. Configuração não sensível do job `test` (`DEBUG=False`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH`) fica versionada no próprio workflow, auditável em code review. A `SECRET_KEY` de teste é gerada a cada execução.

Configurados em `Settings → Secrets and variables → Actions`:

| Secret | Utilização no Workflow |
|---|---|
| `DOCKERHUB_USERNAME` | Usuário/namespace para publicação no Docker Hub |
| `DOCKERHUB_TOKEN` | Personal Access Token (PAT) dedicado para autenticação no Docker Hub |

---

## 6. Observabilidade (Logs e Healthcheck)

- **Logs da aplicação (`stdout/stderr`)**:
  - [`config/settings.py`](config/settings.py) configura `LOGGING` com `logging.StreamHandler` apontando diretamente para `sys.stdout` e nível controlado por `LOG_LEVEL` (padrão `INFO`), incluindo timestamps ISO-8601.
  - O `Dockerfile` define `PYTHONUNBUFFERED=1` para eliminar buffering e garantir emissão imediata.
  - O `entrypoint.sh` inicia o Gunicorn com `--access-logfile - --error-logfile -`, centralizando logs de acesso e erro no stream padrão do container (`docker compose logs -f api`).
  - Em nuvem (AWS ECS), o driver `awslogs` encaminha esses streams diretamente para o **Amazon CloudWatch Logs** com retenção configurável e mascaramento de dados sensíveis.
- **Logs do pipeline (GitHub Actions)**:
  - Cada job registra logs auditáveis por etapa: saída do Gitleaks, Ruff, `pip-audit`, execução individual dos 52 testes (`--verbosity=2`) e relatório tabular do Trivy.
  - Valores de `secrets.*` são mascarados automaticamente (`***`) pelo GitHub Actions.
- **Healthcheck (`GET /health`)**:
  - Endpoint público que responde `200 OK` com `{"status": "ok"}` **sem consultar o banco de dados** (validado por teste automatizado com `assertNumQueries(0)`), servindo como sonda de liveness/readiness tanto para o `HEALTHCHECK` do Docker quanto para o Target Group de um Load Balancer.

---

## 7. Checklist de Segurança Aplicado

Como a Lacrei Saúde lida com dados sensíveis sob a **LGPD**, o projeto adota defesa em profundidade:

- [x] **Proteção de credenciais no repositório**: `.env` e `.env.*` bloqueados no `.gitignore` e `.dockerignore`; `.env.example` contém apenas placeholders; **Gitleaks** audita todo o histórico Git (`fetch-depth: 0`) em todo push e PR.
- [x] **Configuração segura por padrão (12-Factor)**: `DEBUG=False` como padrão; a aplicação recusa iniciar (`ImproperlyConfigured`) se `SECRET_KEY` não estiver definida com `DEBUG=False`.
- [x] **Gerenciamento seguro de secrets**: injeção via **GitHub Secrets** no CI; para produção na AWS, uso de **AWS Secrets Manager** (criptografado com KMS e rotação automática) injetado diretamente nas variáveis da task ECS em memória, sem gravação em disco.
- [x] **CORS restritivo**: `django-cors-headers` ativo com lista explícita em `CORS_ALLOWED_ORIGINS` (padrão `[]`, negando origens não autorizadas; `CORS_ALLOW_ALL_ORIGINS` nunca habilitado).
- [x] **HTTPS/TLS obrigatório (arquitetura de produção)**:
  - Terminação **TLS 1.2+/1.3** no Application Load Balancer (ALB) com certificado gerenciado pelo **AWS Certificate Manager (ACM)**.
  - Listener HTTP (porta 80) configurado exclusivamente com redirecionamento permanente `301` para HTTPS (porta 443).
  - **Endurecimento no Django (implementado em [`config/settings.py`](config/settings.py) e coberto por [`config/tests/test_https_settings.py`](config/tests/test_https_settings.py))**, controlado por variáveis de ambiente: em produção, `USE_X_FORWARDED_PROTO=True` (ativa `SECURE_PROXY_SSL_HEADER`), `SECURE_SSL_REDIRECT=True` e `SECURE_HSTS_SECONDS=31536000`. `SESSION_COOKIE_SECURE` e `CSRF_COOKIE_SECURE` já ficam ligados sempre que `DEBUG=False`, e `X_FRAME_OPTIONS=DENY` e `nosniff` estão sempre ativos.
  - O `/health` fica isento do redirect (`SECURE_REDIRECT_EXEMPT`) porque o `HEALTHCHECK` do Docker e o health check do ALB chegam por HTTP interno; um teste automatizado garante esse comportamento.
- [x] **Princípio do menor privilégio e IAM**:
  - **Container**: processo roda como usuário de sistema não-root (`appuser`, `/usr/sbin/nologin`).
  - **CI/CD**: `permissions: contents: read` no workflow; integração futura com AWS via **OIDC** (tokens temporários STS, eliminando `AWS_ACCESS_KEY_ID` estáticas).
  - **IAM na AWS (arquitetado)**: separação entre *ECS Task Execution Role* (apenas `ecr:GetAuthorizationToken`, `ecr:BatchGetImage` e `ecr:GetDownloadUrlForLayer` no repositório da aplicação, `secretsmanager:GetSecretValue` restrito ao ARN específico do app e `logs:CreateLogStream`/`logs:PutLogEvents` no log group da aplicação) e *ECS Task Role* (zero permissões administrativas).
  - **Isolamento de rede (VPC)**: ALB em subnets públicas (apenas 80/443 abertos); containers ECS em subnets privadas (porta 8000 aceitando tráfego **apenas** do Security Group do ALB); banco RDS em subnets isoladas sem IP público (porta 5432 aceitando tráfego **apenas** do Security Group do ECS).
- [x] **Segurança de dependências e imagem**: `pip-audit` (CVEs Python) + `Trivy` (CVEs de SO e libs bloqueando `CRITICAL`/`HIGH` antes do push) + imagem base `slim` em multi-stage com `apt-get upgrade -y` e remoção de `pip`/`ensurepip` em runtime (zero exceções em `.trivyignore`).
- [x] **Segurança da API**: autenticação JWT (HS256, expiração curta de 60 min), senhas com hashing seguro do Django, RBAC explícito (`employee` vs `admin`), isolamento de dados por usuário e proteção contra Host Header Injection (`ALLOWED_HOSTS`).

---

## 8. Estratégia de Deploy (Arquitetura AWS)

> **Nota:** conforme permitido pelo desafio, o provisionamento real na AWS **não foi executado** para evitar custos, mas toda a aplicação, imagem e pipeline já estão preparados para deploy automatizado na arquitetura abaixo.

```mermaid
flowchart LR
    User["Usuários / Clientes"] -->|"HTTPS (443)"| R53["Route 53 + ACM (TLS 1.2+/1.3)"]
    R53 --> ALB["Application Load Balancer (Subnets Públicas | 80 → 443)"]

    subgraph VPC["AWS VPC"]
        subgraph Priv["Subnets Privadas"]
            ECS["Amazon ECS Fargate (sistema-ponto:&lt;SHA&gt; | porta 8000 | /health)"]
        end
        subgraph Iso["Subnets Isoladas"]
            RDS[("Amazon RDS PostgreSQL (Multi-AZ + Criptografia KMS)")]
        end
    end

    ALB -->|"HTTP interno (SG ALB → SG ECS)"| ECS
    ECS -->|"TCP 5432 (SG ECS → SG RDS)"| RDS
    ECR["Amazon ECR / Docker Hub (Imagens imutáveis por SHA)"] -.->|"Pull da imagem"| ECS
    SM["AWS Secrets Manager (SECRET_KEY, DB_URL)"] -.->|"Injeção em runtime"| ECS
    ECS -.->|"awslogs (stdout/stderr)"| CW["Amazon CloudWatch (Logs + Métricas + Alarmes)"]
    CW -.->|"Alertas"| SNS["AWS SNS / Slack"]
```

### Passo a passo do deploy em produção

1. **Build e validação no CI**: após merge na `main`, o GitHub Actions valida Gitleaks, Ruff, `pip-audit`, testes e Trivy, publicando a imagem imutável `sistema-ponto:<SHA>` no registry (Docker Hub ou Amazon ECR autenticado via **OIDC**).
2. **Evolução de persistência para produção**: o SQLite atende ao MVP local e testes; em produção com múltiplas réplicas no ECS Fargate, a aplicação aponta para **Amazon RDS PostgreSQL** (Multi-AZ, criptografia em repouso via KMS e backups automáticos) via variável de ambiente `DATABASE_URL` injetada pelo **AWS Secrets Manager**.
3. **Execução controlada de migrations**: antes de trocar o tráfego, um passo de CD executa uma task efêmera (*ECS RunTask*) com a nova imagem rodando `python manage.py migrate --noinput`, evitando condições de corrida entre múltiplas réplicas subindo simultaneamente.
4. **Atualização da Task Definition e Service (Blue/Green com CodeDeploy)**:
   - Nova revisão da Task Definition referencia explicitamente a imagem `sistema-ponto:<SHA>`.
   - Novas tasks sobem no Target Group **Green**; o ALB valida o endpoint `GET /health`.
   - Atenção ao `ALLOWED_HOSTS`: o health check do ALB envia o IP privado da task no header `Host`, o que geraria `400 DisallowedHost`. A task adiciona o próprio IP (obtido do *ECS Task Metadata Endpoint*) ao `ALLOWED_HOSTS` na inicialização, ou o health check é configurado com o header `Host` do domínio da aplicação.
   - Com as tasks saudáveis, o tráfego de produção é chaveado do ambiente **Blue** para o **Green** (ou de forma canário: 10% → 50% → 100%).
5. **Observabilidade pós-deploy**: CloudWatch monitora erros HTTP 5xx, latência p95, uso de CPU/memória e saúde do Target Group, disparando alertas no **AWS SNS / Slack** em caso de anomalia.

---

## 9. Proposta de Rollback Seguro

A estratégia de rollback combina **imagens imutáveis por commit SHA** com **Blue/Green Deployment**, garantindo recuperação rápida (RTO em segundos/minutos) e sem necessidade de rebuild em momentos de incidente.

### Cenário 1 — Rollback automático via Blue/Green (ECS + CodeDeploy + ALB)

Durante o *bake time* (ex.: 15 minutos após a virada de tráfego para o ambiente **Green**), o ambiente **Blue** (versão anterior estável) permanece provisionado em standby:

1. Alarmes do **CloudWatch** monitoram continuamente:
   - Falhas consecutivas no healthcheck `GET /health`
   - Taxa de respostas HTTP `5xx` acima do limiar (ex.: > 1% em 2 minutos)
   - Latência p95 acima do SLA definido
2. Se qualquer alarme entrar em estado `ALARM`, o **AWS CodeDeploy** aciona o **rollback automático**, redirecionando 100% do tráfego do ALB de volta para o Target Group **Blue** em segundos.
3. O ambiente **Green** problemático é mantido temporariamente para análise de logs/forense e depois encerrado.

### Cenário 2 — Rollback manual por reversão de imagem imutável

Caso um bug funcional seja detectado após o encerramento do ambiente Blue, a reversão é feita apontando diretamente para a tag imutável (`<SHA_ANTERIOR_ESTAVEL>`) já armazenada e auditada no registry — sem depender de `git revert` imediato nem novo build:

- **Em Amazon ECS:**
  ```bash
  # Listar revisões anteriores estáveis da Task Definition
  aws ecs list-task-definitions --family-prefix sistema-ponto --sort DESC

  # Reverter o serviço para a revisão anterior estável (ex.: revisão 12)
  aws ecs update-service \
    --cluster lacrei-prod \
    --service sistema-ponto-api \
    --task-definition sistema-ponto:12 \
    --force-new-deployment

  # Acompanhar estabilização e healthcheck
  aws ecs wait services-stable --cluster lacrei-prod --services sistema-ponto-api
  ```
- **Em ambiente Docker / Compose:**
  ```bash
  # Substituir a tag pela imagem estável anterior e recriar o container
  # O docker-compose.yml referencia ${DOCKERHUB_USERNAME}/sistema-ponto:${IMAGE_TAG}
  export DOCKERHUB_USERNAME="<dockerhub-username>"
  IMAGE_TAG="<SHA_ANTERIOR_ESTAVEL>" docker compose pull api
  IMAGE_TAG="<SHA_ANTERIOR_ESTAVEL>" docker compose up -d --no-build --no-deps api
  curl -fsS http://localhost:8000/health
  ```
- **Sincronização com o Git**: após restabelecer o serviço, abrir PR com `git revert <SHA_COM_PROBLEMA>` na `main` para manter o código-fonte alinhado ao ambiente de produção e documentar o incidente em um *post-mortem* sem culpabilização (*blameless post-mortem*).

### Cuidado com migrations de banco de dados (*Expand & Contract*)

Para que o rollback da aplicação nunca quebre por incompatibilidade de schema:
- **Migrations sempre *backward-compatible***: novas colunas entram como `NULL`/com default; remoção ou renomeação de colunas/tabelas é feita apenas em um release posterior (*Expand & Contract*).
- **Snapshot pré-migration**: antes de alterações estruturais críticas, gerar snapshot automático do banco (RDS Snapshot) para garantir ponto de restauração seguro.

---

## 10. Erros Encontrados, Decisões Técnicas e Melhorias Futuras

### 10.1 Erros encontrados e soluções aplicadas

1. **Carregamento do `.env` local vs. variáveis de ambiente do SO/CI** *(commit `64fe351`)*
   - **Problema**: como `DEBUG=False` é o padrão seguro e o projeto não dependia de `python-dotenv`, rodar comandos Django localmente falhava com `ImproperlyConfigured` por não ler o `.env` automaticamente.
   - **Solução**: implementado o helper `load_dotenv_file()` em [`config/settings.py`](config/settings.py) usando `os.environ.setdefault()`, carregando o `.env` local **sem jamais sobrescrever** variáveis já injetadas pelo Docker ou pelo GitHub Actions, com testes automatizados em [`config/tests/test_settings.py`](config/tests/test_settings.py).
2. **Aviso `InsecureKeyLengthWarning` do PyJWT (RFC 7518)**
   - **Problema**: chaves `SECRET_KEY` curtas (< 32 bytes) utilizadas em testes emitiam alertas `InsecureKeyLengthWarning` na assinatura JWT com HS256.
   - **Solução**: padronizada e documentada a geração de chaves com `secrets.token_urlsafe(48)` para o `.env` local; no GitHub Actions a chave de teste passou a ser gerada a cada execução (ver item 6).
3. **Permissão de escrita do SQLite com usuário não-root no container**
   - **Problema**: ao rodar o Gunicorn como `appuser`, a montagem de volume em diretório pertencente a `root` causa erro `attempt to write a readonly database`.
   - **Solução**: criação explícita de `/app/data` com `chown appuser:appuser /app/data` no [`Dockerfile`](Dockerfile) antes da diretiva `USER appuser`, garantindo herança correta de permissões pelo volume nomeado.
4. **Limpeza do contexto de build Docker** *(commit `a365b52`)*
   - **Problema**: diretórios de CI (`.github/`) e arquivos de documentação (`*.md`) podiam ser enviados ao daemon Docker e invalidar camadas de cache sem necessidade.
   - **Solução**: refinamento do [`.dockerignore`](.dockerignore) para enviar ao build estritamente o necessário para executar a aplicação.
5. **Bloqueio do Trivy por 16 CVEs `HIGH` na imagem Docker** *(commit `b5116bb`)*
   - **Problema**: no primeiro push do pipeline na `main` (`a365b52`), o Trivy bloqueou o build/push reportando 11 CVEs `HIGH` em pacotes do SO base (`debian 13.8`: `glibc`, `openssl`, `libzstd1`, `shadow-utils`) e 5 CVEs `HIGH` em pacotes Python (`msgpack`, `setuptools`, `urllib3`) originados do `pip` e `ensurepip` presentes no `/opt/venv` e em `/usr/local` (nenhum deles utilizado pela API em runtime).
   - **Solução**: em vez de mascarar os alertas com `.trivyignore`, aplicamos *hardening* diretamente no [`Dockerfile`](Dockerfile) — atualizando os pacotes do SO com `apt-get update && apt-get upgrade -y` (e removendo `/var/lib/apt/lists/*`) no stage final e removendo `pip` e `ensurepip` tanto de `/opt/venv` quanto de `/usr/local`. O pipeline passou no scan do Trivy sem exceções e publicou a imagem imutável no Docker Hub.
6. **Revisão de consistência entre README, código e pipeline**
   - **Problema**: uma revisão final contra os critérios do desafio encontrou divergências entre o que o README afirmava e o que o código fazia:
     - os ajustes de HTTPS do Django (`SECURE_SSL_REDIRECT`, HSTS, cookies seguros) estavam documentados, mas não estavam no `settings.py`;
     - o `.dockerignore` não bloqueava variantes `.env.*`;
     - o rollback via Compose usava `IMAGE_TAG`, mas o `docker-compose.yml` não tinha `image:`;
     - o `ruff` (ferramenta de lint) era instalado na imagem de produção;
     - valores não sensíveis (`DEBUG`, `ALLOWED_HOSTS`, `SQLITE_PATH`) estavam guardados como GitHub Secrets, o que quebraria os testes em PRs de forks.
   - **Solução**:
     - HTTPS configurável por ambiente com 6 novos testes;
     - `.env.*` no `.dockerignore`;
     - `image:` parametrizada por `DOCKERHUB_USERNAME`/`IMAGE_TAG` no Compose;
     - separação em `requirements-dev.txt`;
     - configuração não sensível versionada no workflow e `SECRET_KEY` efêmera por execução.
   - **Lição**: documentação de segurança precisa ser verificável no código ou em testes; um checklist que promete mais do que entrega é um risco por si só.

### 10.2 Decisões técnicas tomadas

| Tema | Decisão | Alternativa descartada | Justificativa |
|---|---|---|---|
| Base Docker | `python:3.13-slim` (multi-stage) | `python:3.13-alpine` / imagem completa | Menor superfície de ataque e tamanho reduzido sem os problemas de compilação `musl` do Alpine |
| Healthcheck no container | `urllib.request` (Python nativo) | Instalar `curl` / `wget` | Evita adicionar pacotes extras à imagem `slim` e valida diretamente `GET /health` |
| Lint e formatação | `Ruff` (`pyproject.toml`) | `flake8` + `black` + `isort` | Ferramenta única, extremamente rápida no CI e com regras Django (`DJ`) |
| Versionamento de imagem | Tag `github.sha` (imutável) | Tag `:latest` | Rastreabilidade exata do commit e rollback determinístico |
| Scan de segurança no CI | `Trivy` **antes** do `docker push` | Escanear apenas após publicar | Impede que imagens com vulnerabilidades `CRITICAL`/`HIGH` cheguem ao registry |
| Hardening da imagem final | `apt-get upgrade -y` + remoção de `pip`/`ensurepip` | Silenciar CVEs com `.trivyignore` | Elimina vulnerabilidades na causa raiz e reduz a superfície de ataque em runtime, sem exceções no Trivy |
| HTTPS no Django | Flags por ambiente (`SECURE_SSL_REDIRECT`, HSTS, `USE_X_FORWARDED_PROTO`) | Valores fixos no `settings.py` | O mesmo artefato roda em HTTP local e atrás do ALB com TLS em produção (12-Factor); `/health` isento para as sondas internas |
| Secrets no CI | Só sigilos em `secrets.*`; `SECRET_KEY` de teste efêmera | Guardar toda a configuração de teste como secret | Menos segredos para gerenciar e rotacionar, configuração auditável e testes funcionando em PRs de forks |
| Dependências | `requirements.txt` (runtime) + `requirements-dev.txt` (Ruff) | Arquivo único | Imagem menor, com menos pacotes para escanear e atualizar |
| Endpoint `/health` | 0 queries ao banco (`assertNumQueries(0)`) | Consultar banco no `/health` | Separa liveness da aplicação de indisponibilidade transitória de banco, evitando restart storms |

### 10.3 Melhorias futuras propostas

- **Infraestrutura como Código (IaC) com Terraform**: versionar VPC, subnets públicas/privadas, Security Groups, ALB, ECS Fargate, RDS PostgreSQL, Secrets Manager e roles IAM OIDC em módulos reutilizáveis por ambiente (`dev`, `staging`, `prod`).
- **Banco de dados gerenciado**: migrar de SQLite para PostgreSQL (Docker Compose local + Amazon RDS Multi-AZ em produção) com suporte a múltiplas réplicas concorrentes.
- **Monitoramento e alertas proativos**: dashboards no **Amazon CloudWatch** ou **Prometheus + Grafana** com alertas via **AWS SNS / Slack** para taxas de 5xx, latência, saturação de CPU/memória e falhas no pipeline.
- **Smoke test do container no CI**: subir brevemente a imagem construída no job `build` e validar `curl -f http://127.0.0.1:8000/health` antes do push.
- **Hardening de supply-chain**: fixar Actions por commit SHA completo e habilitar **Dependabot / Renovate** para atualizações automáticas de pacotes Python, imagem base e Actions.
- **Continuous Deployment (CD) com OIDC**: adicionar job de deploy automatizado para staging/produção na AWS usando Federação OIDC do GitHub Actions (zero credenciais estáticas).

---

## 11. Uso de IA e Refatoração

Em conformidade com a política de uso transparente e auditável de IA deste desafio:

- **Onde a IA foi utilizada**: ferramentas de IA (assistentes de código LLM) foram usadas como apoio para acelerar o boilerplate inicial do MVP Django/DRF e testes, discutir boas práticas de containerização (`Dockerfile`, `entrypoint.sh`, `docker-compose.yml`), estruturar o workflow do GitHub Actions (`ci.yml`) e revisar a organização desta documentação.
- **Falhas e limitações encontradas — e como foram refatoradas**:
  - *Configuração e segurança*: sugestões iniciais não garantiam falha explícita na ausência de `SECRET_KEY` ou tendiam a sobrescrever variáveis de ambiente com o `.env`. O código foi refatorado para `DEBUG=False` por padrão, `os.environ.setdefault()` no carregamento do `.env` e cobertura por testes automatizados em [`config/tests/test_settings.py`](config/tests/test_settings.py).
  - *Containerização*: templates genéricos sugeriam `curl` no `HEALTHCHECK` ou omitiam ownership prévio do diretório de dados para o usuário não-root. Refatoramos para usar Python nativo (`urllib.request`), criar `/app/data` com `chown appuser:appuser` antes de `USER appuser` e usar `ENTRYPOINT` em forma exec com `exec gunicorn`.
  - *CI/CD*: fluxos iniciais costumavam publicar tag `:latest` e omitir escopo restrito do `GITHUB_TOKEN`. Refatoramos para `permissions: contents: read`, `Gitleaks` com `fetch-depth: 0`, `pip-audit`, `Trivy` bloqueando `CRITICAL`/`HIGH` antes do push e publicação somente na `main` com tag imutável (`github.sha`).
- **Revisão assistida por IA**: na reta final, a IA foi usada como revisora do repositório contra os critérios do desafio. Ela encontrou trechos em que este README descrevia controles não implementados (ver [10.1, item 6](#101-erros-encontrados-e-soluções-aplicadas)). Cada achado foi conferido no código antes de ser corrigido, com testes automatizados, `ruff` e a suíte completa executados antes do commit.
- **Privacidade e LGPD**: nenhum dado pessoal real, secret, token ou credencial foi compartilhado em prompts; todos os exemplos e testes utilizam dados fictícios e placeholders.
- [`AGENTS.md`](AGENTS.md) — Convenções arquiteturais, stack e regras do MVP.
