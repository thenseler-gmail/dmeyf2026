"""Prepare and optionally render a Quarto site from existing dashboard HTML.

Reads aggregate reports only. Does not modify the database or run models.
"""
import argparse,hashlib,json,re,shutil,subprocess,tempfile,time
from pathlib import Path

PAGES=('negocio','data_science')


def raw(html):
    return '\n```{=html}\n'+html+'\n```\n\n'


def card(title,html):
    return '::: {.card title="'+title+'"}\n'+raw(html)+':::\n\n'


def native_page(html,name):
    """Native Quarto rows/cards, same tested JS/data as standalone reports."""
    controls=re.search(r'<div class="controls">.*?</div>',html,re.S)[0]
    script=html.split('</main><script>',1)[1].rsplit('</script>',1)[0]
    # Older snapshots still contain the coarse score histogram renderer.
    script=re.sub(r"bars\('distribution',[^\n;]*\);",'',script)
    if name=='data_science':
        # Reuse alert helpers and model filters, with a technical-only renderer.
        script=script.replace('MODE="ds"','MODE="warnings"')
        start=script.index('function render(){')
        end=script.index('function updateLocation(',start)
        script=script[:start]+Path(__file__).with_name('quarto_maintenance.js').read_text(encoding='utf-8')+script[end:]
        script=script.replace('const issues=monthIssues(month,model).filter', 'const issues=selectedNodeIssues(month,model).filter')
    script=script.replace("'warnings.html?month='", "'data_science.html?month='")
    # Quarto moves sidebar controls after the cards in the rendered HTML.
    # Wait for the complete DOM and keep dashboard names out of global scope.
    script="document.addEventListener('DOMContentLoaded', () => {\n"+script+"\n}, {once: true});"
    titles=dict(negocio='Negocio',data_science='Mantenimiento')
    page='# '+titles[name]+'\n\n## Row\n\n'
    links=''.join('<a '+('aria-current="page" ' if name==key else '')+'href="'+key+'.html">'+label+'</a>' for key,label in [('negocio','Negocio'),('data_science','Mantenimiento')])
    page+=card('Filtros','<div class="filterbar"><nav class="report-nav" aria-label="Reportes">'+links+'</nav>'+controls+
        '<a class="alert-count" id="warningLink" href="data_science.html"><span>Warnings <strong id="warningCount"></strong></span><span>Errores <strong id="errorCount"></strong></span></a></div>')
    if name=='data_science':
        page+='## Row\n\n'
        page+=card('Pipeline mensual · DAG','<div class="dag-legend"><span class="dag-key-valid">Validado</span><span class="dag-key-warning">Warnings</span><span class="dag-key-error">Error</span><span>Verde claro: sin registro</span></div><div id="dag" class="dag" aria-label="DAG del pipeline"></div><p class="dag-help">Seleccioná un nodo para ver sus alertas. Una alerta compartida puede señalar varios nodos; no se suman los contadores del DAG.</p><details><summary>Alcance del estado</summary><p>El color representa controles persistidos, no una vista en vivo. Sin registro no significa éxito ni fallo. El fallo general WORKFLOW_FAILED se registra en 09 y no identifica por sí solo el nodo causante. Evaluación t+2 y publicación se muestran como etapas, sin inventar controles.</p></details>')
        page+='## Row\n\n'
        page+=card('Detalle de alertas','<div class="dag-selection"><strong id="dagSelection"></strong><button id="dagReset" type="button" hidden>Ver todos los nodos</button></div><div class="controls"><label>Severidad<select id="severity"><option value="all">Warnings y errores</option><option value="WARNING">WARNING</option><option value="ERROR">ERROR</option></select></label><label>Buscar código, nodo o feature<input id="issueSearch" type="search" placeholder="CONSTANT_COLUMN"></label></div><p id="issueCoverage"></p><div class="tablewrap" id="warningDetails"></div>')
        page+='## Row\n\n'+card('Estado de los nodos','<div id="quality" class="tablewrap"></div>')
        page+=card('Imputación','<div id="imputation" class="tablewrap"></div>')
        # Etapa 29: la exploración viene armada en HTML fijo entre marcadores; sin ellos, como antes.
        exploration=re.search(r'<!--exploracion-->(.*?)<!--/exploracion-->',html,re.S)
        if exploration:page+='## Row\n\n'+card('Exploración',exploration[1])
        page+='## Row\n\n'+card('Detalle técnico','<details><summary>Modelo y contrato</summary><div id="contract" class="tablewrap"></div></details><details><summary>Faltantes y scores</summary><div id="missing" class="tablewrap"></div><p>Scores de ranking, no probabilidades calibradas.</p><div id="technical" class="tablewrap"></div></details>')
    else:
        page+='## Row\n\n'
        for key,title,icon in [('gain','Ganancia del mes','cash-coin'),('total','Ganancia acumulada','graph-up'),('auc','AUC BAJA+2','bullseye'),('clients','Clientes','people'),('sends','Envíos','send')]:
            page+='::: {.valuebox icon="'+icon+'" color="light"}\n'+title+'\n\n<span class="metric" id="'+key+'">—</span>\n:::\n\n'
        page+='## Row\n\n'+card('Ganancia mensual · ambos modelos','<div id="gainchart" class="chart"></div>')
        page+=card('Ganancia acumulada · ambos modelos','<div id="cumulativechart" class="chart"></div>')
        page+='## Row\n\n'
        page+=card('Comparación del mes','<div id="comparison" class="tablewrap"></div>')
        page+='## Row\n\n'+card('Histórico','<details><summary>Ver detalle mensual</summary><p id="coverage" class="muted"></p><div id="history" class="tablewrap"></div></details>')
    notes=('Controles registrados; no incluye stderr no persistido. Cero registros no garantiza ausencia de avisos.' if name=='data_science' else 'Ganancia por modelo, con etiquetas t+2. Meses pendientes no son cero. Ensayo con envios provisionales.')
    page+='## Row\n\n'+card('Notas','<details class="methodology"><summary>Estado y definiciones</summary><p id="status"></p><p id="treatment"></p><p id="warningCoverage"></p><p>'+notes+'</p></details><script>'+script+'</script>')
    return page


def build(source,output,template,*,quarto=None,timeout_seconds=60):
    source,output,template=map(Path,(source,output,template))
    if output.exists():raise ValueError('Output already exists: choose a new snapshot directory')
    pages={name:(source/(name+'.html')).read_text(encoding='utf-8') for name in PAGES}
    started=time.monotonic();shutil.copytree(template,output)
    generated=output/'_generated';generated.mkdir()
    for name,html in pages.items():
        (generated/(name+'.md')).write_text(native_page(html,name),encoding='utf-8')
    result=dict(status='PREPARED',input_sha256={n:hashlib.sha256(pages[n].encode()).hexdigest() for n in PAGES})
    if quarto:
        result['quarto_version']=subprocess.check_output([str(quarto),'--version'],text=True,timeout=min(5,timeout_seconds)).strip()
        render_start=time.monotonic()
        # Quarto creates deeply nested cache paths; render under a short temporary
        # path so immutable publication IDs also work on Windows.
        with tempfile.TemporaryDirectory(prefix='churn-quarto-') as tmp:
            staging=Path(tmp)/'report';shutil.copytree(output,staging)
            remaining=timeout_seconds-(time.monotonic()-started)
            if remaining<=0:raise TimeoutError('Presupuesto de render agotado')
            subprocess.run([str(quarto),'render',str(staging)],check=True,timeout=remaining)
            shutil.copytree(staging/'_site',output/'_site')
        # Keep old bookmarks working without publishing a third dashboard tab.
        (output/'_site'/'warnings.html').write_text('<!doctype html><meta charset="utf-8"><title>Mantenimiento</title><script>location.replace("data_science.html"+location.search+location.hash)</script><a href="data_science.html">Mantenimiento</a>',encoding='utf-8')
        result.update(status='RENDERED',render_seconds=time.monotonic()-render_start,
            outputs={n:hashlib.sha256((output/'_site'/(n+'.html')).read_bytes()).hexdigest() for n in (*PAGES,'warnings')})
    result['seconds']=time.monotonic()-started
    (output/'BUILD_RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--html-directory',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--render',action='store_true')
    p.add_argument('--quarto',default=shutil.which('quarto'))
    a=p.parse_args()
    if a.render and not a.quarto:p.error('Install Quarto or pass --quarto PATH')
    print(json.dumps(build(a.html_directory.resolve(),a.output.resolve(),Path(__file__).resolve().parents[1]/'templates/quarto',quarto=a.quarto if a.render else None),indent=2))
