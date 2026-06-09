# 📖 Step-by-step Manual — n8n Multi-Tenant Deploy

A practical guide to using the propagation system. Keep it handy.

---

## 🧠 Concepts in 30 seconds

- **Source of truth:** flows live in `flows/` (templates with placeholders).
- **Each tenant** has a `farmacias/<name>.yaml` with its URL, credential IDs, and workflow map.
- The script runs **on your machine** and talks to each n8n **over the internet** (URL + API key).
- **API keys live in `.env`** (never committed).

---

## ✅ Does the flow come back running?

| Situation | Result |
|---|---|
| Update a flow that **existed and was active** | Pushed and **stays running** (auto re-activation) |
| Create a **new** flow (first time) | Pushed **inactive** → activate it once by hand in n8n |
| Update a flow that **was inactive** | Stays inactive (won't turn itself on) |

---

## 🛠️ SETUP (first time only)

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` with one API key per tenant:

```
N8N_KEY_PHARMACY_EXAMPLE=key_for_this_tenant
```

> Get the API key in each n8n: Settings → n8n API → Create API Key.

---

## 🔄 DAY TO DAY — I updated a flow and want to propagate it

You edited/tested a flow in the reference instance. Now:

```bash
# 1. Pull from reference + turn it into a template (real IDs → placeholders)
python atualizar.py <slug>

# 2. Save to Git
git add .
git commit -m "update flow X"
git push

# 3. Propagate to ALL tenants
python deploy.py
```

Done. Every tenant gets the new version with its own credentials, and active
flows keep running.

> **Just one tenant?** `python deploy.py --so <slug>`

---

## ➕ ADD a new tenant

```bash
# 1. Create its yaml (copy the example as a base)
cp farmacias/pharmacy-example.yaml farmacias/new-tenant.yaml
```

Fill in: `nome`, `slug`, `n8n_url`, `api_key_env` (and add that key to `.env`).
Leave the `workflows` IDs as `""` — the first deploy CREATES them and returns the IDs.

```bash
# 2. Deploy
python deploy.py --so new-tenant
```

Paste the returned IDs back into the yaml. New flows come in inactive → activate
the ones you need.

---

## 🚨 SOMETHING BROKE — emergency button (rollback)

Every `deploy.py` run saves a **backup** of the previous state in `backups/`.

```bash
# Roll back to the state before the last deploy (all tenants)
python rollback.py --last

# Roll back one tenant only
python rollback.py --last --so <slug>

# Roll back to a specific point (see folders in backups/)
python rollback.py 2026-06-03_2035
```

---

## ⚠️ Care when touching a tenant that's already live

1. **Test on 1 flow first** before mass-propagating (use `--only <flow>`).
2. **Deploy replaces the whole flow** — a manual tweak made directly in that
   instance will be lost. The source of truth is `flows/`.
3. **Credentials** — the tenant must already have the credentials the flow uses,
   otherwise it deploys with a broken credential reference.
4. If you see `[!!] ... FAILED to re-activate` → **activate it by hand** in that
   tenant's n8n.

---

## 📋 Quick command sheet

| I want to… | Command |
|---|---|
| Pull everything from an n8n | `python pull.py <slug>` |
| Update templates (pull + templatize) | `python atualizar.py <slug>` |
| Propagate to all | `python deploy.py` |
| Propagate to one | `python deploy.py --so <slug>` |
| Rollback last deploy | `python rollback.py --last` |
| Save to GitHub | `git add . && git commit -m "..." && git push` |
