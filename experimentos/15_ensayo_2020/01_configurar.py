"""Etapa 15, paso 2: el workflow.json del runtime, copia de config/e2e_trial.json.

La configuración de origen es la clave "config" de parametros.json (config/e2e_trial.json).
El pipeline resuelve las rutas de la configuración relativas al workflow.json
(workflow.py, load_workflow). Como la copia vive en el runtime y no en config/, todas
las rutas se escriben absolutas: plan, release (el instalado en el runtime; si parametros.json
trae otro para esa estrategia, ese), esquema,
política, economía, Quarto y rangos de la guardia. Nada más cambia. Al final se valida
con el mismo cargador que usa `procesar`.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/15_ensayo_2020/01_configurar.py --root runs/ensayo_2020
"""
import argparse
import json
from pathlib import Path

from comun_ensayo import escribir_json, parametros


def configurar(root, origen, releases=()):
    root = Path(root).resolve()
    cfg = json.loads(Path(origen).read_text(encoding='utf-8'))
    base = Path(origen).resolve().parent
    absoluta = lambda valor: str((base / valor).resolve())
    for clave in ('policy', 'schema', 'economics'):
        cfg[clave] = absoluta(cfg[clave])
    for s in cfg['strategies']:
        s['plan'] = absoluta(s['plan'])
        # El release instalado en el runtime: el de parametros.json para esa estrategia (por ejemplo, el MAIN
        # rearmado, con nombre propio) o, si no figura, el mismo nombre que en la configuración de origen.
        propio = next((r['release'] for r in releases if r['estrategia'] == s['id']), None)
        s['release'] = str(root / 'artifacts/models/releases' / Path(propio or s['release']).name)
    if cfg.get('presentation'):
        for clave in ('builder', 'template'):
            cfg['presentation'][clave] = absoluta(cfg['presentation'][clave])
    if cfg.get('guard'):
        cfg['guard']['ranges'] = absoluta(cfg['guard']['ranges'])
    if cfg.get('imputation'):
        cfg['imputation']['artifact'] = absoluta(cfg['imputation']['artifact'])
    destino = root / 'workflow.json'
    escribir_json(destino, cfg)
    return destino, cfg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--parametros', type=Path, help='Otro parametros.json (su clave "config" es la configuración de origen)')
    ap.add_argument('--sin-releases', action='store_true', help='No exigir los releases instalados (para probar)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    destino, cfg = configurar(a.root, p['config'], p['releases'])
    from churn_pipeline.workflow import load_workflow
    efectiva = load_workflow(destino)
    faltan = [s['release'] for s in efectiva['strategies'] if not (Path(s['release']) / 'manifest.json').is_file()]
    if faltan and not a.sin_releases:
        raise SystemExit(f'Releases sin instalar en el runtime: {faltan}')
    print(f'{destino}')
    print(f'  oficial {efectiva["official_strategy"]}; estrategias '
          + ', '.join(f'{s["id"]} ({Path(s["release"]).name}{", comparación" if s["comparison_only"] else ""})'
                      for s in efectiva['strategies']))
    r = efectiva.get('refresh')
    print(f'  reentrenamiento: {r["window_months"]} meses, {r["seeds"]} semillas, tope {r["max_seconds"]} s' if r
          else '  reentrenamiento: no')
    print(f'  guardia: {"sí" if efectiva.get("guard") else "no"}; Quarto: '
          f'{"sí" if efectiva.get("presentation") else "no"}; paralelo {efectiva["parallel"]}, '
          f'{efectiva["worker_threads"]} hilos por modelo; tope {efectiva["timeout_seconds"]} s; '
          f'primer mes de producción {efectiva["first_production_month"]}')


if __name__ == '__main__':
    main()
