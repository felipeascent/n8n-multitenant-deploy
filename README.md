# n8n Multi-Tenant Deploy

A small CLI that turns a folder of **n8n workflow templates** into a single
source of truth and propagates updates across **many isolated n8n instances**
(one per client/tenant) — with **automatic backup and one-command rollback**.

I built this to operate a multi-tenant SaaS where each client runs its own
isolated n8n + PostgreSQL + Redis stack. The workflows are identical across
tenants; only credentials and per-tenant config differ. Editing a flow by hand
in every instance didn't scale — so I made it a deploy pipeline.

---

## The problem

```
Before:                              After:
edit flow in instance A              python atualizar.py <tenant>
export JSON                          python deploy.py
open instance B                      → every tenant updated, active
import JSON                            flows stay running, backup taken
swap credentials by hand
repeat for every tenant…
```

---

## How it works

- **Templates as source of truth** — flows live in `flows/` with **placeholders**
  instead of real credential IDs (e.g. `SUBSTITUIR_ID_POSTGRES_MAQUINA`).
- **Per-tenant config** — each client has a `farmacias/<tenant>.yaml` with its
  n8n URL, the env var holding its API key, a `replacements` map (placeholder →
  real credential ID for that instance), and a `workflows` map (template name →
  workflow ID in that instance).
- **Secrets stay out of Git** — API keys live only in `.env`; real tenant YAMLs
  are gitignored. The repo ships an **example** tenant with fictional IDs.
- **Backup before every mutation** — `deploy.py` downloads the current state of
  each workflow into `backups/<timestamp>/` before overwriting it.
- **Active flows stay active** — the script records whether a workflow was active
  and re-activates it after the update.
- **First-time create** — if a workflow has no ID yet, it's created and the new
  ID is printed for you to paste back into the tenant YAML.

This is essentially **GitOps + parameterized configuration + rollback** applied
to n8n through its public API.

---

## Commands

| Action | Command |
|---|---|
| Deploy to all tenants | `python deploy.py` |
| Deploy to one tenant | `python deploy.py --so <slug>` |
| Deploy only some flows | `python deploy.py --only receptor,roteador` |
| Templatize an export (real IDs → placeholders) | `python templatize.py export.json <slug> <template-name>` |
| Pull everything from an instance | `python pull.py <slug>` |
| Rollback the last deploy | `python rollback.py --last` |
| Rollback to a specific point | `python rollback.py 2026-06-03_1430` |
| Rollback one tenant only | `python rollback.py --last --so <slug>` |

See [MANUAL.md](MANUAL.md) for the full day-to-day workflow.

---

## Project structure

```
n8n-deploy/
├── flows/              # workflow templates (identical for all tenants), with placeholders
├── farmacias/          # per-tenant config (.yaml) — only the example is tracked
├── backups/            # automatic snapshots before each deploy (gitignored)
├── deploy.py           # backup current state + push new version to every tenant
├── rollback.py         # restore a snapshot (emergency button)
├── templatize.py       # export from n8n → swap real IDs for placeholders
├── atualizar.py        # pull from a reference instance + re-templatize
├── pull.py             # download all workflows from an instance
├── .env                # API keys (gitignored)
└── requirements.txt
```

---

## Design decisions worth noting

- **The n8n API only accepts `name`, `nodes`, `connections`, `settings` on
  PUT/POST** — the script filters the payload automatically so exports with extra
  fields don't get rejected.
- **Backups are the real, instance-specific version** (pulled straight from the
  tenant's n8n), so a rollback is byte-for-byte — it never passes back through
  placeholder substitution.
- **Placeholder substitution is longest-first** to avoid prefix collisions
  (e.g. `SUBSTITUIR_X_ORCAMENTOS` is replaced before `SUBSTITUIR_X`).

---

## Stack

Python · n8n REST API · PyYAML · Requests · python-dotenv

---

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then fill in the API keys
```

> The example tenant (`farmacias/pharmacy-example.yaml`) uses fictional IDs.
> Copy it to create a real tenant; real tenant files are gitignored.
