"""Etapa 24: el mes no pasa los 900 s. Las piezas chicas del reloj, sin modelos ni base."""
import os,time,unittest
from unittest.mock import patch

from churn_pipeline import demoras_prueba
from churn_pipeline import workflow as wf


class TestDelays(unittest.TestCase):
    def test_without_the_variable_nothing_waits(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(demoras_prueba.seconds('reentrenamiento'),0.0)
            self.assertEqual(demoras_prueba.wait('quarto'),0.0)

    def test_each_point_reads_its_own_seconds(self):
        with patch.dict(os.environ,{demoras_prueba.VARIABLE:'reentrenamiento=800, quarto=2.5'}):
            self.assertEqual(demoras_prueba.seconds('reentrenamiento'),800.0)
            self.assertEqual(demoras_prueba.seconds('quarto'),2.5)
            self.assertEqual(demoras_prueba.seconds('armado'),0.0)

    def test_unknown_point_is_an_error(self):
        with patch.dict(os.environ,{demoras_prueba.VARIABLE:'reentrenamento=800'}):
            with self.assertRaises(ValueError): demoras_prueba.seconds('reentrenamiento')


class ClosingBudget(unittest.TestCase):
    def test_reserve_covers_the_measured_closing(self):
        # Cierre medido en la VM: unos 24 s, más hasta 10 s para matar el reentrenamiento.
        self.assertGreaterEqual(wf.CLOSING_RESERVE_SECONDS,24+10+wf.PRESENTATION_TAIL_SECONDS)
        self.assertLess(wf.COMPARISON_MIN_SECONDS,wf.CLOSING_RESERVE_SECONDS)

    def backup(self):
        return dict(status='VALID',issues=[],published=dict(strategy='main'),
                    comparison=dict(strategy='otra',status='SCORED',error_type=None))

    def test_comparison_is_kept_with_time(self):
        scored=[dict(strategy='main'),dict(strategy='otra')]; backup=self.backup()
        wf.skip_comparison(scored,backup,time.monotonic()+60)
        self.assertEqual([r['strategy'] for r in scored],['main','otra']); self.assertEqual(backup['issues'],[])

    def test_comparison_is_dropped_without_time_and_the_official_stays(self):
        scored=[dict(strategy='main'),dict(strategy='otra')]; backup=self.backup()
        wf.skip_comparison(scored,backup,time.monotonic()+1)
        self.assertEqual([r['strategy'] for r in scored],['main'])
        self.assertEqual([i['code'] for i in backup['issues']],['COMPARISON_SKIPPED_NO_TIME'])
        self.assertEqual((backup['status'],backup['comparison']['status']),('VALID_WITH_WARNINGS','SKIPPED_NO_TIME'))

    def test_comparison_published_as_official_is_never_dropped(self):
        scored=[dict(strategy='otra')]; backup=dict(self.backup(),published=dict(strategy='otra'))
        wf.skip_comparison(scored,backup,time.monotonic()+1)
        self.assertEqual(scored,[dict(strategy='otra')]); self.assertEqual(backup['issues'],[])

    def test_build_wait_leaves_room_to_score_the_refreshed_official(self):
        import json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'manifest.json').write_text(json.dumps(dict(models=[{},{},{}])))
            until=wf.build_wait_until(810.0,dict(source='REFRESHED',release=tmp))
        self.assertEqual(until,810.0-3*wf.SECONDS_PER_SEED_FROM_TABLE-wf.PARTIAL_GRACE_SECONDS-wf.OFFICIAL_MARGIN_SECONDS)
        # Al terminar la espera (más la gracia), la cadena todavía puede puntuar las 3 semillas.
        left=900.0-(until+wf.PARTIAL_GRACE_SECONDS)-wf.CLOSING_RESERVE_SECONDS
        self.assertGreater(left,3*wf.SECONDS_PER_SEED_FROM_TABLE)

    def test_build_wait_runs_to_the_closing_without_a_refreshed_official(self):
        for source in ('PREVIOUS_REFRESH','STATIC'):
            self.assertEqual(wf.build_wait_until(810.0,dict(source=source,release='x')),810.0)


class ElasticPresentation(unittest.TestCase):
    plain={'negocio':{'path':'sin_quarto.html'}}

    def test_quarto_gets_what_is_left_minus_the_tail(self):
        seen=[]
        def fake(source,bundle,settings,remaining):
            seen.append(remaining); return {'negocio':{'path':'quarto.html'}},dict(status='RENDERED')
        with patch.object(wf,'render_presentation',side_effect=fake):
            pages,result=wf.presentation_or_plain('b',{},time.monotonic()+100,self.plain)
        self.assertEqual(result['status'],'RENDERED'); self.assertEqual(pages['negocio']['path'],'quarto.html')
        self.assertLessEqual(seen[0],100-wf.PRESENTATION_TAIL_SECONDS); self.assertGreater(seen[0],80)

    def test_no_time_skips_quarto(self):
        with patch.object(wf,'render_presentation',side_effect=AssertionError('no se llama')):
            pages,result=wf.presentation_or_plain('b',{},time.monotonic()+wf.PRESENTATION_TAIL_SECONDS+1,self.plain)
        self.assertEqual((pages,result['status']),(self.plain,'SKIPPED_NO_TIME'))

    def test_failed_quarto_falls_back_to_the_plain_pages(self):
        with patch.object(wf,'render_presentation',side_effect=RuntimeError('ruta privada')):
            pages,result=wf.presentation_or_plain('b',{},time.monotonic()+100,self.plain)
        self.assertEqual((pages,result['status'],result['error_type']),(self.plain,'FAILED','RuntimeError'))
        self.assertNotIn('ruta privada',str(result))

    def test_slow_quarto_is_cut_at_what_is_left(self):
        with patch.object(wf,'PRESENTATION_TAIL_SECONDS',0.1),patch.object(wf,'PRESENTATION_MIN_SECONDS',0.1),\
             patch.dict(os.environ,{demoras_prueba.VARIABLE:'quarto=60'}),\
             patch.object(wf,'render_presentation',side_effect=AssertionError('no llega')):
            t=time.monotonic()
            pages,result=wf.presentation_or_plain('b',{},time.monotonic()+1.5,self.plain)
        self.assertLess(time.monotonic()-t,3)
        self.assertEqual((pages,result['status'],result['error_type']),(self.plain,'FAILED','TimeoutError'))


if __name__=='__main__': unittest.main()
