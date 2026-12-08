"""Refresco mensual de MAIN (etapa 03): paquete, clase, columnas guardadas, respaldo."""
import hashlib, importlib.util, json, shutil, tempfile, unittest
from unittest.mock import patch
from pathlib import Path

import duckdb
from churn_pipeline.features import load_plan
from churn_pipeline.releases import canonical, digest, install, verify
from churn_pipeline import refresh as rf

PROJECT = Path(__file__).resolve().parents[1]
PLAN = PROJECT / 'config/features_b0.json'
NATIVE = importlib.util.find_spec('lightgbm') and importlib.util.find_spec('numpy')


def fake_release(folder, plan_path, *, training, scores_month=None, strategy='test_main'):
    data = json.loads(Path(plan_path).read_text(encoding='utf-8')); folder.mkdir(parents=True)
    tree = 'Tree=0\nnum_leaves=1\nnum_cat=0\nsplit_feature=\nsplit_gain=\nthreshold=\ndecision_type=\nleft_child=\nright_child=\nleaf_value=0\nleaf_weight=0\nleaf_count=1\ninternal_value=\ninternal_weight=\ninternal_count=\nis_linear=0\nshrinkage=1\n\n'
    names = data['columns']; model = folder / 'model_17.txt'
    model.write_text('tree\nversion=v4\nnum_class=1\nnum_tree_per_iteration=1\nlabel_index=0\nmax_feature_idx=' + str(len(names) - 1) + '\nobjective=binary sigmoid:1\nfeature_names=' + ' '.join(names) + '\nfeature_infos=' + ' '.join('none' for _ in names) + '\ntree_sizes=' + str(len(tree)) + '\n\n' + tree + 'end of trees\n', newline='\n')
    p = dict(schema_version=1, release_id=folder.name, strategy=strategy, training_months=training,
             source_months=sorted(set(training) | ({scores_month} if scores_month else set())), feature_plan=data,
             feature_plan_sha256=hashlib.sha256(canonical(data).encode()).hexdigest(), seeds=[17], num_boost_round=1,
             aggregation='arithmetic_mean', campaign_policy=None, environment=dict(lightgbm='4.7.0'),
             target=dict(positive=['BAJA+1', 'BAJA+2'], weight_baja2=3,
                         score_semantics='weighted_binary_score_not_calibrated_baja2_probability'))
    if scores_month: p['refresh'] = dict(scores_month=scores_month, window_months=len(training), label_rule=rf.LABEL_RULE)
    m = dict(p, status='TRAINED_NOT_ACTIVATED', training_signature=hashlib.sha256(canonical(p).encode()).hexdigest(),
             models=[dict(seed=17, file=model.name, sha256=digest(model), roundtrip_exact=True)])
    (folder / 'manifest.json').write_text(json.dumps(m))
    return folder


class ReleaseRuleTests(unittest.TestCase):
    def test_months_and_window(self):
        self.assertEqual(rf.shift_month(202001, -2), 201911)
        self.assertEqual(rf.shift_month(201912, 1), 202001)
        self.assertEqual(rf.window(202007, 4), [202002, 202003, 202004, 202005])
        self.assertEqual(rf.window(201908, 4), [201903, 201904, 201905, 201906])

    def test_refresh_release_accepts_up_to_t_minus_2_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ok = fake_release(tmp / 'refresco-202007-a', PLAN, training=[202002, 202003, 202004, 202005], scores_month=202007)
            self.assertEqual(verify(ok, PLAN)['refresh']['scores_month'], 202007)
            late = fake_release(tmp / 'refresco-202007-b', PLAN, training=[202003, 202004, 202005, 202006], scores_month=202007)
            with self.assertRaises(ValueError): verify(late, PLAN)
            static_2020 = fake_release(tmp / 'estatico-2020', PLAN, training=[202001])
            with self.assertRaises(ValueError): verify(static_2020, PLAN)


def synthetic_db(path, months, clients=4000, seed=7):
    """Base mínima para la clase: core.clientes_mes y ops.ingestions, con bajas al azar."""
    import numpy as np
    rng = np.random.default_rng(seed); alive = set(range(1, clients + 1)); nxt = clients + 1
    db = duckdb.connect(str(path))
    db.execute('CREATE SCHEMA core; CREATE SCHEMA ops')
    db.execute('CREATE TABLE core.clientes_mes (foto_mes INTEGER, numero_de_cliente BIGINT)')
    db.execute('CREATE TABLE ops.ingestions (month INTEGER, rows BIGINT, input_sha256 VARCHAR, schema_sha256 VARCHAR)')
    per_month = {}
    for m in months:
        ids = sorted(alive); per_month[m] = np.array(ids, dtype=np.int64)
        db.executemany('INSERT INTO core.clientes_mes VALUES (?, ?)', [(m, i) for i in ids])
        db.execute('INSERT INTO ops.ingestions VALUES (?, ?, ?, ?)', [m, len(ids), hashlib.sha256(str(m).encode()).hexdigest(), 's'])
        alive -= {i for i in ids if rng.random() < 0.05}
        alive |= set(range(nxt, nxt + 40)); nxt += 40
    db.close()
    return per_month


@unittest.skipUnless(NATIVE, 'Requires native inference extra')
class RefreshTrainingTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        self.tmp = Path(tempfile.mkdtemp()); self.root = self.tmp / 'root'; (self.root / 'state').mkdir(parents=True)
        self.db = self.root / 'state/churn.duckdb'
        self.months = [202001, 202002, 202003, 202004, 202005, 202006]
        self.ids = synthetic_db(self.db, self.months)
        self.plan = load_plan(PLAN)
        con = duckdb.connect(str(self.db), read_only=True)
        self.ingestions = {m: rf._ingestions(con, m) for m in self.months}
        con.close()
        rng = np.random.default_rng(3)
        for m in (202001, 202002, 202003):
            ids = self.ids[m]
            sink = rf.MatrixSink(self.root, m, self.plan, len(ids))
            x = rng.normal(size=(len(ids), len(self.plan.columns))).astype(np.float32)
            x[::7, 5] = np.nan
            for start in range(0, len(ids), 300):
                sink.add(ids[start:start + 300], x[start:start + 300])
            sink.save(self.ingestions[m])
        self.static = fake_release(self.tmp / 'estatico', PLAN, training=[201903], strategy='test_main')
        self.cfg = dict(strategies=[dict(id='test_main', plan=str(PLAN), release=str(self.static), comparison_only=False)],
                        refresh=rf.validate_config(dict(strategy='test_main', window_months=2, seeds=2, num_boost_round=3,
                                                        threads=2, max_seconds=300), [dict(id='test_main', comparison_only=False)], 'test_main'))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_labels_follow_presence_in_next_two_months(self):
        con = duckdb.connect(str(self.db), read_only=True)
        y = rf.labels(con, 202002, self.ids[202002])
        with self.assertRaises(ValueError): rf.labels(con, 202005, self.ids[202005])   # 202007 no está cargado
        con.close()
        nxt, nxt2 = set(self.ids[202003].tolist()), set(self.ids[202004].tolist())
        expected = ['BAJA+1' if i not in nxt else 'BAJA+2' if i not in nxt2 else 'CONTINUA' for i in self.ids[202002].tolist()]
        self.assertEqual(y.tolist(), expected)

    def test_saved_columns_are_verified_against_the_database(self):
        con = duckdb.connect(str(self.db))
        ids, matrix, meta = rf.load_matrix(con, self.root, self.plan, 202002)
        self.assertEqual(matrix.shape, (len(self.ids[202002]), len(self.plan.columns)))
        con.execute("UPDATE ops.ingestions SET input_sha256='otro' WHERE month=202001")
        with self.assertRaises(ValueError): rf.load_matrix(con, self.root, self.plan, 202002)
        con.close()

    def test_train_is_deterministic_and_installs_a_valid_t_minus_2_package(self):
        a = rf.train_package(self.db, self.root, 202005, str(PLAN), self.cfg['refresh'], 'test_main', self.tmp / 'a')
        b = rf.train_package(self.db, self.root, 202005, str(PLAN), self.cfg['refresh'], 'test_main', self.tmp / 'b')
        self.assertEqual(a, b)
        ma, mb = (json.loads((self.tmp / x / 'manifest.json').read_text()) for x in 'ab')
        self.assertEqual([m['sha256'] for m in ma['models']], [m['sha256'] for m in mb['models']])
        self.assertEqual(ma['training_months'], [202002, 202003])
        self.assertEqual(ma['seeds'], rf.FIRST_SEEDS[:2])
        installed = install(self.tmp / 'a', self.root, PLAN)
        self.assertEqual(verify(installed, PLAN)['refresh']['scores_month'], 202005)

    # ---------------------------------------------------------------- etapa 30
    def drop_clients(self, month, share):
        """A `month` le falta una parte de sus clientes, como si el archivo hubiera llegado incompleto."""
        con = duckdb.connect(str(self.db))
        ids = self.ids[month][::max(1, round(1 / share))].tolist()
        con.execute(f'DELETE FROM core.clientes_mes WHERE foto_mes=? AND numero_de_cliente IN ({",".join(map(str, ids))})', [month])
        con.execute('UPDATE ops.ingestions SET rows=rows-? WHERE month=?', [len(ids), month])
        con.close()

    def save_202004(self):
        """Las columnas de 202004, para una ventana de 4 meses que puntúa 202006."""
        np = self.np
        ids = self.ids[202004]
        sink = rf.MatrixSink(self.root, 202004, self.plan, len(ids))
        sink.add(ids, np.random.default_rng(4).normal(size=(len(ids), len(self.plan.columns))).astype(np.float32))
        sink.save(self.ingestions[202004])

    def train(self, name, month=202005, **changes):
        refresh = dict(self.cfg['refresh'], **changes)
        rf.train_package(self.db, self.root, month, str(PLAN), refresh, 'test_main', self.tmp / name)
        return (json.loads((self.tmp / name / 'manifest.json').read_text()),
                json.loads((self.tmp / name / rf.LABEL_CHECK_FILE).read_text()))

    def test_check_labels_keeps_months_up_to_the_rate(self):
        np = self.np
        parts = [(m, None, None, np.array(c), None) for m, c in (
            (1, ['CONTINUA'] * 98 + ['BAJA+1', 'BAJA+2']), (2, ['CONTINUA'] * 97 + ['BAJA+2'] * 3), (3, []))]
        kept, check = rf.check_labels(parts, 0.02)
        self.assertEqual([p[0] for p in kept], [1, 3])
        self.assertEqual([(c['positives'], c['positive_rate'], c['suspect'], c['excluded']) for c in check],
                         [(2, 0.02, False, False), (3, 0.03, True, True), (0, 0.0, False, False)])
        self.assertEqual([p[0] for p in rf.check_labels(parts, None)[0]], [1, 2, 3])
        # Solo aviso: el mes sospechoso se entrena igual.
        kept, check = rf.check_labels(parts, None, warn_rate=0.02)
        self.assertEqual([p[0] for p in kept], [1, 2, 3])
        self.assertEqual([(c['suspect'], c['excluded']) for c in check], [(False, False), (True, False), (False, False)])

    def test_threshold_is_validated(self):
        base = dict(strategy='test_main')
        strategies = [dict(id='test_main', comparison_only=False)]
        self.assertIsNone(rf.validate_config(base, strategies, 'test_main')['max_positive_rate'])
        self.assertEqual(rf.validate_config(dict(base, max_positive_rate=0.0176), strategies, 'test_main')['max_positive_rate'], 0.0176)
        self.assertIsNone(rf.validate_config(base, strategies, 'test_main')['exclude_positive_rate'])
        for key in ('max_positive_rate', 'exclude_positive_rate'):
            for bad in (0, 1, -0.1, '0.02', True):
                with self.assertRaises(ValueError):
                    rf.validate_config(dict(base, **{key: bad}), strategies, 'test_main')
        with self.assertRaises(ValueError):   # sacar el mes desde menos que el aviso no tiene sentido
            rf.validate_config(dict(base, max_positive_rate=0.1, exclude_positive_rate=0.05), strategies, 'test_main')

    def test_normal_months_train_the_same_package_with_the_check(self):
        # Las bajas de la base sintética son ~10 % por mes: con un umbral de 20 % no se activa.
        before, _ = self.train('sin', window_months=3)
        after, check = self.train('con', window_months=3, max_positive_rate=0.2, exclude_positive_rate=0.2)
        self.assertEqual(after['release_id'], before['release_id'])
        self.assertEqual([m['sha256'] for m in after['models']], [m['sha256'] for m in before['models']])
        self.assertEqual(after['training_months'], [202001, 202002, 202003])
        self.assertNotIn('excluded_months', after['refresh'])
        self.assertFalse(any(c['excluded'] for c in check['months']))

    def test_month_with_missing_clients_leaves_its_two_label_months_out(self):
        # A 202005 le falta un 25 % de los clientes: la clase de 202003 (BAJA+2) y la de 202004
        # (BAJA+1) se llenan de bajas falsas. Las de 202001 y 202002 no dependen de 202005.
        self.save_202004(); self.drop_clients(202005, 0.25)
        manifest, check = self.train('roto', month=202006, window_months=4, exclude_positive_rate=0.2)
        self.assertEqual(manifest['training_months'], [202001, 202002])
        self.assertEqual(manifest['refresh']['excluded_months'], [202003, 202004])
        self.assertEqual(manifest['training_rows'], len(self.ids[202001]) + len(self.ids[202002]))
        self.assertEqual([c['excluded'] for c in check['months']], [False, False, True, True])
        self.assertGreater(check['months'][2]['positive_rate'], 0.2)
        installed = install(self.tmp / 'roto', self.root, PLAN)
        self.assertEqual(verify(installed, PLAN)['training_months'], [202001, 202002])
        # Sin el control, esas bajas falsas se entrenan.
        unchecked, _ = self.train('sin_control', month=202006, window_months=4)
        self.assertEqual(unchecked['training_months'], [202001, 202002, 202003, 202004])

    def test_run_refresh_reports_the_excluded_month_and_falls_back_if_none_is_left(self):
        self.save_202004(); self.drop_clients(202005, 0.25)
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], window_months=4, exclude_positive_rate=0.2))
        report, error = rf.run_refresh(self.db, self.root, 202006, cfg)
        self.assertIsNone(error)
        self.assertEqual((report['source'], report['status']), ('REFRESHED', 'VALID_WITH_WARNINGS'))
        self.assertEqual(report['training_months'], [202001, 202002])
        self.assertEqual(report['excluded_months'], [202003, 202004])
        self.assertEqual([i['code'] for i in report['issues']], ['REFRESH_MONTH_LABELS_EXCLUDED'])
        self.assertEqual(report['issues'][0]['count'], 2)
        # Con la ventana de 2 meses (202003 y 202004) no queda ninguno: respaldo, con los dos avisos.
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], exclude_positive_rate=0.2))
        report, error = rf.run_refresh(self.db, self.root, 202006, cfg)
        self.assertIsInstance(error, RuntimeError)   # el hijo termina con error; el motivo queda en el control
        self.assertEqual(report['source'], 'STATIC')   # el reentrenado de 202006 no sirve para 202006
        self.assertEqual([i['code'] for i in report['issues']],
                         ['REFRESH_FAILED_FALLBACK_STATIC', 'REFRESH_MONTH_LABELS_EXCLUDED'])

    def test_warning_only_trains_every_month_and_reports_the_suspects(self):
        # Solo aviso: con las bajas falsas, el paquete es el mismo que sin control, y el reporte marca los meses.
        self.save_202004(); self.drop_clients(202005, 0.25)
        plain, _ = self.train('sin_control', month=202006, window_months=4)
        warned, check = self.train('aviso', month=202006, window_months=4, max_positive_rate=0.2)
        self.assertEqual(warned['release_id'], plain['release_id'])
        self.assertEqual([m['sha256'] for m in warned['models']], [m['sha256'] for m in plain['models']])
        self.assertEqual([(c['suspect'], c['excluded']) for c in check['months']],
                         [(False, False), (False, False), (True, False), (True, False)])
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], window_months=4, max_positive_rate=0.2))
        report, error = rf.run_refresh(self.db, self.root, 202006, cfg)
        self.assertIsNone(error)
        self.assertEqual((report['source'], report['status']), ('REFRESHED', 'VALID_WITH_WARNINGS'))
        self.assertEqual(report['training_months'], [202001, 202002, 202003, 202004])
        self.assertEqual(report['suspect_months'], [202003, 202004])
        self.assertNotIn('excluded_months', report)
        self.assertEqual([(i['code'], i['count']) for i in report['issues']], [('REFRESH_MONTH_LABELS_SUSPECT', 2)])

    def test_contract_changes_only_with_the_check(self):
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], max_seconds=1))
        plain, _ = rf.run_refresh(self.db, self.root, 202005, cfg)
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], max_seconds=1, max_positive_rate=0.2))
        checked, _ = rf.run_refresh(self.db, self.root, 202005, cfg)
        expected = hashlib.sha256(canonical(dict(window_months=2, seeds=2, label_rule=rf.LABEL_RULE,
                                                 num_boost_round=3)).encode()).hexdigest()
        self.assertEqual(plain['contract_sha256'], expected)   # sin control, el contrato de antes
        self.assertNotEqual(checked['contract_sha256'], expected)

    def test_passive_waiting_trains_the_same_package(self):
        # Etapa 22: OMP_WAIT_POLICY=PASSIVE cambia cómo esperan los hilos, no el modelo.
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], threads=2))
        huellas = lambda r: [m['sha256'] for m in json.loads((Path(r['release']) / 'manifest.json').read_text())['models']]
        a, _ = rf.run_refresh(self.db, self.root, 202005, cfg)
        huellas_a = huellas(a); shutil.rmtree(a['release'])
        b, _ = rf.run_refresh(self.db, self.root, 202005, cfg, passive=True)
        self.assertEqual((a['source'], b['source']), ('REFRESHED', 'REFRESHED'))
        self.assertEqual(a['release_id'], b['release_id'])
        self.assertEqual(huellas(b), huellas_a)

    def test_run_refresh_installs_then_falls_back_to_previous_then_static(self):
        report, error = rf.run_refresh(self.db, self.root, 202005, self.cfg)
        self.assertIsNone(error, report)
        self.assertEqual(report['source'], 'REFRESHED'); self.assertEqual(report['status'], 'VALID')
        self.assertEqual(report['training_months'], [202002, 202003])
        # 202006 necesita las columnas de 202004, que no están: usa el refresco anterior.
        report, error = rf.run_refresh(self.db, self.root, 202006, self.cfg)
        self.assertIsInstance(error, Exception)
        self.assertEqual(report['source'], 'PREVIOUS_REFRESH')
        self.assertTrue(report['release_id'].startswith('refresco-202005-'))
        self.assertEqual(report['issues'][0]['code'], 'REFRESH_FAILED_FALLBACK_PREVIOUS_REFRESH')
        # 202003 necesita 201912 (no guardado) y no hay refrescos anteriores: el estático.
        report, _ = rf.run_refresh(self.db, self.root, 202003, self.cfg)
        self.assertEqual(report['source'], 'STATIC'); self.assertEqual(report['release'], str(self.static))

    def test_timeout_falls_back_and_leaves_no_partial_package(self):
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], max_seconds=1, num_boost_round=5000))
        report, error = rf.run_refresh(self.db, self.root, 202005, cfg)
        self.assertIsInstance(error, TimeoutError)
        self.assertEqual(report['source'], 'STATIC')
        self.assertEqual(list((self.root / 'artifacts/models/refresh_work').iterdir()), [])
        self.assertEqual(list((self.root / 'artifacts/models/releases').glob('refresco-*')) if (self.root / 'artifacts/models/releases').exists() else [], [])

    def test_month_clock_cuts_the_refresh_before_its_own_cap(self):
        # Etapa 24: el tope propio es de 300 s, pero al mes le quedan 2 s antes del cierre.
        import time
        cfg = dict(self.cfg, refresh=dict(self.cfg['refresh'], num_boost_round=5000))
        t = time.monotonic()
        report, error = rf.run_refresh(self.db, self.root, 202005, cfg, deadline=time.monotonic() + 2)
        self.assertLess(time.monotonic() - t, 30)
        self.assertIsInstance(error, TimeoutError)
        self.assertEqual(report['source'], 'STATIC')
        self.assertTrue(report['limit_from_month_clock']); self.assertLessEqual(report['limit_seconds'], 2)
        self.assertEqual([i['code'] for i in report['issues']], ['REFRESH_FAILED_FALLBACK_STATIC', 'REFRESH_CUT_MONTH_TIME'])
        self.assertEqual(list((self.root / 'artifacts/models/refresh_work').iterdir()), [])

    def test_no_time_left_does_not_start_the_refresh(self):
        import time
        with patch('multiprocessing.context.SpawnContext.Process', side_effect=AssertionError('no tiene que arrancar')):
            report, error = rf.run_refresh(self.db, self.root, 202005, self.cfg, deadline=time.monotonic() - 1)
        self.assertIsInstance(error, TimeoutError)
        self.assertEqual((report['source'], report['limit_seconds']), ('STATIC', 0.0))
        self.assertIn('REFRESH_CUT_MONTH_TIME', [i['code'] for i in report['issues']])

    def test_own_cap_still_rules_when_the_month_has_time(self):
        import time
        self.assertEqual(rf.refresh_limit(300, None), (300.0, False))
        self.assertEqual(rf.refresh_limit(300, 1000.0, now=100.0), (300.0, False))
        self.assertEqual(rf.refresh_limit(900, 1000.0, now=100.0), (900.0, False))
        self.assertEqual(rf.refresh_limit(900, 800.0, now=50.0), (750.0, True))   # producción: arranque a los 50 s
        self.assertEqual(rf.refresh_limit(900, 800.0, now=900.0), (0.0, True))

    def test_prune_keeps_only_months_that_still_enter_a_window(self):
        ids = self.ids[202004]
        sink = rf.MatrixSink(self.root, 202004, self.plan, len(ids), prune_before=202003)
        sink.add(ids, self.np.zeros((len(ids), len(self.plan.columns)), dtype=self.np.float32))
        self.assertEqual(sink.save(self.ingestions[202004])['pruned'], [202001, 202002])
        self.assertEqual(sorted(int(p.stem) for p in rf.matrix_dir(self.root, self.plan.sha256).glob('*.json')), [202003, 202004])


@unittest.skipUnless(NATIVE, 'Requires native inference extra')
class RefreshWorkflowTests(unittest.TestCase):
    def test_month_with_refresh_falls_back_publishes_and_saves_its_columns(self):
        self.exercise(parallel=False)

    def test_same_in_parallel_like_production(self):
        self.exercise(parallel=True)

    def exercise(self, parallel):
        import csv, io
        from contextlib import redirect_stdout, redirect_stderr
        from churn_pipeline.cli import main
        from churn_pipeline.workflow import process_month, verify_publication
        def command(args):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err): code = main(args)
            self.assertEqual(code, 0, err.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = dict(mode='END_TO_END_TRIAL', official_strategy='test_main', schema=str(PROJECT / 'config/validation.json'),
                       policy=str(PROJECT / 'config/send_main_legacy_trial.json'), parallel=parallel, worker_threads=1,
                       timeout_seconds=900, strategies=[
                           dict(id='test_main', comparison_only=False, plan=str(PLAN),
                                release=str(fake_release(root / 'estatico-main', PLAN, training=[201903], strategy='test_main'))),
                           dict(id='test_base', comparison_only=True, plan=str(PLAN),
                                release=str(fake_release(root / 'base', PLAN, training=[201903], strategy='test_base')))],
                       refresh=dict(strategy='test_main', window_months=1, seeds=1, num_boost_round=2, threads=1, max_seconds=120))
            config = root / 'workflow.json'; config.write_text(json.dumps(cfg))
            command(['inicializar-bd', '--root', str(root)])
            fixture = json.loads((PROJECT / 'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
            inbox = root / 'inbox'; inbox.mkdir()
            for month in (201911, 201912, 202001):
                rows = [r for r in fixture['input_rows'] if r['foto_mes'] == month]
                file = inbox / f'{month}.csv'
                with file.open('w', newline='') as f:
                    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
                if month < 202001:
                    command(['cargar', str(file), '--root', str(root), '--engine', 'duckdb', '--schema', cfg['schema']])
            result = process_month(file, root, config)
            self.assertEqual(result['status'], 'TRIAL_COMPLETED')
            # No hay columnas guardadas de 201911: el refresco cae al estático y el mes se publica igual.
            self.assertEqual(result['refresh']['source'], 'STATIC')
            self.assertEqual(result['refresh']['release_id'], 'estatico-main')
            self.assertTrue((root / 'output/churn_202001.csv').exists())
            verify_publication(result['receipt_path'])
            # MAIN guardó las columnas de 202001 mientras lo puntuaba.
            self.assertEqual(result['matrix_cache'][0]['strategy'], 'test_main')
            self.assertTrue(result['matrix_cache'][0]['saved'])
            con = duckdb.connect(str(root / 'state/churn.duckdb'), read_only=True)
            ids, matrix, meta = rf.load_matrix(con, root, load_plan(PLAN), 202001)
            nodes = [r[0] for r in con.execute("SELECT node FROM ops.validation_runs WHERE month=202001").fetchall()]
            con.close()
            self.assertEqual(ids.tolist(), sorted(r['numero_de_cliente'] for r in fixture['input_rows'] if r['foto_mes'] == 202001))
            self.assertEqual(matrix.shape, (3, len(load_plan(PLAN).columns)))
            self.assertIn(rf.REFRESH_NODE, nodes)



def trained_release(folder, plan_path, *, strategy, seed, broken=False, scores_month=None):
    """Release con un LightGBM chico entrenado al azar: puntajes que varían entre clientes.

    broken=True: el manifiesto declara más árboles de los que tiene el modelo. Pasa `verify` (y el
    respaldo lo puede elegir), pero no carga al puntuar (etapa 23). scores_month: un reentrenado
    instalado para ese mes, con clase hasta t-2."""
    import lightgbm as lgb
    import numpy as np
    data = json.loads(Path(plan_path).read_text(encoding='utf-8')); folder.mkdir(parents=True)
    names = data['columns']; rng = np.random.default_rng(seed)
    x = rng.normal(size=(400, len(names))); y = (rng.random(400) < 0.3).astype(int)
    booster = lgb.train(dict(objective='binary', num_leaves=4, min_data_in_leaf=5, verbose=-1, num_threads=1,
                             deterministic=True, seed=seed, feature_pre_filter=False),
                        lgb.Dataset(x, y, feature_name=names), num_boost_round=3)
    model = folder / 'model_17.txt'; booster.save_model(str(model))
    training = [rf.shift_month(scores_month, -2)] if scores_month else [201903]
    p = dict(schema_version=1, release_id=folder.name, strategy=strategy, training_months=training,
             source_months=sorted(set(training) | ({scores_month} if scores_month else set())), feature_plan=data,
             feature_plan_sha256=hashlib.sha256(canonical(data).encode()).hexdigest(), seeds=[17],
             num_boost_round=4 if broken else 3,
             aggregation='arithmetic_mean', campaign_policy=None, environment=dict(lightgbm=lgb.__version__),
             target=dict(positive=['BAJA+1', 'BAJA+2'], weight_baja2=3,
                         score_semantics='weighted_binary_score_not_calibrated_baja2_probability'))
    if scores_month: p['refresh'] = dict(scores_month=scores_month, window_months=1, label_rule=rf.LABEL_RULE)
    m = dict(p, status='TRAINED_NOT_ACTIVATED', training_signature=hashlib.sha256(canonical(p).encode()).hexdigest(),
             models=[dict(seed=17, file=model.name, sha256=digest(model), roundtrip_exact=True)])
    (folder / 'manifest.json').write_text(json.dumps(m))
    return folder


@unittest.skipUnless(NATIVE, 'Requires lightgbm and numpy')
class SharedMatrixWorkflowTests(unittest.TestCase):
    """Etapas 22 y 23: mientras se reentrena la oficial, el armado arma las columnas, escribe el CSV
    provisorio y puntúa la comparación; la oficial puntúa con su cadena de respaldo. Sin fallas,
    los mismos puntajes, campañas y CSV que antes. Con una falla, el mes publica igual."""

    def month(self, *, parallel, shared, patches=(), prepare=None, expect=None, timeout=900, delays=None):
        import csv, io, os
        from contextlib import ExitStack, redirect_stdout, redirect_stderr
        from churn_pipeline.cli import main
        from churn_pipeline.workflow import process_month
        def command(args):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err): code = main(args)
            self.assertEqual(code, 0, err.getvalue())
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); root = Path(tmp.name)
        cfg = dict(mode='END_TO_END_TRIAL', official_strategy='test_main', schema=str(PROJECT / 'config/validation.json'),
                   policy=str(PROJECT / 'config/send_main_legacy_trial.json'), parallel=parallel, worker_threads=1,
                   timeout_seconds=timeout, shared_matrix=shared, strategies=[
                       dict(id='test_main', comparison_only=False, plan=str(PLAN),
                            release=str(trained_release(root / 'estatico-main', PLAN, strategy='test_main', seed=1))),
                       dict(id='test_base', comparison_only=True, plan=str(PLAN),
                            release=str(trained_release(root / 'base', PLAN, strategy='test_base', seed=2)))],
                   refresh=dict(strategy='test_main', window_months=1, seeds=1, num_boost_round=2, threads=1, max_seconds=120))
        if prepare: prepare(root, cfg)
        config = root / 'workflow.json'; config.write_text(json.dumps(cfg))
        command(['inicializar-bd', '--root', str(root)])
        fixture = json.loads((PROJECT / 'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
        inbox = root / 'inbox'; inbox.mkdir()
        for month in (201911, 201912, 202001):
            rows = [r for r in fixture['input_rows'] if r['foto_mes'] == month]
            file = inbox / f'{month}.csv'
            with file.open('w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
            if month < 202001:
                command(['cargar', str(file), '--root', str(root), '--engine', 'duckdb', '--schema', cfg['schema']])
        with ExitStack() as stack:
            for target, effect in patches: stack.enter_context(patch(target, side_effect=effect))
            if delays: stack.enter_context(patch.dict(os.environ, {'CHURN_DEMORA_PRUEBA': delays}))   # etapa 24
            if expect:
                with self.assertRaises(expect): process_month(file, root, config)
                return None, root, None, None, None
            result = process_month(file, root, config)
        scores = {f.parent.parent.name: f.read_bytes() for f in (root / 'artifacts/scores').glob('*/202001/*.csv')}
        campaigns = {Path(c['output']).name: Path(c['output']).read_bytes() for c in result['campaigns']}
        return result, root, scores, campaigns, (root / 'output/churn_202001.csv').read_bytes()

    def delivered(self, root):
        con = duckdb.connect(str(root / 'state/churn.duckdb'), read_only=True)
        rows = con.execute('SELECT strategy, is_official FROM core.delivery_campaigns WHERE month=202001 ORDER BY strategy').fetchall()
        con.close()
        return rows

    def assert_same_as_before(self, parallel, patches=(), mode='PROVISIONAL', issues=()):
        before = self.month(parallel=parallel, shared=False)
        now = self.month(parallel=parallel, shared=True, patches=patches)
        self.assertEqual(before[0]['status'], 'TRIAL_COMPLETED'); self.assertEqual(now[0]['status'], 'TRIAL_COMPLETED')
        self.assertEqual(sorted(now[2]), ['base', 'estatico-main'])
        self.assertGreater(len(set(now[2]['estatico-main'].splitlines()[1:])), 1)   # los puntajes varían
        self.assertEqual(now[2], before[2])     # puntajes de los dos modelos, byte a byte
        self.assertEqual(now[3], before[3])     # campañas
        self.assertEqual(now[4], before[4])     # CSV para marketing
        self.assertEqual(now[0]['strategies'], before[0]['strategies'])
        self.assertEqual(now[0]['refresh']['source'], 'STATIC')
        # La tabla se guarda una vez, a nombre de la oficial, como antes.
        self.assertEqual([c['strategy'] for c in now[0]['matrix_cache']], ['test_main'])
        self.assertTrue(now[0]['matrix_cache'][0]['saved'])
        con = duckdb.connect(str(now[1] / 'state/churn.duckdb'), read_only=True)
        nodes = [r[0] for r in con.execute("SELECT node FROM ops.validation_runs WHERE month=202001").fetchall()]
        reports = {r[0]: json.loads(r[1]) for r in con.execute(
            "SELECT run_id, report_json FROM ops.validation_runs WHERE month=202001 AND node='06_SCORING'").fetchall()}
        con.close()
        self.assertEqual(nodes.count(rf.REFRESH_NODE), 1)
        self.assertEqual(nodes.count('06P_PROVISORIO'), 1)
        official = next(r for k, r in reports.items() if k.endswith('test_main_scores'))
        self.assertEqual(official['matrix_source']['mode'], mode)
        self.assertNotIn('_matrix_validation', json.dumps(reports))
        self.assertEqual([i['code'] for i in now[0]['backup']['issues']], list(issues))
        self.assertEqual(now[0]['published'], dict(strategy='test_main', release_id='estatico-main', source='STATIC'))
        self.assertEqual(self.delivered(now[1]), [('test_base', False), ('test_main', True)])
        # Con el .ready.json, el marcador del provisorio ya no está.
        self.assertTrue((now[1] / 'output/churn_202001.ready.json').exists())
        self.assertFalse((now[1] / 'output/churn_202001.provisorio.json').exists())
        return now

    def test_serial_same_outputs_as_before(self):
        now = self.assert_same_as_before(parallel=False)
        self.assertEqual(now[0]['backup']['provisional']['status'], 'WRITTEN')
        self.assertEqual(now[0]['backup']['provisional']['source'], 'STATIC')

    def test_parallel_same_outputs_as_before(self):
        self.assert_same_as_before(parallel=True)

    def test_unreadable_matrix_uses_the_provisional(self):
        # El reentrenamiento cayó al fijo, que es el paquete del provisorio: se reusa, sin leer la tabla.
        self.assert_same_as_before(parallel=True, patches=[('churn_pipeline.refresh.load_matrix', OSError('disco'))])

    def test_unreadable_matrix_without_provisional_scores_the_official_as_before(self):
        failed = lambda *a, **k: dict(status='FAILED', error_type='OSError', seconds=0.0)
        now = self.assert_same_as_before(parallel=False, mode='OWN', issues=['PROVISIONAL_FAILED'], patches=[
            ('churn_pipeline.refresh.load_matrix', OSError('disco')), ('churn_pipeline.workflow.write_provisional', failed)])
        self.assertEqual(now[0]['backup']['chain'][0]['table_error'], 'OSError')

    def test_provisional_is_written_first_and_equals_the_campaign(self):
        # Con 2 envíos sobre 3 clientes, la regla de envíos importa. El provisorio (el fijo) tiene que
        # salir byte a byte igual a la campaña oficial, que en este caso usa el mismo paquete.
        from churn_pipeline import workflow as wf
        real, seen = wf.publish_list, []
        def capture(root, month, source, run_id):
            seen.append(((root / f'output/churn_{month}.csv').read_bytes(),
                         json.loads((root / f'output/churn_{month}.provisorio.json').read_text())))
            return real(root, month, source, run_id)
        def two_sends(root, cfg):
            policy = json.loads((PROJECT / 'config/send_main_legacy_trial.json').read_text())
            policy.update(policy_id='test-top2', contact_limit=2)
            (root / 'policy.json').write_text(json.dumps(policy)); cfg['policy'] = str(root / 'policy.json')
        result, root, scores, campaigns, marketing = self.month(parallel=False, shared=True, prepare=two_sends,
                                                                patches=[('churn_pipeline.workflow.publish_list', capture)])
        provisional, marker = seen[0]
        self.assertEqual(marker['state'], 'PROVISIONAL'); self.assertEqual(marker['release_id'], 'estatico-main')
        self.assertEqual(provisional, marketing)
        self.assertEqual(provisional, campaigns['test_main.csv'])
        self.assertEqual([r.split(b',')[2] for r in provisional.splitlines()[1:]].count(b'1'), 2)

    def test_failed_comparison_publishes_the_official_alone(self):
        from churn_pipeline.workflow import score_matrix
        def fail_comparison(ids, matrix, month, plan, predictor, output, **kw):
            if predictor.manifest['strategy'] == 'test_base': raise RuntimeError('falla al puntuar')
            return score_matrix(ids, matrix, month, plan, predictor, output, **kw)
        self.assert_official_alone(parallel=False, patches=[('churn_pipeline.workflow.score_matrix', fail_comparison)])

    def test_broken_comparison_release_publishes_the_official_alone(self):
        def broken_base(root, cfg):
            cfg['strategies'][1]['release'] = str(trained_release(root / 'base-rota', PLAN, strategy='test_base', seed=2, broken=True))
        self.assert_official_alone(parallel=True, prepare=broken_base)

    def assert_official_alone(self, **kw):
        before = self.month(parallel=kw['parallel'], shared=False)
        now = self.month(shared=True, **kw)
        self.assertEqual(now[0]['status'], 'TRIAL_COMPLETED')
        self.assertEqual(now[0]['strategies'], ['test_main'])
        self.assertEqual(now[2]['estatico-main'], before[2]['estatico-main'])
        self.assertEqual(now[4], before[4])
        self.assertEqual([i['code'] for i in now[0]['backup']['issues']], ['COMPARISON_FAILED'])
        self.assertEqual(now[0]['backup']['comparison']['status'], 'FAILED')
        self.assertEqual(self.delivered(now[1]), [('test_main', True)])
        return now

    def test_failed_build_scores_the_official_on_its_own(self):
        now = self.month(parallel=False, shared=True, patches=[('churn_pipeline.workflow.build_worker', RuntimeError('cliente 123'))])
        self.assertEqual(now[0]['status'], 'TRIAL_COMPLETED'); self.assertEqual(now[0]['strategies'], ['test_main'])
        self.assertEqual(now[0]['backup']['chain'][0]['mode'], 'OWN')
        self.assertEqual(now[0]['backup']['build'], dict(status='FAILED', error_type='RuntimeError', seconds=None, matrix_saved=False))
        self.assertEqual(sorted(i['code'] for i in now[0]['backup']['issues']), ['COMPARISON_FAILED', 'PROVISIONAL_FAILED'])
        self.assertNotIn('cliente 123', json.dumps(now[0]))

    def refreshed_but_broken(self, root, cfg, *, previous_broken):
        """Un reentrenado anterior instalado (201912) y un reentrenado del mes que no carga."""
        releases = root / 'artifacts/models/releases'
        trained_release(releases / 'refresco-201912-test', PLAN, strategy='test_main', seed=3, scores_month=201912,
                        broken=previous_broken)
        self.broken_now = trained_release(releases / 'refresco-202001-rota', PLAN, strategy='test_main', seed=4,
                                          scores_month=202001, broken=True)

    def fake_refresh(self, db, root, month, cfg, **kw):
        return dict(month=month, strategy='test_main', status='VALID', passed=True, issues=[], source='REFRESHED',
                    release=str(self.broken_now), release_id=self.broken_now.name, seconds=0.1,
                    training_months=[201911], contract_sha256='0' * 64), None

    def test_failed_refreshed_package_publishes_the_previous_one(self):
        now = self.month(parallel=True, shared=True, prepare=lambda r, c: self.refreshed_but_broken(r, c, previous_broken=False),
                         patches=[('churn_pipeline.refresh.run_refresh', self.fake_refresh)])
        self.assertEqual(now[0]['status'], 'TRIAL_COMPLETED')
        self.assertEqual(now[0]['published'], dict(strategy='test_main', release_id='refresco-201912-test', source='PREVIOUS_REFRESH'))
        chain = now[0]['backup']['chain']
        self.assertEqual([(s['source'], s['status']) for s in chain], [('REFRESHED', 'FAILED'), ('PREVIOUS_REFRESH', 'PUBLISHED')])
        self.assertEqual(chain[1]['mode'], 'PROVISIONAL')   # el provisorio, reusado: 0 s
        self.assertEqual([i['code'] for i in now[0]['backup']['issues']], ['OFFICIAL_FALLBACK_PREVIOUS_REFRESH'])
        self.assertEqual(self.delivered(now[1]), [('test_base', False), ('test_main', True)])

    def test_failed_previous_too_publishes_the_static(self):
        before = self.month(parallel=True, shared=False)
        now = self.month(parallel=True, shared=True, prepare=lambda r, c: self.refreshed_but_broken(r, c, previous_broken=True),
                         patches=[('churn_pipeline.refresh.run_refresh', self.fake_refresh)])
        self.assertEqual(now[0]['published'], dict(strategy='test_main', release_id='estatico-main', source='STATIC'))
        self.assertEqual([(s['source'], s['status']) for s in now[0]['backup']['chain']],
                         [('REFRESHED', 'FAILED'), ('PREVIOUS_REFRESH', 'FAILED'), ('STATIC', 'PUBLISHED')])
        self.assertEqual(now[0]['backup']['chain'][2]['mode'], 'SHARED')
        self.assertEqual(sorted(i['code'] for i in now[0]['backup']['issues']), ['OFFICIAL_FALLBACK_STATIC', 'PROVISIONAL_FAILED'])
        self.assertEqual(now[4], before[4])   # el fijo: la misma lista que publica hoy este mes

    def test_all_main_fails_publishes_the_comparison_as_official(self):
        def broken_static(root, cfg):
            cfg['strategies'][0]['release'] = str(trained_release(root / 'estatico-roto', PLAN, strategy='test_main', seed=1, broken=True))
        now = self.month(parallel=True, shared=True, prepare=broken_static)
        self.assertEqual(now[0]['status'], 'TRIAL_COMPLETED')
        self.assertEqual(now[0]['strategies'], ['test_base'])
        self.assertEqual(now[0]['published']['source'], 'COMPARISON'); self.assertEqual(now[0]['published']['strategy'], 'test_base')
        self.assertEqual(sorted(i['code'] for i in now[0]['backup']['issues']), ['OFFICIAL_FROM_COMPARISON', 'PROVISIONAL_FAILED'])
        self.assertEqual(self.delivered(now[1]), [('test_base', True)])   # lo enviado queda como oficial
        self.assertEqual(now[4], now[3]['test_base.csv'])
        self.assertTrue((now[1] / 'output/churn_202001.ready.json').exists())

    def test_failure_after_the_provisional_leaves_it_in_output(self):
        before = self.month(parallel=False, shared=False)
        _, root, *_ = self.month(parallel=False, shared=True, expect=RuntimeError,
                                 patches=[('churn_pipeline.workflow.ScoreStore.persist', RuntimeError('base'))])
        self.assertEqual((root / 'output/churn_202001.csv').read_bytes(), before[4])
        marker = json.loads((root / 'output/churn_202001.provisorio.json').read_text())
        self.assertEqual((marker['state'], marker['list_state'], marker['error_type']), ('MONTH_FAILED', 'PROVISIONAL', 'RuntimeError'))
        self.assertFalse((root / 'output/churn_202001.ready.json').exists())

    # ---------------------------------------------------------------- etapa 24: el reloj del mes
    # Con 120 s de mes y 90 de reserva, el cierre llega a los 30 s del arranque.
    def issues_of(self, root):
        con = duckdb.connect(str(root / 'state/churn.duckdb'), read_only=True)
        rows = con.execute("SELECT node, code FROM marts.validation_issues_latest WHERE month=202001").fetchall()
        con.close()
        return rows

    def assert_in_time(self, result, root, timeout=120):
        self.assertEqual(result['status'], 'TRIAL_COMPLETED')
        self.assertLessEqual(result['seconds'], timeout); self.assertTrue(result['within_budget'])
        self.assertTrue((root / 'output/churn_202001.ready.json').exists())
        self.assertFalse((root / 'output/churn_202001.provisorio.json').exists())

    def test_slow_refresh_is_cut_by_the_month_clock(self):
        before = self.month(parallel=True, shared=False)
        now = self.month(parallel=True, shared=True, timeout=120, delays='reentrenamiento=300')
        self.assert_in_time(now[0], now[1])
        self.assertEqual(now[0]['refresh']['error_type'], 'TimeoutError')
        self.assertLess(now[0]['refresh']['seconds'], 45)   # cortado al cierre, no a los 120 s de su tope
        self.assertIn(('04_REFRESCO', 'REFRESH_CUT_MONTH_TIME'), self.issues_of(now[1]))
        self.assertEqual(now[0]['published'], dict(strategy='test_main', release_id='estatico-main', source='STATIC'))
        self.assertEqual(now[4], before[4])   # el fijo, como publica hoy este mes en las pruebas
        self.assertIn('se cortó para que el mes no pase los 15 minutos', (now[1] / 'dashboards/warnings.html').read_text(encoding='utf-8'))

    def test_slow_comparison_publishes_the_official_from_what_the_build_sent(self):
        before = self.month(parallel=True, shared=False)
        now = self.month(parallel=True, shared=True, timeout=120, delays='armado=300')
        self.assert_in_time(now[0], now[1])
        self.assertEqual(now[0]['strategies'], ['test_main'])
        self.assertEqual(now[0]['backup']['comparison']['status'], 'SKIPPED_NO_TIME')
        self.assertEqual([i['code'] for i in now[0]['backup']['issues']], ['COMPARISON_SKIPPED_NO_TIME'])
        self.assertEqual(now[0]['backup']['chain'][0]['mode'], 'PROVISIONAL')
        self.assertEqual(now[2]['estatico-main'], before[2]['estatico-main']); self.assertEqual(now[4], before[4])
        self.assertEqual(self.delivered(now[1]), [('test_main', True)])
        self.assertIn('No quedaba tiempo para el modelo de comparación', (now[1] / 'dashboards/warnings.html').read_text(encoding='utf-8'))

    def refreshed_ok(self, root, cfg):
        """Un reentrenado del mes que carga bien (en las pruebas, el reentrenamiento real no publica)."""
        self.good_now = trained_release(root / 'artifacts/models/releases/refresco-202001-test', PLAN,
                                        strategy='test_main', seed=5, scores_month=202001)

    def fake_good_refresh(self, db, root, month, cfg, **kw):
        return dict(month=month, strategy='test_main', status='VALID', passed=True, issues=[], source='REFRESHED',
                    release=str(self.good_now), release_id=self.good_now.name, seconds=0.1,
                    training_months=[201911], contract_sha256='0' * 64), None

    def test_slow_comparison_still_publishes_the_refreshed_official(self):
        # VM, escenario del armado: la espera del armado hasta el cierre dejaba sin tiempo al reentrenado del
        # mes, y se publicaba el provisorio. Ahora la espera deja lugar para puntuarlo desde la tabla.
        now = self.month(parallel=True, shared=True, timeout=120, delays='armado=300', prepare=self.refreshed_ok,
                         patches=[('churn_pipeline.refresh.run_refresh', self.fake_good_refresh)])
        self.assert_in_time(now[0], now[1])
        self.assertEqual(now[0]['published'], dict(strategy='test_main', release_id='refresco-202001-test', source='REFRESHED'))
        self.assertEqual([(s['source'], s['status'], s['mode']) for s in now[0]['backup']['chain']],
                         [('REFRESHED', 'PUBLISHED', 'SHARED')])
        self.assertEqual(now[0]['backup']['comparison']['status'], 'SKIPPED_NO_TIME')
        self.assertEqual([i['code'] for i in now[0]['backup']['issues']], ['COMPARISON_SKIPPED_NO_TIME'])
        self.assertEqual(now[0]['strategies'], ['test_main'])

    def test_slow_ingestion_leaves_less_time_to_the_refresh(self):
        now = self.month(parallel=True, shared=True, timeout=120, delays='ingesta=15,reentrenamiento=300')
        self.assert_in_time(now[0], now[1])
        self.assertLess(now[0]['refresh']['seconds'], 25)   # lo que quedaba después de los 15 s de ingesta
        self.assertIn(('04_REFRESCO', 'REFRESH_CUT_MONTH_TIME'), self.issues_of(now[1]))

    def test_config_switch_must_be_boolean(self):
        from churn_pipeline.workflow import shared_matrix_builder
        with tempfile.TemporaryDirectory() as tmp:
            from churn_pipeline.workflow import load_workflow
            base = json.loads((PROJECT / 'config/e2e_trial.json').read_text(encoding='utf-8'))
            for field in ('policy', 'schema', 'economics'):
                base[field] = str(PROJECT / 'config' / base[field])
            for s in base['strategies']:
                s['plan'] = str(PROJECT / 'config' / s['plan']); s['release'] = str((PROJECT / 'config' / s['release']).resolve())
            base['guard']['ranges'] = str(PROJECT / 'config' / base['guard']['ranges'])
            base['guard']['families'] = str(PROJECT / 'config' / base['guard']['families'])
            base['presentation'] = None
            path = Path(tmp) / 'w.json'
            path.write_text(json.dumps(base))
            cfg = load_workflow(path)
            self.assertTrue(cfg['shared_matrix'])
            self.assertEqual(cfg['refresh']['max_seconds'], 900)   # etapa 24: manda el reloj del mes
            self.assertEqual(shared_matrix_builder(cfg)['id'], 'modelo_roturas')
            path.write_text(json.dumps(dict(base, shared_matrix='si')))
            with self.assertRaises(ValueError): load_workflow(path)
            path.write_text(json.dumps(dict(base, shared_matrix=False)))
            self.assertIsNone(shared_matrix_builder(load_workflow(path)))


if __name__ == '__main__': unittest.main()
