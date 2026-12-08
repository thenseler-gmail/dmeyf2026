from contextlib import redirect_stdout,redirect_stderr
import csv,hashlib,importlib.util,io,json
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch

import duckdb
from churn_pipeline.cli import main
from churn_pipeline.features import load_plan
from churn_pipeline.releases import canonical,digest
from churn_pipeline.workflow import process_month,load_workflow,verify_publication
from churn_pipeline import workflow as wf


# Etapa 23: tareas para el proceso vigilado (se importan desde el hijo, por eso van a nivel de módulo).
def _echo(value): return value
def _boom(value): raise ValueError('cliente 123')
def _die(value):
    import os; os._exit(3)
def _sleep(value):
    import time; time.sleep(value)
# Etapa 24: el hijo manda un parcial y después se demora, muere o termina.
def _partial_then_sleep(value):
    import time; wf.send_partial({'parcial':1}); time.sleep(value)
def _partial_then_die(value):
    import os; wf.send_partial({'parcial':1}); os._exit(3)
def _partial_then_return(value):
    wf.send_partial({'parcial':1}); return {'final':value}
def _big_partial_then_work(value):
    import time; wf.send_partial({'grande':b'x'*value}); time.sleep(1); return {'termino_en':time.monotonic()}


@unittest.skipUnless(importlib.util.find_spec('lightgbm') and importlib.util.find_spec('numpy'),'Requires native inference extra')
class WorkflowTests(unittest.TestCase):
    def command(self,args):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): code=main(args)
        self.assertEqual(code,0,err.getvalue())
        return json.loads(out.getvalue())

    def model(self,root,plan_path,strategy,comparison):
        data=json.loads(plan_path.read_text(encoding='utf-8')); folder=root/strategy;folder.mkdir()
        tree='Tree=0\nnum_leaves=1\nnum_cat=0\nsplit_feature=\nsplit_gain=\nthreshold=\ndecision_type=\nleft_child=\nright_child=\nleaf_value=0\nleaf_weight=0\nleaf_count=1\ninternal_value=\ninternal_weight=\ninternal_count=\nis_linear=0\nshrinkage=1\n\n'
        names=data['columns']; model=folder/'model_17.txt'
        model.write_text('tree\nversion=v4\nnum_class=1\nnum_tree_per_iteration=1\nlabel_index=0\nmax_feature_idx='+str(len(names)-1)+'\nobjective=binary sigmoid:1\nfeature_names='+' '.join(names)+'\nfeature_infos='+' '.join('none' for _ in names)+'\ntree_sizes='+str(len(tree))+'\n\n'+tree+'end of trees\n',newline='\n')
        target=dict(positive=['BAJA+1','BAJA+2'],weight_baja2=3,score_semantics='weighted_binary_score_not_calibrated_baja2_probability')
        if comparison: target=dict(positive=None,weight_baja2=None,score_semantics='opaque_binary_score_target_unverified')
        p=dict(schema_version=1,release_id=strategy.replace('_','-'),strategy=strategy,
            training_months=[201903],source_months=[201903],feature_plan=data,
            feature_plan_sha256=hashlib.sha256(canonical(data).encode()).hexdigest(),
            seeds=[17],num_boost_round=1,aggregation='arithmetic_mean',campaign_policy=None,
            target=target,comparison_only=comparison,environment=dict(lightgbm='4.7.0'))
        m=dict(p,status='TRAINED_NOT_ACTIVATED',training_signature=hashlib.sha256(canonical(p).encode()).hexdigest(),
            models=[dict(seed=17,file=model.name,sha256=digest(model),roundtrip_exact=True)])
        (folder/'manifest.json').write_text(json.dumps(m))
        return str(folder)

    def test_two_models_to_marketing_and_both_dashboards_then_replay(self):
        self.exercise_workflow(quarto=True)

    def test_month_over_time_publishes_list_and_report_with_a_warning(self):
        # Etapa 24: el archivo llegó hace 1000 s (por ejemplo, un reintento). Antes fallaba en Quarto;
        # ahora los cortes cuentan desde este intento y el mes se publica, marcado fuera de tiempo.
        self.exercise_workflow(quarto=True,late_arrival=True)

    def test_failed_presentation_publishes_the_plain_pages_with_a_warning(self):
        # Etapa 24: antes el mes fallaba sin reporte; ahora salen las mismas páginas sin Quarto.
        self.exercise_workflow(quarto=True,render_failure=True)

    def test_no_time_for_quarto_publishes_the_plain_pages(self):
        with patch.object(wf,'PRESENTATION_MIN_SECONDS',10**6):
            self.exercise_workflow(quarto=True,render_failure='sin_tiempo')

    def test_missing_imputer_warns_and_publishes_with_the_same_models(self):
        self.exercise_workflow(missing_imputer=True)

    def test_failed_imputed_reader_reports_zero_effective_values_and_same_models(self):
        self.exercise_workflow(missing_imputer=True,failed_reader=True)

    def test_guard_node_runs_before_models_and_is_recorded(self):
        self.exercise_workflow(guard='ok')

    def test_failed_guard_warns_and_publishes_the_month(self):
        self.exercise_workflow(guard='failed')

    def test_missing_exploration_file_warns_in_the_dashboard_and_publishes_the_month(self):
        # Etapa 29: la ruta es relativa al workflow.json y el archivo no existe; el mes se publica igual.
        self.exercise_workflow(exploration='no_existe.json')

    def test_failed_comparison_publishes_the_official_alone(self):
        # Etapa 23, camino sin reentrenamiento: cada estrategia por separado.
        self.exercise_workflow(comparison_failure=True)

    def test_broken_csv_is_sanitized_and_publishes_the_month(self):
        # Etapa 25: columna que falta, valor que no entra en float32, cliente repetido y fila sin campos.
        self.exercise_workflow(broken_input='sanear')

    def test_missing_column_is_repaired_by_the_guard_after_sanitizing(self):
        self.exercise_workflow(broken_input='sanear',guard='ok')

    def test_csv_that_cannot_be_sanitized_is_rejected_as_before(self):
        self.exercise_workflow(broken_input='sin_cliente')

    def test_failed_sanitizing_rejects_as_before(self):
        self.exercise_workflow(broken_input='falla_saneado')

    @staticmethod
    def break_csv(file,kind):
        """Etapa 25: rompe el formato del CSV del mes (no los datos de los clientes)."""
        with file.open(newline='') as f: rows=list(csv.reader(f))
        header,body=rows[0],rows[1:]
        if kind=='sin_cliente':
            drop=header.index('numero_de_cliente')
        elif kind=='falla_saneado':
            drop=header.index('mcuentas_saldo')
        else:
            drop=header.index('mcuentas_saldo')
            body[1][header.index('mcomisiones')]='1e39'
            body.append(list(body[2])); body.append(body[0][:5])
        rows=[[v for i,v in enumerate(r) if i!=drop] for r in [header,*body]]
        with file.open('w',newline='') as f: csv.writer(f).writerows(rows)

    def exercise_workflow(self,missing_imputer=False,failed_reader=False,quarto=False,render_failure=False,guard=None,
                          comparison_failure=False,exploration=None,broken_input=None,late_arrival=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); project=Path(__file__).resolve().parents[1]
            plan=project/'config/features_b0.json'; schema=project/'config/validation.json'
            policy=project/'config/send_main_legacy_trial.json'
            cfg=dict(mode='END_TO_END_TRIAL',official_strategy='test_main',schema=str(schema),policy=str(policy),
                     parallel=False,worker_threads=1,timeout_seconds=900,strategies=[])
            if quarto:
                cfg['presentation']=dict(format='quarto',builder=str(project/'tools/build_quarto_dashboards.py'),
                    template=str(project/'templates/quarto'),executable='quarto')
            for sid,comparison in [('test_main',False),('test_base',True)]:
                cfg['strategies'].append(dict(id=sid,comparison_only=comparison,plan=str(plan),release=self.model(root,plan,sid,comparison)))
            if missing_imputer:
                cfg['imputation']=dict(strategy='test_main',artifact=str(root/'missing-imputer'),manifest_sha256='0'*64)
            if guard:
                ranges=project/'config/guard_ranges.csv'
                cfg['guard']=dict(ranges=str(ranges),ranges_sha256=hashlib.sha256(ranges.read_bytes()).hexdigest())
            if exploration: cfg['exploration']=exploration
            config=root/'workflow.json';config.write_text(json.dumps(cfg))
            if exploration: self.assertEqual(load_workflow(config)['exploration'],str((root/exploration).resolve()))
            self.command(['inicializar-bd','--root',str(root)])
            fixture=json.loads((project/'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
            inbox=root/'inbox';inbox.mkdir()
            for month in (201911,201912,202001):
                rows=[r for r in fixture['input_rows'] if r['foto_mes']==month]
                file=inbox/f'{month}.csv'
                with file.open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
                if month<202001: self.command(['cargar',str(file),'--root',str(root),'--engine','duckdb','--schema',str(schema)])
            if broken_input:
                self.break_csv(file,broken_input)
            if broken_input in ('sin_cliente','falla_saneado'):
                from churn_pipeline.pipeline import ValidationRejected
                with patch('churn_pipeline.validation.sanitize.sanitize_csv',
                           side_effect=RuntimeError('cliente 123')) if broken_input=='falla_saneado' else patch.dict({}):
                    with self.assertRaises(ValidationRejected): process_month(file,root,config)
                self.assertFalse((root/'output/churn_202001.csv').exists())
                raw=next((root/'raw').glob('*/saneado.json'))
                summary=json.loads(raw.read_text())
                if broken_input=='sin_cliente':
                    self.assertEqual(summary['reason'],'MISSING_CLIENT_COLUMN')
                else:
                    self.assertEqual((summary['reason'],summary['error_type']),('ERROR','RuntimeError'))
                    self.assertNotIn('cliente 123',raw.read_text())
                report=json.loads((raw.parent/'validation.json').read_text())
                self.assertEqual(report['status'],'INVALID')
                return
            if guard=='failed':
                with patch('churn_pipeline.guard.run_guard',side_effect=RuntimeError('cliente 123')):
                    result=process_month(file,root,config)
            elif comparison_failure:
                real=wf.score_worker
                def fail_comparison(args):
                    if args[3]['id']=='test_base': raise RuntimeError('cliente 123')
                    return real(args)
                with patch('churn_pipeline.workflow.score_worker',side_effect=fail_comparison):
                    result=process_month(file,root,config)
            elif failed_reader:
                success=dict(status='VALID',passed=True,issues=[],month=202001,policy_sha256='a'*64,
                    imputation_applied=True,fallback_used=False,changed_values=123,node_seconds=.01,
                    cache=dict(path=str(root/'missing-cache'),base_plan_sha256=load_plan(plan).sha256,artifact_sha256='b'*64))
                with patch('churn_pipeline.ridge.prepare_imputation',return_value=success):
                    result=process_month(file,root,config)
            else:
                def fake_quarto(source,bundle,settings,remaining):
                    self.assertGreater(remaining,0)
                    if render_failure:raise TimeoutError('Quarto timeout')
                    folder=bundle/'presentation/_site';folder.mkdir(parents=True)
                    artifacts={}
                    for name in ('negocio','data_science','warnings'):
                        target=folder/(name+'.html')
                        target.write_bytes((source/(name+'.html')).read_bytes()+b'<!-- Quarto presentation -->')
                        artifacts[name]=dict(path=str(target),sha256=digest(target))
                    return artifacts,dict(status='RENDERED',seconds=.1)
                arrival={}
                if late_arrival:
                    from datetime import datetime,timedelta,timezone
                    arrival['arrival_at']=(datetime.now(timezone.utc)-timedelta(seconds=1000)).isoformat()
                with patch('churn_pipeline.workflow.render_presentation',side_effect=fake_quarto) as renderer:
                    result=process_month(file,root,config,**arrival)
                    self.assertEqual(renderer.call_count,int(quarto and render_failure!='sin_tiempo'))
                if late_arrival:
                    self.assertFalse(result['within_budget']); self.assertGreater(result['arrival_to_artifacts_seconds'],900)
                    self.assertEqual(result['presentation']['status'],'RENDERED')
                    with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                        codes=db.execute("SELECT code FROM marts.validation_issues_latest WHERE month=202001 AND node='09C_CIERRE'").fetchall()
                    self.assertEqual(codes,[('MONTH_OVER_TIME',)])
                if render_failure:
                    # Etapa 24: el mes se publica con las páginas sin Quarto y un aviso que se ve este mismo mes.
                    expected=('SKIPPED_NO_TIME',None) if render_failure=='sin_tiempo' else ('FAILED','TimeoutError')
                    self.assertEqual((result['presentation']['status'],result['presentation'].get('error_type')),expected)
                    self.assertIn('sin el diseño de Quarto',(root/'dashboards/warnings.html').read_text(encoding='utf-8'))
                    with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                        codes=db.execute("SELECT node,code FROM marts.validation_issues_latest WHERE month=202001 AND node='09C_CIERRE'").fetchall()
                    self.assertEqual(codes,[('09C_CIERRE','PRESENTATION_PLAIN_PAGES')])
            self.assertEqual(result['status'],'TRIAL_COMPLETED')
            if broken_input:
                sanitized=result['sanitized']
                self.assertEqual(sanitized['absent_columns'],['mcuentas_saldo'])
                self.assertEqual((sanitized['rows_written'],sanitized['duplicates_dropped']),(3,1))
                # Etapa 30: en esta base el cliente y el mes no están en las 5 primeras columnas: la fila
                # cortada no se puede leer y se descarta como antes.
                self.assertEqual((sanitized['rows_dropped']['cantidad_de_campos'],sanitized['rows_kept_empty']),(1,0))
                self.assertEqual(sanitized['values_blanked'],{'mcomisiones':1})
                self.assertEqual(sanitized['original_errors'],['MISSING_COLUMN'])   # sin la columna no se leen las filas
                folder=Path(json.loads((root/'output/churn_202001.ready.json').read_text())['receipt']).parent
                with (root/'output/churn_202001.csv').open(newline='') as f: listed=list(csv.DictReader(f))
                self.assertEqual(sorted(r['numero_de_cliente'] for r in listed),['1','2','3'])
                warnings=(root/'dashboards/warnings.html').read_text(encoding='utf-8')
                self.assertIn('cargó una copia arreglada',warnings)
                with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                    values=db.execute('SELECT numero_de_cliente,mcuentas_saldo,mcomisiones FROM core.clientes_mes '
                                      'WHERE foto_mes=202001 ORDER BY 1').fetchall()
                    if guard:
                        alarms=db.execute("SELECT alarms,repaired FROM ops.guard_marks WHERE month=202001 "
                                          "AND column_name='mcuentas_saldo'").fetchone()
                self.assertIsNone(values[1][2])   # el 1e39 quedó vacío
                if guard:
                    self.assertIn('columna_ausente',alarms[0]); self.assertTrue(alarms[1])
                    self.assertEqual([v[1] for v in values],[1000000000.0,1000000000.0,None])   # valor de 201912
                    self.assertIn('la guardia le puso a cada cliente su último valor sano',warnings)
                else:
                    self.assertEqual([v[1] for v in values],[None,None,None])
            if guard:
                with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                    nodes=[r[0] for r in db.execute('SELECT node FROM ops.validation_runs ORDER BY run_order').fetchall()]
                    runs=db.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='guard_runs'").fetchone()[0]
                self.assertLess(nodes.index('03A_GUARDIA'),nodes.index('03B_IMPUTACION'))
                if guard=='ok':
                    self.assertFalse(result['guard']['already_guarded']); self.assertEqual(runs,1)
                else:
                    self.assertEqual(result['guard']['error_type'],'RuntimeError')
                    self.assertNotIn('cliente 123',json.dumps(result))
            if missing_imputer:
                self.assertTrue(result['missing_policy']['fallback_used'])
                self.assertFalse(result['missing_policy']['imputation_applied'])
                self.assertEqual(result['missing_policy']['issues'][0]['severity'],'WARNING')
                self.assertEqual(result['missing_policy']['changed_values'],0)
                if failed_reader:self.assertEqual(result['missing_policy']['attempted_changed_values'],123)
            self.assertEqual(len(result['campaigns']),1 if comparison_failure else 2)
            if comparison_failure:
                self.assertEqual([i['code'] for i in result['backup']['issues']],['COMPARISON_FAILED'])
                self.assertEqual(result['published']['strategy'],'test_main')
                self.assertNotIn('cliente 123',json.dumps(result))
            else:
                self.assertIsNone(result['backup'])
            self.assertTrue((root/'output/churn_202001.csv').exists())
            self.assertTrue((root/'output/churn_202001.ready.json').exists())
            self.assertFalse((root/'output/churn_202001.provisorio.json').exists())
            for name in ('negocio','data_science','warnings'):
                text=(root/'dashboards'/f'{name}.html').read_text(encoding='utf-8')
                self.assertIn('test_main',text)
                if not comparison_failure: self.assertIn('test_base',text)
                self.assertEqual('Quarto presentation' in text,bool(quarto) and not render_failure)
                self.assertEqual('Exploración no disponible: no se encontró el archivo' in text,bool(exploration) and name=='data_science')
            self.assertTrue((root/'web/current.json').is_file())
            verify_publication(result['receipt_path'])
            with patch('churn_pipeline.workflow.score_worker',side_effect=AssertionError('No recalculation')):
                replay=process_month(file,root,config)
            self.assertEqual(replay['status'],'ALREADY_PUBLISHED')
            with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM core.score_batches').fetchone()[0],1 if comparison_failure else 2)
                self.assertEqual(db.execute('SELECT count(*) FROM core.campaign_decisions').fetchone()[0],3 if comparison_failure else 6)
                self.assertEqual(db.execute('SELECT count(*) FROM ops.publications').fetchone()[0],1)
            cfg['strategies'][0]['comparison_only']=True;config.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError): load_workflow(config)

class ChildProcessTests(unittest.TestCase):
    """Etapa 23: el proceso vigilado. Si el hijo muere, se sabe enseguida y no al agotar el tiempo."""

    def test_result_comes_back(self):
        self.assertEqual(wf.wait_child(wf.start_child(_echo,{'a':[1,2]}),60),{'a':[1,2]})

    def test_error_keeps_only_its_type(self):
        with self.assertRaises(wf.ChildFailed) as caught: wf.wait_child(wf.start_child(_boom,None),60)
        self.assertEqual(caught.exception.error_type,'ValueError'); self.assertNotIn('cliente 123',str(caught.exception))

    def test_dead_child_is_noticed_at_once(self):
        import time
        t=time.monotonic()
        with self.assertRaises(wf.ChildFailed) as caught: wf.wait_child(wf.start_child(_die,None),300)
        self.assertEqual(caught.exception.error_type,'ChildDied'); self.assertLess(time.monotonic()-t,30)

    def test_timeout_stops_the_child(self):
        child=wf.start_child(_sleep,60)
        with self.assertRaises(TimeoutError): wf.wait_child(child,2)
        self.assertFalse(child[0].is_alive())

    # Etapa 24: lo que el armado ya mandó sirve si después no termina a tiempo.
    def test_late_child_returns_its_partial(self):
        child=wf.start_child(_partial_then_sleep,60)
        self.assertEqual(wf.wait_child(child,3,accept_partial=True),{'parcial':1})
        self.assertFalse(child[0].is_alive())

    def test_late_child_without_accepting_partial_still_times_out(self):
        with self.assertRaises(TimeoutError): wf.wait_child(wf.start_child(_partial_then_sleep,60),3)

    def test_dead_child_after_partial_returns_it(self):
        self.assertEqual(wf.wait_child(wf.start_child(_partial_then_die,None),60,accept_partial=True),
                         {'parcial':1,'comparison_error':'ChildDied'})

    def test_big_partial_does_not_stop_the_child_while_nobody_reads(self):
        # 8 MB no entran en el canal: sin el hilo, el hijo quedaría frenado hasta que el padre lea
        # (en producción, hasta que termina el reentrenamiento) y la comparación correría después.
        import time
        child=wf.start_child(_big_partial_then_work,8*1024*1024)
        time.sleep(6); leido=time.monotonic()
        result=wf.wait_child(child,60,accept_partial=True)
        self.assertIn('termino_en',result); self.assertLess(result['termino_en'],leido-2)

    def test_final_result_wins_over_partial(self):
        self.assertEqual(wf.wait_child(wf.start_child(_partial_then_return,7),60,accept_partial=True),{'final':7})


if __name__=='__main__': unittest.main()
