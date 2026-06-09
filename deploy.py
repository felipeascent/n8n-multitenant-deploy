#!/usr/bin/env python3
"""
Deploy de fluxos n8n para mÃºltiplas farmÃ¡cias.
Antes de atualizar, baixa o estado ATUAL de cada fluxo (backup automÃ¡tico).

Uso:
  python deploy.py                 # todas as farmÃ¡cias
  python deploy.py --so pharmacy-example  # sÃ³ uma farmÃ¡cia (pelo slug)
"""
import json
import os
import sys
import glob
import datetime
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
BACKUPS = os.path.join(ROOT, "backups")
ALLOWED = ("name", "nodes", "connections", "settings")
# A API do n8n sÃ³ aceita estas chaves dentro de 'settings'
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
        raise SystemExit(f"âŒ API key ausente para {cfg['nome']} (defina {env_name} no .env)")
    return key


def substitui(raw, repl):
    # ordena do placeholder MAIS LONGO para o mais curto, pra evitar colisao de prefixo
    # (ex: SUBSTITUIR_X_ORCAMENTOS deve ser trocado antes de SUBSTITUIR_X)
    for placeholder, real in sorted((repl or {}).items(), key=lambda kv: -len(kv[0])):
        raw = raw.replace(placeholder, str(real))
    return json.loads(raw)


def baixa_atual(url, key, wf_id):
    try:
        r = requests.get(f"{url}/api/v1/workflows/{wf_id}", headers=headers(key), timeout=30)
        if r.status_code == 200:
            return r.json()
    except requests.RequestException:
        pass
    return None


def envia(url, key, wf_id, flow):
    payload = {k: flow[k] for k in ALLOWED if k in flow}
    payload["settings"] = limpa_settings(payload.get("settings"))
    if wf_id:
        r = requests.put(f"{url}/api/v1/workflows/{wf_id}", headers=headers(key), json=payload, timeout=60)
    else:
        r = requests.post(f"{url}/api/v1/workflows", headers=headers(key), json=payload, timeout=60)
    if not r.ok:
        raise RuntimeError(f"{r.status_code}: {r.text[:500]}")
    return r.json()


def ativar(url, key, wf_id):
    """Reativa um workflow. Retorna True se deu certo."""
    try:
        r = requests.post(f"{url}/api/v1/workflows/{wf_id}/activate", headers=headers(key), timeout=60)
        return r.ok
    except requests.RequestException:
        return False


def main():
    so = None
    if "--so" in sys.argv:
        so = sys.argv[sys.argv.index("--so") + 1]

    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))

    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    novos_ids = []

    for cfg_path in sorted(glob.glob(os.path.join(FARMACIAS, "*.yaml"))):
        cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
        if so and cfg.get("slug") != so:
            continue

        key = get_api_key(cfg)
        bdir = os.path.join(BACKUPS, stamp, cfg["slug"])
        os.makedirs(bdir, exist_ok=True)

        print(f"\n=== {cfg['nome']}  ({cfg['n8n_url']}) ===")
        for nome_fluxo, wf_id in (cfg.get("workflows") or {}).items():
            if only and nome_fluxo not in only:
                continue
            tpl = os.path.join(FLOWS, f"{nome_fluxo}.json")
            if not os.path.exists(tpl):
                print(f"   [!] template nao encontrado: {nome_fluxo}.json")
                continue

            # backup do estado atual (e lÃª se estava ativo)
            era_ativo = False
            if wf_id:
                atual = baixa_atual(cfg["n8n_url"], key, wf_id)
                if atual:
                    era_ativo = bool(atual.get("active"))
                    with open(os.path.join(bdir, f"{nome_fluxo}.json"), "w", encoding="utf-8") as f:
                        json.dump(atual, f, ensure_ascii=False, indent=2)

            # substitui placeholders e envia
            raw = open(tpl, encoding="utf-8").read()
            try:
                flow = substitui(raw, cfg.get("replacements"))
                res = envia(cfg["n8n_url"], key, wf_id, flow)
            except Exception as e:
                print(f"   [ERRO] {nome_fluxo}: {e}")
                continue

            if wf_id:
                # se estava ativo, reativa (o update pode ter desativado)
                if era_ativo:
                    if ativar(cfg["n8n_url"], key, wf_id):
                        print(f"   [ok] {nome_fluxo:<28} atualizado + reativado")
                    else:
                        print(f"   [!!] {nome_fluxo:<28} atualizado mas FALHOU ao reativar - ative na mao!")
                else:
                    print(f"   [ok] {nome_fluxo:<28} atualizado (estava inativo)")
            else:
                novo = res.get("id")
                print(f"   [NOVO] {nome_fluxo:<28} CRIADO  (id={novo})")
                novos_ids.append((cfg["slug"], nome_fluxo, novo))

    print(f"\nBackup salvo em backups/{stamp}/")
    if novos_ids:
        print("\n[!] Fluxos CRIADOS - cole esses IDs no .yaml da farmacia:")
        for slug, nome, _id in novos_ids:
            print(f"   {slug}: {nome}: \"{_id}\"")


if __name__ == "__main__":
    main()
