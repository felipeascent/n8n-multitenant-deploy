#!/usr/bin/env python3
"""
Atualiza os TEMPLATES a partir de um n8n de referÃªncia, num comando sÃ³:
  baixa os fluxos + troca os IDs de credencial por placeholders.

SÃ³ processa os fluxos que estÃ£o no 'workflows:' do .yaml (os gerenciados).
Os outros (leftover, rascunhos) sÃ£o ignorados.

Uso:
  python atualizar.py pharmacy-example

Depois Ã© sÃ³ revisar, dar  git commit  e  python deploy.py.
"""
import json
import os
import sys
import glob
import re
import requests
import yaml

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FLOWS = os.path.join(ROOT, "flows")
FARMACIAS = os.path.join(ROOT, "farmacias")
REMOVER = ("id", "versionId", "meta", "pinData", "active", "tags")


def headers(key):
    return {"X-N8N-API-KEY": key, "Content-Type": "application/json"}


def get_api_key(cfg):
    env_name = cfg.get("api_key_env")
    key = os.environ.get(env_name) if env_name else cfg.get("api_key")
    if not key:
        raise SystemExit(f"âŒ API key ausente para {cfg['nome']} (defina {env_name} no .env)")
    return key


def carrega_cfg(slug):
    for p in glob.glob(os.path.join(FARMACIAS, "*.yaml")):
        c = yaml.safe_load(open(p, encoding="utf-8"))
        if c.get("slug") == slug:
            return c
    raise SystemExit(f"âŒ farmÃ¡cia '{slug}' nÃ£o encontrada em farmacias/")


def listar_todos(url, key):
    out, cursor = [], None
    while True:
        params = {"limit": 250}
        if cursor:
            params["cursor"] = cursor
        r = requests.get(f"{url}/api/v1/workflows", headers=headers(key), params=params, timeout=60)
        r.raise_for_status()
        data = r.json()
        out.extend(data.get("data", []))
        cursor = data.get("nextCursor")
        if not cursor:
            break
    return out


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Uso: python atualizar.py <slug>   (ex: python atualizar.py pharmacy-example)")

    slug = sys.argv[1]
    cfg = carrega_cfg(slug)
    key = get_api_key(cfg)
    repl = sorted((cfg.get("replacements") or {}).items(), key=lambda kv: -len(str(kv[1])))
    reais = {str(r) for _, r in repl}

    # id do workflow -> nome do template
    id2name = {v: k for k, v in (cfg.get("workflows") or {}).items() if v}

    flows = listar_todos(cfg["n8n_url"], key)
    print(f"ðŸ“¥ {len(flows)} workflows em {cfg['nome']}\n")

    os.makedirs(FLOWS, exist_ok=True)
    gerados, ignorados, alertas = [], [], []

    for wf in flows:
        wid = wf.get("id")
        nome_tpl = id2name.get(wid)
        if not nome_tpl:
            ignorados.append(wf.get("name", wid))
            continue

        raw = json.dumps(wf, ensure_ascii=False)
        for placeholder, real in repl:
            raw = raw.replace(str(real), placeholder)
        data = json.loads(raw)
        for campo in REMOVER:
            data.pop(campo, None)

        with open(os.path.join(FLOWS, f"{nome_tpl}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # alerta se sobrou credencial real (id de 16 chars que nÃ£o Ã© placeholder)
        txt = json.dumps(data)
        for m in re.finditer(r'"id":\s*"([A-Za-z0-9]{16})"', txt):
            if m.group(1) in reais:
                alertas.append((nome_tpl, m.group(1)))

        gerados.append(nome_tpl)
        print(f"[ok] {nome_tpl}")

    print(f"\n{len(gerados)} templates atualizados em flows/")
    if ignorados:
        print(f"\n{len(ignorados)} fluxos IGNORADOS (nÃ£o estÃ£o no workflows: do yaml):")
        for n in ignorados:
            print(f"   - {n}")
    if alertas:
        print("\n[!] sobrou credencial real em:")
        for nome, cid in alertas:
            print(f"   {nome}: {cid}")
    print("\nPrÃ³ximo:  git add . && git commit -m \"...\"  e  python deploy.py")


if __name__ == "__main__":
    main()
