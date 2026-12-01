"""Self-contained cumulative HTML reports; all business figures come from DuckDB."""
from datetime import datetime,timezone
from html import escape
from pathlib import Path
import json

from .releases import digest


def table(headers,rows):
    def cell(x):
        if x is None: return 'Pendiente'
        if isinstance(x,float): return f'{x:,.4f}'
        return escape(str(x))
    return '<table><thead><tr>'+''.join('<th>'+cell(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join('<td>'+cell(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'


def document(title,body):
    return '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>'''+escape(title)+'''</title><style>
body{font:16px system-ui;background:#f4f7fb;color:#152b46;max-width:1200px;margin:auto;padding:32px}
h1{font-size:32px}h2{margin-top:32px}table{background:white;border-collapse:collapse;width:100%;margin:16px 0}
td,th{padding:12px;border-bottom:1px solid #d6e0eb;text-align:left}th{background:#183b5b;color:white}
.note{padding:18px;background:#fff3cd;border-left:5px solid #d99c16;border-radius:4px}small{color:#526779}
svg{width:100%;max-height:250px;background:white}a{color:#1155aa}.card{background:white;padding:20px;border-radius:8px}
</style><h1>'''+escape(title)+'</h1>'+body+'</html>'


def histogram(rows):
    maximum=max((r[1] for r in rows),default=1) or 1
    bars=''
    for bin_id,count in rows:
        x=20+bin_id*70; height=180*count/maximum
        bars+=f'<rect x="{x}" y="{205-height}" width="50" height="{height}" fill="#147d92"><title>{count} clientes</title></rect><text x="{x}" y="230" font-size="12">{bin_id/10:.1f}</text>'
    return '<svg viewBox="0 0 740 250" role="img" aria-label="Distribución de scores">'+bars+'</svg>'


def render(path,directory,*,month,official_strategy,elapsed_seconds):
    import duckdb
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    with duckdb.connect(str(path),read_only=True) as db:
        current=db.execute('SELECT strategy,release_id,policy_id,clients,sends,mean_score,mean_selected_score FROM marts.campaign_summary WHERE month=? ORDER BY strategy',[month]).fetchall()
        history=db.execute('''SELECT month,strategy,clients,sends,mean_score FROM marts.campaign_summary
            WHERE month=? OR month IN(SELECT month FROM ops.publications) ORDER BY month,strategy''',[month]).fetchall()
        distribution=db.execute('''SELECT least(9,floor(score*10)::INTEGER),count(*) FROM marts.scores
            WHERE month=? AND strategy=? GROUP BY 1 ORDER BY 1''',[month,official_strategy]).fetchall()
        distributions={row[0]: db.execute('SELECT least(9,floor(score*10)::INTEGER),count(*) FROM marts.scores WHERE month=? AND strategy=? GROUP BY 1 ORDER BY 1',[month,row[0]]).fetchall() for row in current}
        overlaps=db.execute('''SELECT a.strategy,b.strategy,count(*) FROM
            (SELECT s.strategy,d.numero_de_cliente FROM core.campaign_decisions d JOIN core.campaign_batches c USING(campaign_id)
             JOIN core.score_batches s USING(score_batch_id) WHERE s.month=? AND d.enviar=1) a
            JOIN (SELECT s.strategy,d.numero_de_cliente FROM core.campaign_decisions d JOIN core.campaign_batches c USING(campaign_id)
             JOIN core.score_batches s USING(score_batch_id) WHERE s.month=? AND d.enviar=1) b
            USING(numero_de_cliente) WHERE a.strategy<b.strategy GROUP BY 1,2''',[month,month]).fetchall()
        quality=db.execute('SELECT month,node,status,count(*) FROM marts.validation_runs_latest GROUP BY 1,2,3 ORDER BY month DESC,node').fetchall()
        issues=db.execute('''SELECT month,node,code,severity,sum(occurrence_count) FROM marts.validation_issues_latest
            GROUP BY 1,2,3,4 ORDER BY month DESC,node,code LIMIT 100''').fetchall()
        releases=db.execute('SELECT release_id,strategy,model_count,score_semantics,manifest_sha256 FROM core.model_releases ORDER BY strategy').fetchall()
        timings=db.execute("SELECT node,report_json FROM ops.validation_runs WHERE month=? ORDER BY run_order",[month]).fetchall()
    updated=datetime.now(timezone.utc).isoformat()
    warning='<p class="note"><strong>Ensayo técnico.</strong> Regla provisional MAIN: hasta 4.500 clientes por score descendente, con desempate por cliente. Decisión final del grupo pendiente. Los scores no son probabilidades calibradas de BAJA+2. No se envían mensajes desde este sistema.</p>'
    business=warning+f'<p>Mes: <b>{month}</b> · Estrategia oficial: <b>{escape(official_strategy)}</b></p>'
    business+='<h2>Resultados de ambas estrategias</h2>'+table(['Estrategia','Release','Política','Clientes','Seleccionados','Score medio','Score medio seleccionados'],current)
    business+='<h2>Coincidencias entre listas de envío</h2>'+table(['Estrategia A','Estrategia B','Clientes seleccionados por ambas'],overlaps)
    for strategy,bins in distributions.items():
        business+='<h2>Distribución de scores · '+escape(strategy)+'</h2>'+histogram(bins)
    business+='<h2>Evolución mensual</h2>'+table(['Mes','Estrategia','Clientes','Seleccionados','Score medio'],history)
    business+='<p class="note">Ganancia, precision y recall: pendientes de etiquetas reales. No se calculan ni simulan con entradas sin target.</p>'
    ds=warning+f'<p>Mes {month} · Tiempo observado hasta generar dashboard: {elapsed_seconds:.1f} s. Límite del TP: 900 s; el cierre final se registra en el recibo.</p>'
    ds+='<h2>Contratos de modelos</h2>'+table(['Release','Estrategia','Modelos','Semántica del score','SHA256 manifest'],releases)
    ds+='<h2>Calidad acumulada</h2>'+table(['Mes','Nodo','Estado','Contratos'],quality)
    ds+='<h2>Errores y advertencias vigentes (máximo 100 grupos)</h2>'+table(['Mes','Nodo','Código','Severidad','Ocurrencias'],issues)
    time_rows=[]
    for node,payload in timings:
        data=json.loads(payload)
        if 'seconds' in data: time_rows.append((node,data.get('strategy',''),data['seconds']))
    ds+='<h2>Tiempos registrados por componente</h2>'+table(['Nodo','Estrategia','Segundos'],time_rows)
    ds+='<p class="note">Imputación pendiente: faltantes preservados como en entrenamiento. BASE_EQ: target/pesos no completamente documentados; comparación diagnóstica. Drift estadístico frente a entrenamiento: referencia pendiente. El ensayo no acredita aceptación productiva.</p>'
    outputs={}
    for name,title,body in [('negocio','Seguimiento de campañas',business),('data_science','Mantenimiento de Data Science',ds)]:
        target=directory/(name+'.html'); target.write_text(document(title,body+f'<small>Actualizado UTC: {escape(updated)}</small>'),encoding='utf-8')
        outputs[name]=dict(path=str(target),sha256=digest(target))
    return outputs
