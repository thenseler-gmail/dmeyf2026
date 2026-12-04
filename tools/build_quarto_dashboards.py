"""Prepare and optionally render a Quarto site from existing dashboard HTML.

Reads aggregate reports only. Does not modify the database or run models.
"""
import argparse,hashlib,json,re,shutil,subprocess,time
from pathlib import Path

PAGES=('negocio','data_science','warnings')


def raw(html):
    return '\n```{=html}\n'+html+'\n```\n\n'


def card(title,html):
    return '::: {.card title="'+title+'"}\n'+raw(html)+':::\n\n'


def native_page(html,name):
    """Native Quarto rows/cards, same tested JS/data as standalone reports."""
    controls=re.search(r'<div class="controls">.*?</div>',html,re.S)[0]
    script=html.split('</main><script>',1)[1].rsplit('</script>',1)[0]
    titles=dict(negocio='Negocio',data_science='Data Science',warnings='Warnings y errores')
    page='# '+titles[name]+'\n\n## Filtros {.sidebar}\n'
    page+=raw('<nav><a href="negocio.html">Negocio</a> · <a href="data_science.html">Data Science</a> · <a href="warnings.html">Warnings</a></nav>'+controls+
        '<p id="status"></p><p id="treatment" class="note"></p><div class="alert-count">Warnings <strong id="warningCount"></strong> · Errores <strong id="errorCount"></strong></div><p class="muted" id="warningCoverage"></p><a id="warningLink" href="warnings.html">Ver detalle de alertas →</a>')
    if name=='warnings':
        page+='## Row\n\n'
        page+=card('Detalle de alertas','<div class="controls"><label>Severidad<select id="severity"><option value="all">Warnings y errores</option><option value="WARNING">WARNING</option><option value="ERROR">ERROR</option></select></label><label>Buscar código, nodo o feature<input id="issueSearch" type="search" placeholder="CONSTANT_COLUMN"></label></div><p id="issueCoverage"></p><div class="tablewrap" id="warningDetails"></div>')
    else:
        page+='## Row\n\n'
        for key,title,icon in [('gain','Ganancia del mes','cash-coin'),('total','Ganancia acumulada','graph-up'),('auc','AUC BAJA+2','bullseye'),('clients','Clientes','people'),('sends','Envíos','send')]:
            page+='::: {.valuebox icon="'+icon+'" color="light"}\n'+title+'\n\n<span class="metric" id="'+key+'">—</span>\n:::\n\n'
        page+='## Row\n\n'+card('Ganancia mensual · ambos modelos','<div id="gainchart" class="chart"></div>')
        page+=card('Ganancia acumulada · ambos modelos','<div id="cumulativechart" class="chart"></div>')
        page+='## Row\n\n'
        if name=='negocio':page+=card('Comparación del mes','<div id="comparison" class="tablewrap"></div>')
        else:page+=card('Calidad de la corrida','<div id="imputation" class="tablewrap"></div><div id="quality" class="tablewrap"></div><h4>Alertas del modelo</h4><div id="issues" class="tablewrap"></div>')
        page+=card('Distribución de scores','<div id="distribution"></div>')
        page+='## Row\n\n'+card('Evolución del modelo seleccionado','<p id="coverage"></p><div id="history" class="tablewrap"></div>')
        if name=='data_science':
            page+='## Row\n\n'+card('Modelo y contrato','<div id="contract" class="tablewrap"></div>')
            page+=card('Faltantes y scores','<div id="missing" class="tablewrap"></div><p>Los scores medios son promedios del ranking; no son ganancias ni probabilidades calibradas.</p><div id="technical" class="tablewrap"></div>')
    page+='## Row\n\n'+card('Alcance de las métricas','<p>Ensayo con política provisional de envíos. Ganancia BAJA+2: +$1.072.500 por acierto contactado, −$27.500 por otro contacto. Meses sin etiquetas t+2 pendientes, no cero. Cada acumulado suma solamente meses evaluados del mismo modelo. Las alertas muestran los últimos controles registrados y no incluyen stderr que nunca se persistió. Sin datos individuales de clientes.</p><script>'+script+'</script>')
    return page


def build(source,output,template,*,quarto=None):
    source,output,template=map(Path,(source,output,template))
    if output.exists():raise ValueError('Output already exists: choose a new snapshot directory')
    pages={name:(source/(name+'.html')).read_text(encoding='utf-8') for name in PAGES}
    started=time.monotonic();shutil.copytree(template,output)
    generated=output/'_generated';generated.mkdir()
    for name,html in pages.items():
        (generated/(name+'.md')).write_text(native_page(html,name),encoding='utf-8')
    result=dict(status='PREPARED',input_sha256={n:hashlib.sha256(pages[n].encode()).hexdigest() for n in PAGES})
    if quarto:
        result['quarto_version']=subprocess.check_output([str(quarto),'--version'],text=True).strip()
        render_start=time.monotonic()
        subprocess.run([str(quarto),'render',str(output)],check=True)
        result.update(status='RENDERED',render_seconds=time.monotonic()-render_start,
            outputs={n:hashlib.sha256((output/'_site'/(n+'.html')).read_bytes()).hexdigest() for n in PAGES})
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
