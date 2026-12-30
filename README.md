# Lumen

<p align="center">
  <img src="web/public/brand/lumen-symbol.svg" alt="Lumen" height="96" />
</p>

Controle financeiro pessoal que lê as contas e cartões direto dos bancos pela
[Pluggy](https://pluggy.ai) (Open Finance), categoriza as transações sozinho e compara o mês
planejado com o que de fato aconteceu.

## Funcionalidades

- **Visão geral**: saldo, fluxo do mês, gastos por categoria, orçamento e contas a pagar.
- **Transações**: busca e filtros, edição em painel lateral, recategorização em lote e criação de
  regra a partir de uma transação.
- **Contas**: conexão de bancos pelo widget da Pluggy (ou pelo Meu Pluggy), sincronização por
  webhook e resync diário.
- **Categorização automática**: mapeamento das categorias da Pluggy, regras próprias e detecção de
  transferências entre contas (que ficam fora dos totais).
- **Planejamento**: receitas e despesas recorrentes, orçamento por categoria e conciliação automática do
  planejado com a transação real.
- **Relatórios**: evolução de receitas e despesas e comparativo entre meses, com exportação CSV.
- **Configurações**: perfil, senha e tema claro/escuro.

## Stack

| Parte | Tecnologia |
|---|---|
| API (`api/`) | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, APScheduler (worker) |
| Front (`web/`) | Vue 3, TypeScript, Vite, Tailwind, shadcn-vue, TanStack Query |
| Banco | PostgreSQL 16 |
| Produção | Railway (`.railway/railway.ts`): Caddy serve o front e repassa `/api` pela rede privada |

O login usa cookie `httpOnly` com `SameSite=Strict` e proteção CSRF por header. Os webhooks da
Pluggy entram numa fila no Postgres, e o worker processa a fila e faz o resync diário.

## Rodando localmente

Requisitos: Docker, Python 3.13 e pnpm.

```bash
cp api/.env.example api/.env   # preencha as credenciais da Pluggy, se for usar
make api-setup web-setup        # venv da API e dependências do front
make up                         # Postgres, API (porta 8000) e worker
make dev-user                   # conta de teste (credenciais em api/.env.example)
make dev-web                    # front em http://localhost:5173
```

Testes e lint (os testes da API usam o Postgres do `make up`):

```bash
make check
```

## Deploy no Railway

A infraestrutura fica descrita em [`.railway/railway.ts`](.railway/railway.ts): quatro serviços,
com os três de código ligados a este repositório na branch `main`. Cada push faz o deploy só dos
serviços cujos arquivos mudaram (`watchPatterns`).

| Serviço | Diretório | O que faz |
|---|---|---|
| `Postgres` | — | Banco gerenciado |
| `api` | `api/` | Roda as migrations no pre-deploy e sobe o uvicorn na porta 8000 |
| `worker` | `api/` | Fila de webhooks e resync diário |
| `web` | `web/` | Caddy com o build do front e o domínio público |

O nome do serviço `api` importa: o Caddy chega nele por `api.railway.internal:8000`
(dá pra trocar com `LUMEN_API_UPSTREAM` no `web`).

Mudou algo na infraestrutura? Edite o `railway.ts` e rode `railway config plan` pra revisar e
`railway config apply` pra aplicar.

### Variáveis

As variáveis não ficam no `railway.ts`, porque o repositório é público. Os valores ficam no
Railway e são definidos na `api`. O `worker` só referencia os da `api` (`${{api.LUMEN_SECRET_KEY}}`
etc.), então basta preencher uma vez. A `api` também precisa de `PORT=8000` pro healthcheck.

| Variável | Valor |
|---|---|
| `LUMEN_ENVIRONMENT` | `production` |
| `LUMEN_DATABASE_URL` | `postgresql+psycopg://${{Postgres.PGUSER}}:${{Postgres.PGPASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}` |
| `LUMEN_SECRET_KEY` | valor aleatório longo |
| `LUMEN_PLUGGY_CLIENT_ID` / `LUMEN_PLUGGY_CLIENT_SECRET` | dashboard.pluggy.ai → Applications |
| `LUMEN_PLUGGY_WEBHOOK_HEADER_SECRET` | valor aleatório |
| `LUMEN_PLUGGY_WEBHOOK_SIGNING_SECRET` | opcional, `whsec_…` do Dashboard → Webhooks |

Valores aleatórios: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
Trocar o `LUMEN_SECRET_KEY` desloga todo mundo.

### Depois do primeiro deploy

Com o [Railway CLI](https://docs.railway.com/guides/cli) linkado ao projeto (`railway link`):

```bash
# Cria o seu usuário (pede a senha no terminal)
railway ssh --service api -- python -m app.cli create-user --email voce@exemplo.com --name Voce

# Registra o webhook da Pluggy no domínio público (pode rodar de novo sem problema)
railway ssh --service api -- python -m app.cli register-webhook --public-url https://<dominio-do-web>
```

### Uso pessoal com o Meu Pluggy

A Pluggy cobra por conexão em produção. Pra uso pessoal dá pra conectar os bancos de graça no
[meu.pluggy.ai](https://meu.pluggy.ai), adicionar o conector MeuPluggy na sua aplicação do
Dashboard da Pluggy e colar o ID da conexão (itemId) na tela **Contas** do Lumen.

## Estrutura

```
api/     FastAPI: app/ (routers, services, models, pluggy/), alembic/, tests/
web/     Vue: src/ (views, components, api, stores), Caddyfile e Dockerfile de produção
infra/   docker-compose de desenvolvimento
.railway/ infraestrutura do Railway como código
```
