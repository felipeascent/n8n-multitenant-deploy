#!/usr/bin/env python3
"""
BotÃ£o de emergÃªncia: restaura um snapshot de backup para o(s) n8n.

Uso:
  python rollback.py --last                 # restaura o backup mais recente
  python rollback.py 2026-06-03_1430        # restaura um snapshot especÃ­fico
  python rollback.py --last --so pharmacy-example  # sÃ³ uma farmÃ¡cia
"""
import json
import os
import sys
import glob
import requests
import yaml

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FARMACIAS = os.path.join(ROOT, "farmacias")
BACKUPS = os.path.join(ROOT, "backups")
ALLOWED = ("name", "nodes", "connections", "settings")
SETTINGS_OK = ("saveExecutionProgress", "saveManualExecutions", "saveDataErrorExecution",
               "saveDataSuccessExecution", "executionTimeout", "errorWorkflow",
               "timezone", "executionOrder")


def limpa_settings(s):
    s = s or {}
    return {k: v for k, v in s.items() if k in SETTINGS_OK}


def headers(key):
    return {"X-N8N-API-KEY": key, "Content-Type": "application/json"}


def get_api_key(cfg):
    env_name = cfg.get("api_key_env")
    key = os.environ.get(env_name) if env_name else cfg.get("api_key")
    if not key:
        raise SystemExit(f"âŒ API key ausente para {cfg['nome']}")
    return key


def carrega_farmacias():
    out = {}
    for p in glob.glob(os.path.join(FARMACIAS, "*.yaml")):
        c = yaml.safe_load(open(p, encoding="utf-8"))
        out[c["slug"]] = c
    return out


def envia(url, key, wf_id, flow):
    payload = {k: flow[k] for k in ALLOWED if k in flow}
    payload["settings"] = limpa_settings(payload.get("settings"))
    r = requests.put(f"{url}/api/v1/workflows/{wf_id}", headers=headers(key), json=payload, timeout=60)
    if not r.ok:
        raise RuntimeError(f"{r.status_code}: {r.text[:500]}")


def main():
    args = sys.argv[1:]
    so = None
    if "--so" in args:
        so = args[args.index("--so") + 1]

    snaps = sorted(glob.glob(os.path.join(BACKUPS, "*")))
    if "--last" in args:
        snap = snaps[-1] if snaps else None
    else:
        pos = [a for a in args if not a.startswith("--") and a != so]
        snap = os.path.join(BACKUPS, pos[0]) if pos else None

    if not snap or not os.path.isdir(snap):
        raise SystemExit("âŒ snapshot nÃ£o encontrado. Use --last ou um timestamp vÃ¡lido (veja backups/).")

    print(f"â†©ï¸  Restaurando snapshot: {os.path.basename(snap)}\n")
    farmacias = carrega_farmacias()

    for farm_dir in sorted(glob.glob(os.path.join(snap, "*"))):
        slug = os.path.basename(farm_dir)
        if so and slug != so:
            continue
        cfg = farmacias.get(slug)
        if not cfg:
            print(f"âš ï¸  config nÃ£o encontrada para slug '{slug}'")
            continue
        key = get_api_key(cfg)
        print(f"ðŸ¥ {cfg['nome']}")
        for flow_file in sorted(glob.glob(os.path.join(farm_dir, "*.json"))):
            nome = os.path.splitext(os.path.basename(flow_file))[0]
            wf_id = (cfg.get("workflows") or {}).get(nome)
            if not wf_id:
                print(f"   âš ï¸  sem workflow id p/ {nome}")
                continue
            flow = json.load(open(flow_file, encoding="utf-8"))
            try:
                envia(cfg["n8n_url"], key, wf_id, flow)
                print(f"   â†©ï¸  {nome:<28} restaurado")
            except Exception as e:
                print(f"   âŒ {nome}: {e}")


if __name__ == "__main__":
    main()
