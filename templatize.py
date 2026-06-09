#!/usr/bin/env python3
"""
Converte um fluxo EXPORTADO do n8n em TEMPLATE reutilizÃ¡vel:
- troca os IDs reais de credencial pelos placeholders (reverso do 'replacements')
- remove campos especÃ­ficos da instÃ¢ncia (id, versionId, meta, pinData, active, tags)

Uso:
  python templatize.py <export.json> <slug> [nome-template]

Ex:
  python templatize.py "Aguarda Orcamento.json" pharmacy-example aguarda-orcamento
"""
import json
import os
import sys
import glob
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
FLOWS = os.path.join(ROOT, "flows")
FARMACIAS = os.path.join(ROOT, "farmacias")
REMOVER = ("id", "versionId", "meta", "pinData", "active", "tags")


def carrega_cfg(slug):
    for p in glob.glob(os.path.join(FARMACIAS, "*.yaml")):
        c = yaml.safe_load(open(p, encoding="utf-8"))
        if c.get("slug") == slug:
            return c
    raise SystemExit(f"âŒ farmÃ¡cia '{slug}' nÃ£o encontrada em farmacias/")


def main():
    if len(sys.argv) < 3:
        raise SystemExit("Uso: python templatize.py <export.json> <slug> [nome-template]")

    export = sys.argv[1]
    slug = sys.argv[2]
    nome = sys.argv[3] if len(sys.argv) > 3 else os.path.splitext(os.path.basename(export))[0]

    cfg = carrega_cfg(slug)
    raw = open(export, encoding="utf-8").read()

    # troca cada ID real pelo placeholder (do mais longo p/ o mais curto, evita colisÃ£o)
    repl = sorted((cfg.get("replacements") or {}).items(), key=lambda kv: -len(str(kv[1])))
    for placeholder, real in repl:
        raw = raw.replace(str(real), placeholder)

    data = json.loads(raw)
    for campo in REMOVER:
        data.pop(campo, None)

    os.makedirs(FLOWS, exist_ok=True)
    out = os.path.join(FLOWS, f"{nome}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # avisa se sobrou algum ID real nÃ£o mapeado (heurÃ­stica simples)
    print(f"âœ… template gerado: flows/{nome}.json")
    for placeholder, real in repl:
        if str(real) in json.dumps(data):
            print(f"   âš ï¸  ainda hÃ¡ ocorrÃªncia de {real} â€” confira o replacements do yaml")


if __name__ == "__main__":
    main()
