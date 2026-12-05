import json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from churn_pipeline.dashboard_interactive import render


def payload():
    rows=[]
    for model,gains in [('main',[10,None,-3]),('base',[-5,0,None])]:
        for month,gain in zip([202001,202002,202003],gains):
            rows.append(dict(month=month,strategy=model,release_id=model,clients=10,sends=2,
                mean_score=.2,mean_selected_score=.3,score_semantics='ranking',is_official=model=='main',
                month_gain=gain,auc=.8 if gain is not None else None,label_as_of=202005 if gain is not None else None,
                manifest_sha256='a'*64))
    issues=[dict(month=202003,strategy=None,node='raw',code='CUSTOM',severity='WARNING',count=999,
        column=None,description='Control común',action='Revisar',unit='filas',context='',run_id='one',recorded_at='now')]
    issues += [dict(issues[0],strategy='main',column='feature_'+str(i),count=1,code='CONSTANT_COLUMN') for i in range(65)]
    issues += [dict(issues[0],strategy='base',severity='ERROR',code='BAD')]
    return dict(rows=rows,months=[202001,202002,202003],models=['main','base'],official='main',
                default_month=202003,histograms=[],quality=[],issues=issues,missing=[],imputation=[])


class DashboardTests(unittest.TestCase):
    def test_standalone_pages_and_runtime_filters(self):
        node=shutil.which('node')
        if not node:
            candidate=Path(os.environ.get('LOCALAPPDATA',''))/'Programs/Microsoft VS Code/Code.exe'
            if candidate.is_file():node=str(candidate)
        with tempfile.TemporaryDirectory() as tmp:
            with patch('churn_pipeline.dashboard_interactive.load_data',return_value=payload()):
                outputs=render('unused',tmp,month=202003,official_strategy='main')
            self.assertEqual(set(outputs),{'negocio','data_science','warnings'})
            for item in outputs.values():self.assertTrue(Path(item['path']).is_file())
            if not node:self.skipTest('JavaScript runtime not installed')
            check=Path(__file__).with_name('dashboard_runtime.cjs')
            env=dict(os.environ,ELECTRON_RUN_AS_NODE='1')
            run=subprocess.run([node,str(check),tmp],env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(run.returncode,0,run.stdout+'\n'+run.stderr)

    def test_warning_text_is_not_html(self):
        data=payload();data['issues'][0]['column']='</script><script>alert(1)</script>'
        with tempfile.TemporaryDirectory() as tmp,patch('churn_pipeline.dashboard_interactive.load_data',return_value=data):
            render('unused',tmp,month=202003,official_strategy='main')
            text=(Path(tmp)/'warnings.html').read_text(encoding='utf-8')
            self.assertNotIn('</script><script>alert(1)',text)
            self.assertIn('\\u003c/script',text)


class QuartoTemplateTests(unittest.TestCase):
    def test_dag_runtime_scopes_alerts_without_inventing_success(self):
        import importlib.util
        project=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('build_quarto',project/'tools/build_quarto_dashboards.py')
        tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
        node=shutil.which('node')
        if not node:
            candidate=Path(os.environ.get('LOCALAPPDATA',''))/'Programs/Microsoft VS Code/Code.exe'
            if candidate.is_file():node=str(candidate)
        if not node:self.skipTest('JavaScript runtime not installed')
        data=payload()
        for issue in data['issues']:issue['node']='05_VALIDACION_FEATURES / 06_SCORING'
        data['issues'][-1]['node']='06_SCORING'
        data['quality']=[dict(month=202003,strategy='main',node='07_PERSISTENCIA_SCORES',status='VALID',seconds=1),
                         dict(month=202003,strategy='base',node='06_SCORING',status='VALID',seconds=1)]
        with tempfile.TemporaryDirectory() as tmp:
            with patch('churn_pipeline.dashboard_interactive.load_data',return_value=data):
                render('unused',tmp,month=202003,official_strategy='main')
            target=Path(tmp)/'maintenance.md'
            target.write_text(tool.native_page((Path(tmp)/'data_science.html').read_text(encoding='utf-8'),'data_science'),encoding='utf-8')
            run=subprocess.run([node,str(project/'tests/quarto_dag_runtime.cjs'),str(target)],env=dict(os.environ,ELECTRON_RUN_AS_NODE='1'),capture_output=True,text=True,timeout=30)
            self.assertEqual(run.returncode,0,run.stdout+'\n'+run.stderr)

    def test_prepare_native_dashboard_preserves_interactivity_and_refuses_overwrite(self):
        import importlib.util
        project=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('build_quarto',project/'tools/build_quarto_dashboards.py')
        tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'input';output=Path(tmp)/'quarto'
            with patch('churn_pipeline.dashboard_interactive.load_data',return_value=payload()):
                render('unused',source,month=202003,official_strategy='main')
            result=tool.build(source,output,project/'templates/quarto')
            self.assertEqual(result['status'],'PREPARED')
            self.assertEqual(set(result['input_sha256']),{'negocio','data_science'})
            text=(output/'_generated/negocio.md').read_text(encoding='utf-8')
            self.assertIn('class="filterbar"',text)
            self.assertIn('<details class="methodology">',text)
            self.assertIn('Ganancia acumulada',text)
            self.assertIn('::: {.valuebox',text)
            self.assertIn('::: {.card',text)
            self.assertIn('const DATA=',text)
            self.assertIn("document.addEventListener('DOMContentLoaded', () => {",text)
            self.assertIn('cumulativechart',text)
            self.assertNotIn('{python}',text)
            maintenance=(output/'_generated/data_science.md').read_text(encoding='utf-8')
            self.assertIn('Mantenimiento',maintenance)
            self.assertIn('id="warningDetails"',maintenance)
            self.assertIn('id="quality"',maintenance)
            self.assertNotIn('id="gainchart"',maintenance)
            self.assertNotIn('id="distribution"',maintenance)
            self.assertNotIn('id="gain"',maintenance)
            with self.assertRaises(ValueError):tool.build(source,output,project/'templates/quarto')
