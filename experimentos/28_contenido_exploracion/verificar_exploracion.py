"""Control del contenido de la exploración (config/exploracion.json).

Para cada número del archivo abre su fuente (un JSON de resultados de experimentos/),
sigue la clave, redondea y compara. También controla los campos obligatorios, los
valores permitidos y el orden (por problema y, dentro de cada problema, por etapa).

Uso, desde la raíz del repo:
    python experimentos/28_contenido_exploracion/verificar_exploracion.py

Sale con código 0 si todo coincide. Una fuente que vive en otro branch (campo "rama")
se lee con `git show`; si ese branch no está en el clon, el número se informa como
"sin verificar" y no cuenta como error.
"""
import argparse
import ast
import json
import operator
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ARCHIVO = Path('config/exploracion.json')

CAMPOS_IDEA = ('etapa', 'titulo', 'problema', 'tipo', 'como_se_midio', 'contra', 'diferencia_M', 'ic95_M',
               'roto_M', 'limpio_M', 'otras_medidas', 'veredicto', 'decision', 'resumen', 'detalle', 'fuentes')
CAMPOS_ESTRATEGIA = ('id', 'rol', 'nombre', 'resumen', 'detalle', 'etapas')
TIPOS = {'estrategia', 'herramienta', 'medicion'}
DECISIONES = {'mergeada', 'alternativa', 'cerrada', 'herramienta', 'medicion'}
CAMPOS_M = ('diferencia_M', 'roto_M', 'limpio_M')
OPERADORES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def seguir(datos, clave):
    """Sigue una clave con puntos; los números entran en listas."""
    for parte in clave.split('.'):
        if isinstance(datos, list):
            datos = datos[int(parte)]
        else:
            datos = datos[parte]
    return datos


def evaluar(formula, valores):
    """Aritmética simple (+ − × ÷, números y nombres); nada más."""
    def nodo(n):
        if isinstance(n, ast.Expression):
            return nodo(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in OPERADORES:
            return OPERADORES[type(n.op)](nodo(n.left), nodo(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -nodo(n.operand)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name) and n.id in valores:
            return valores[n.id]
        raise ValueError(f'fórmula no permitida: {formula}')
    return nodo(ast.parse(formula, mode='eval'))


def leer_fuente(raiz, fuente, cache):
    archivo, rama = fuente['archivo'], fuente.get('rama')
    if (archivo, rama) not in cache:
        if rama is None:
            cache[(archivo, rama)] = json.loads((raiz / archivo).read_text(encoding='utf-8'))
        else:
            texto = None
            for ref in (rama, 'origin/' + rama):
                try:
                    r = subprocess.run(['git', '-C', str(raiz), 'show', f'{ref}:{archivo}'],
                                       capture_output=True, text=True, encoding='utf-8')
                except FileNotFoundError:
                    break
                if r.returncode == 0:
                    texto = r.stdout
                    break
            cache[(archivo, rama)] = None if texto is None else json.loads(texto)
    return cache[(archivo, rama)]


def numeros_de(idea):
    """Todos los números de la idea, con el campo de donde salen y sus decimales."""
    salida = {}
    for campo in CAMPOS_M:
        if idea[campo] is not None:
            salida[campo] = (idea[campo], 2)
    if idea['ic95_M'] is not None:
        for i, v in enumerate(idea['ic95_M']):
            salida[f'ic95_M.{i}'] = (v, 2)
    for i, m in enumerate(idea['otras_medidas']):
        salida[f'otras_medidas.{i}.valor'] = (m['valor'], m['decimales'])
    return salida


def verificar(raiz=RAIZ, archivo=None):
    raiz = Path(raiz)
    datos = json.loads((Path(archivo) if archivo else raiz / ARCHIVO).read_text(encoding='utf-8'))
    errores, sin_verificar, verificados, cache = [], [], 0, {}

    problemas = {p['id']: p['orden'] for p in datos['problemas']}
    for campo in ('glosario', 'problemas', 'estrategias', 'ideas'):
        if not datos.get(campo):
            errores.append(f'falta {campo}')

    etapas = [i['etapa'] for i in datos['ideas']]
    if len(set(etapas)) != len(etapas):
        errores.append('hay etapas repetidas')
    orden = [(problemas.get(i['problema'], 99), i['etapa']) for i in datos['ideas']]
    if orden != sorted(orden):
        errores.append('las ideas no están ordenadas por problema y por etapa')

    for e in datos['estrategias']:
        faltan = [c for c in CAMPOS_ESTRATEGIA if c not in e]
        if faltan:
            errores.append(f"estrategia {e.get('id')}: faltan {faltan}")
        for etapa in e.get('etapas', []):
            if etapa not in etapas:
                errores.append(f"estrategia {e.get('id')}: la etapa {etapa} no está en ideas")

    for idea in datos['ideas']:
        nombre = f"etapa {idea.get('etapa')}"
        faltan = [c for c in CAMPOS_IDEA if c not in idea]
        if faltan:
            errores.append(f'{nombre}: faltan {faltan}')
            continue
        if idea['problema'] not in problemas:
            errores.append(f"{nombre}: problema desconocido {idea['problema']}")
        if idea['tipo'] not in TIPOS:
            errores.append(f"{nombre}: tipo inválido {idea['tipo']}")
        if idea['decision'] not in DECISIONES:
            errores.append(f"{nombre}: decisión inválida {idea['decision']}")
        if not idea['veredicto'] or not all(isinstance(v, str) and v for v in idea['veredicto']):
            errores.append(f'{nombre}: veredicto vacío')
        for texto in ('titulo', 'resumen', 'detalle', 'como_se_midio', 'contra'):
            if not isinstance(idea[texto], str) or not idea[texto].strip():
                errores.append(f'{nombre}: {texto} vacío')

        numeros = numeros_de(idea)
        fuentes = {f['campo']: f for f in idea['fuentes']}
        for campo in set(numeros) - set(fuentes):
            errores.append(f'{nombre}: {campo} no tiene fuente')
        for campo in set(fuentes) - set(numeros):
            errores.append(f'{nombre}: la fuente de {campo} no apunta a ningún número')

        for campo, (valor, decimales) in sorted(numeros.items()):
            fuente = fuentes.get(campo)
            if fuente is None:
                continue
            origen = leer_fuente(raiz, fuente, cache)
            if origen is None:
                sin_verificar.append(f"{nombre}: {campo} (branch {fuente['rama']} no disponible)")
                continue
            try:
                if 'formula' in fuente:
                    crudo = evaluar(fuente['formula'], {k: seguir(origen, c) for k, c in fuente['valores'].items()})
                else:
                    crudo = seguir(origen, fuente['clave'])
            except (KeyError, IndexError, ValueError, TypeError) as exc:
                errores.append(f'{nombre}: {campo}: no se pudo leer la fuente ({exc!r})')
                continue
            if round(float(crudo), decimales) != round(float(valor), decimales) or round(float(valor), decimales) != float(valor):
                errores.append(f'{nombre}: {campo} = {valor}, la fuente da {crudo} '
                               f"({fuente['archivo']} → {fuente.get('clave', fuente.get('formula'))})")
            else:
                verificados += 1

    return dict(ok=not errores, verificados=verificados, errores=errores, sin_verificar=sin_verificar)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--raiz', type=Path, default=RAIZ, help='raíz del repo (por defecto, la de este archivo)')
    p.add_argument('--archivo', type=Path, default=None, help='archivo a controlar (por defecto, config/exploracion.json)')
    a = p.parse_args()
    resultado = verificar(a.raiz, a.archivo)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    sys.exit(0 if resultado['ok'] else 1)
