#!/usr/bin/env python3
"""
Baixa TODOS os workflows de um n8n de uma vez para pull/<slug>/.
TambÃ©m imprime o mapa  nome-template -> id  pronto pra colar no .yaml.

Uso:
  python pull.py pharmacy-example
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
FARMACIAS = os.path.join(ROOT, "farmacias")
PULL = os.path.join(ROOT, "pull")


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


def slugify(nome):
    s = nome.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[\s_]+", "-", s)
    return s[:60] or "sem-nome"


def listar_todos(url, key):
    """Lista todos os workflows (com paginaÃ§Ã£o por cursor)."""
    out = []
    cursor = None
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
        raise SystemExit("Uso: python pull.py <slug>")

    slug = sys.argv[1]
    cfg = carrega_cfg(slug)
    key = get_api_key(cfg)
    destino = os.path.join(PULL, slug)
    os.makedirs(destino, exist_ok=True)

    flows = listar_todos(cfg["n8n_url"], key)
    print(f">> {len(flows)} workflows em {cfg['nome']}\n")

    mapa = []
    nomes_usados = {}
    for wf in flows:
        nome = wf.get("name", "sem-nome")
        wid = wf.get("id")
        base = slugify(nome)
        # evita sobrescrever se dois fluxos viram o mesmo slug
        if base in nomes_usados:
            nomes_usados[base] += 1
            base = f"{base}-{nomes_usados[base]}"
        else:
            nomes_usados[base] = 0
        with open(os.path.join(destino, f"{base}.json"), "w", encoding="utf-8") as f:
            json.dump(wf, f, ensure_ascii=False, indent=2)
        ativo = "[on]" if wf.get("active") else "[off]"
        print(f"   {ativo} {nome:<45} id={wid}")
        mapa.append((base, wid, nome))

    print(f"\nSalvos em pull/{slug}/")
    print("\nMapa pronto p/ o .yaml (cole em 'workflows:'):")
    for base, wid, nome in mapa:
        print(f'  {base}: "{wid}"   # {nome}')


if __name__ == "__main__":
    main()
