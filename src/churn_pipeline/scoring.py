"""Batched native inference, independent of campaign decisions and publication."""
import copy
import csv
import math
from numbers import Real
import os
from pathlib import Path
import time
import uuid

from .features import load_plan
from .features.validation import MatrixValidator, MatrixValidationError
from .reception.domain import parse_month
from .releases import digest, verify


class NativeEnsemble:
    def __init__(self, release, plan_path, *, threads=8, allow_unverified_comparison=False):
        if type(threads) is not int or not 1 <= threads <= 64:
            raise ValueError('threads debe estar entre 1 y 64')
        self.release = Path(release)
        before = digest(self.release / 'manifest.json')
        try:
            self.manifest = verify(self.release, plan_path)
        except (KeyError, TypeError, UnicodeError) as error:
            raise ValueError('Manifest de modelo incompleto o inválido') from error
        target = self.manifest.get('target', {})
        comparison = (allow_unverified_comparison is True and self.manifest.get('comparison_only') is True
                      and isinstance(target, dict) and target.get('score_semantics')=='opaque_binary_score_target_unverified')
        if not comparison and (not isinstance(target, dict) or target.get('positive') != ['BAJA+1', 'BAJA+2']
                or target.get('weight_baja2') != 3
                or target.get('score_semantics') != 'weighted_binary_score_not_calibrated_baja2_probability'):
            raise ValueError('Semántica de score no soportada en este adaptador')
        self.manifest_sha256 = digest(self.release / 'manifest.json')
        if before != self.manifest_sha256:
            raise ValueError('Manifest modificado durante la carga')
        if not isinstance(self.manifest.get('strategy'), str) or not self.manifest['strategy']:
            raise ValueError('Identificar estrategia del release')
        self.plan_sha256 = load_plan(plan_path).sha256
        if self.plan_sha256 != self.manifest['feature_plan_sha256']:
            raise ValueError('Hash de plan incompatible con el modelo')
        rounds = self.manifest.get('num_boost_round')
        if type(rounds) is not int or rounds < 1:
            raise ValueError('Cantidad de árboles inválida en el manifest')
        try:
            import lightgbm as lgb
            import numpy as np
        except ImportError as error:
            raise ValueError('Instalar inferencia: python -m pip install ".[models]"') from error
        if lgb.__version__ != self.manifest['environment']['lightgbm']:
            raise ValueError('Versión LightGBM incompatible con el release')
        self.numpy, self.threads, self.models = np, threads, []
        for entry in self.manifest['models']:
            try:
                model = lgb.Booster(model_file=str(self.release / entry['file']))
            except lgb.basic.LightGBMError as error:
                raise ValueError('No se pudo cargar el modelo nativo') from error
            if (model.feature_name() != self.manifest['feature_plan']['columns']
                    or model.current_iteration() != self.manifest['num_boost_round']
                    or digest(self.release / entry['file']) != entry['sha256']):
                raise ValueError('Contrato nativo alterado o incompatible')
            self.models.append(model)

    def predict(self, values):
        np = self.numpy
        matrix = np.asarray(values, dtype=np.float32)
        result = np.zeros(len(matrix), dtype=np.float64)
        for model in self.models:
            try:
                prediction = model.predict(matrix, num_threads=self.threads)
            except Exception as error:
                raise ValueError('Falló el motor de inferencia') from error
            if (prediction.shape != (len(matrix),) or not np.isfinite(prediction).all()
                    or ((prediction < 0) | (prediction > 1)).any()):
                raise ValueError('Predicción individual inválida')
            result += prediction
        return (result / len(self.models)).tolist()


class _ScoreWriter:
    """Escribe los puntajes de cada lote y lleva el perfil. Común a score_month y score_matrix,
    para que los dos caminos escriban el CSV byte a byte igual (etapa 22)."""

    def __init__(self, writer):
        self.writer, self.count, self.total, self.minimum, self.maximum = writer, 0, 0.0, None, None

    def write(self, ids, predictions):
        if len(predictions) != len(ids):
            raise ValueError('Cobertura de scores incorrecta')
        for client, value in zip(ids, predictions):
            if (isinstance(value, bool) or not isinstance(value, Real)
                    or not math.isfinite(value) or not 0 <= value <= 1):
                raise ValueError('Score inválido')
            value = float(value)
            self.writer.writerow([client, value])
            self.count += 1; self.total += value
            self.minimum = value if self.minimum is None else min(self.minimum, value)
            self.maximum = value if self.maximum is None else max(self.maximum, value)


def _approve(validation, predictor, scores):
    """Lo que la validación de la matriz agrega según el modelo que puntuó."""
    comparison = predictor.manifest.get('comparison_only') is True
    validation['model_contract_status'] = 'VERIFIED_ARTIFACTS_COMPARISON_ONLY' if comparison else 'VERIFIED'
    validation['issues'].append(dict(code='TARGET_PROVENANCE_UNKNOWN' if comparison else 'UNCALIBRATED_WEIGHTED_SCORE',
        severity='WARNING', column=None, count=1))
    if scores.minimum == scores.maximum:
        validation['issues'].append(dict(code='CONSTANT_SCORE', severity='WARNING',
                                          column=None, count=1))
    validation['status'] = 'VALID_WITH_WARNINGS'


def _summary(month, plan, predictor, scores, validation, source_ingestions, input_treatment, started, output):
    return dict(month=month, release_id=predictor.manifest['release_id'],
        strategy=predictor.manifest['strategy'], manifest_sha256=predictor.manifest_sha256,
        plan_sha256=plan.sha256, plan_version=plan.version,
        model_count=len(predictor.manifest['models']), rows=scores.count,
        score_semantics=predictor.manifest['target']['score_semantics'],
        score_profile=dict(minimum=scores.minimum, maximum=scores.maximum, mean=scores.total/scores.count),
        validation=validation, source_ingestions=source_ingestions,
        input_treatment=input_treatment,
        seconds=round(time.monotonic()-started, 6), output=str(output),
        output_sha256=digest(output), campaign_generated=False)


def score_month(reader, month, plan, predictor, output, *, batch_size=4096, sink_factory=None):
    """Revalidate and score the same DB snapshot; publish only a complete CSV.

    sink_factory(rows) -> objeto con add(ids, matrix): recibe las mismas columnas que
    se puntúan (refresco, etapa 03). No cambia los scores."""
    parse_month(f'{month}.csv')
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError('batch_size debe estar entre 1 y 100000')
    if predictor.plan_sha256 != plan.sha256:
        raise ValueError('Plan incompatible con el release')
    output = Path(output).resolve()
    if output == Path(reader.path).resolve():
        raise ValueError('La salida no puede reemplazar la base')
    started = time.monotonic()
    temporary = output.with_name('.' + output.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with reader.rows(month, plan, allow_missing_history=False) as (cursor, source):
            if source['missing_history_months']:
                raise ValueError('Historia incompleta: no se permite scoring diagnóstico')
            validator = MatrixValidator(source['matrix_columns'], plan.columns,
                                        source['rows'], source['expected_client_sha256'])
            sink = sink_factory(source['rows']) if sink_factory else None
            output.parent.mkdir(parents=True, exist_ok=True)
            with temporary.open('x', encoding='utf-8', newline='') as handle:
                writer = csv.writer(handle)
                writer.writerow(['numero_de_cliente', 'score'])
                scores = _ScoreWriter(writer)
                batch = []

                def flush():
                    if sink is None:
                        predictions = list(predictor.predict([row[1:] for row in batch]))
                    else:
                        matrix = predictor.numpy.asarray([row[1:] for row in batch], dtype=predictor.numpy.float32)
                        predictions = list(predictor.predict(matrix))
                        sink.add([row[0] for row in batch], matrix)
                    scores.write([row[0] for row in batch], predictions)
                    batch.clear()

                for row in cursor:
                    validator.add(row)
                    if validator.errors:
                        raise MatrixValidationError(dict(month=month, plan_sha256=plan.sha256,
                            validation=validator.finish(), output=None, campaign_generated=False))
                    batch.append(row)
                    if len(batch) == batch_size:
                        flush()
                if batch:
                    flush()
                validation = validator.finish()
                if not validation['eligible_for_model_validation'] or scores.count != source['rows']:
                    raise MatrixValidationError(dict(month=month, plan_sha256=plan.sha256,
                        validation=validation, output=None, campaign_generated=False))
                if sink is not None and hasattr(sink, 'keep_validation'):
                    sink.keep_validation(copy.deepcopy(validation))   # la tabla viaja con su validación (etapa 22)
                _approve(validation, predictor, scores)
                handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary, output)
        return _summary(month, plan, predictor, scores, validation, source['source_ingestions'],
                        source.get('input_treatment',{'mode':'native_missing'}), started, output)
    finally:
        temporary.unlink(missing_ok=True)


def build_matrix(reader, month, plan, sink_factory, *, batch_size=4096):
    """Arma y valida las columnas del mes sin puntuar (etapa 23).

    Mismo recorrido, misma validación y misma conversión a float32 que score_month con sink: la
    tabla sale idéntica. Devuelve el dictamen de la matriz (antes de lo que agrega cada modelo) y
    la fuente. Así, si después falla un modelo, la tabla ya está armada para los demás."""
    import numpy as np
    parse_month(f'{month}.csv')
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError('batch_size debe estar entre 1 y 100000')
    with reader.rows(month, plan, allow_missing_history=False) as (cursor, source):
        if source['missing_history_months']:
            raise ValueError('Historia incompleta: no se permite scoring diagnóstico')
        validator = MatrixValidator(source['matrix_columns'], plan.columns,
                                    source['rows'], source['expected_client_sha256'])
        sink = sink_factory(source['rows'])
        batch = []

        def flush():
            sink.add([row[0] for row in batch], np.asarray([row[1:] for row in batch], dtype=np.float32))
            batch.clear()

        for row in cursor:
            validator.add(row)
            if validator.errors:
                raise MatrixValidationError(dict(month=month, plan_sha256=plan.sha256,
                    validation=validator.finish(), output=None, campaign_generated=False))
            batch.append(row)
            if len(batch) == batch_size:
                flush()
        if batch:
            flush()
        validation = validator.finish()
        if not validation['eligible_for_model_validation'] or sink.count != source['rows']:
            raise MatrixValidationError(dict(month=month, plan_sha256=plan.sha256,
                validation=validation, output=None, campaign_generated=False))
    return validation, dict(rows=source['rows'], source_ingestions=source['source_ingestions'],
                            input_treatment=source.get('input_treatment', {'mode': 'native_missing'}))


def score_matrix(ids, matrix, month, plan, predictor, output, *, validation, source_ingestions,
                 input_treatment=None, batch_size=4096):
    """Puntúa desde las columnas ya armadas y validadas del mes (etapa 22).

    `ids` y `matrix` son los que guardó MatrixSink mientras se puntuaba el otro modelo con el
    mismo plan; `validation` es el dictamen de esa matriz, antes de lo que agrega cada modelo.
    Mismos lotes y misma escritura que score_month: el CSV sale idéntico byte a byte."""
    parse_month(f'{month}.csv')
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError('batch_size debe estar entre 1 y 100000')
    if predictor.plan_sha256 != plan.sha256:
        raise ValueError('Plan incompatible con el release')
    np = predictor.numpy
    if matrix.ndim != 2 or matrix.shape != (len(ids), len(plan.columns)):
        raise ValueError('Columnas guardadas con otra forma que el plan')
    validation = copy.deepcopy(validation)
    if not validation.get('eligible_for_model_validation') or validation.get('rows') != len(ids):
        raise MatrixValidationError(dict(month=month, plan_sha256=plan.sha256,
            validation=validation, output=None, campaign_generated=False))
    output = Path(output).resolve()
    started = time.monotonic()
    temporary = output.with_name('.' + output.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with temporary.open('x', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['numero_de_cliente', 'score'])
            scores = _ScoreWriter(writer)
            for start in range(0, len(ids), batch_size):
                block = np.asarray(matrix[start:start + batch_size], dtype=np.float32)
                scores.write([int(x) for x in ids[start:start + batch_size]], list(predictor.predict(block)))
            if scores.count != len(ids) or scores.count < 1:
                raise ValueError('Cobertura de scores incorrecta')
            _approve(validation, predictor, scores)
            handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, output)
        return _summary(month, plan, predictor, scores, validation, source_ingestions,
                        input_treatment or {'mode': 'native_missing'}, started, output)
    finally:
        temporary.unlink(missing_ok=True)
