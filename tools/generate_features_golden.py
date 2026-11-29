"""Regeneración explícita de referencia sintética; revisar cambios antes de aceptar."""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]
project = root
reference = project / 'referencias/clara_v1/repositorio/codigo/preparacion_catalogo.py'
spec = json.loads((reference.parent / 'spec.json').read_text(encoding='utf-8'))
plan = {"raw_columns": spec['raw_columns'], "history_sources": spec['history_sources'],
        "columns": spec['b0_columns'], "broken_masks": spec['broken_masks'],
        "version": "B0-sql-v1", "raw_precision": "float32"}
(root / 'config/features_b0.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
module_spec = importlib.util.spec_from_file_location('clara_b0_reference', reference)
module = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(module)
rng = np.random.default_rng(20261129)
rows = []
for month, clients in ((201911, (1,)), (201912, (1, 2)), (202001, (1, 2, 3))):
    for client in clients:
        row = {column: float(value) for column, value in zip(spec['raw_columns'], rng.normal(10, 2, len(spec['raw_columns'])))}
        row.update(numero_de_cliente=client, foto_mes=month)
        row['mcuentas_saldo'] = 1_000_000_000.0 + (1 if month == 202001 else 0)
        if month == 201912 and client == 1:
            row['mcomisiones'] = None
        rows.append(row)
frame = pd.DataFrame(rows)
for column in spec['raw_columns']:
    frame[column] = frame[column].astype(np.float32)
ids, values = module.matrix(frame, 202001, spec, spec['b0_columns'])
fixture = {"synthetic": True, "reference_sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
           "numpy_version": np.__version__, "pandas_version": pd.__version__,
           "raw_precision": "float32 before Clara matrix", "month": 202001,
           "columns": spec['b0_columns'], "input_rows": rows, "ids": ids.tolist(),
           "expected": [[None if not np.isfinite(value) else float(value) for value in row] for row in values]}
folder = root / 'tests/fixtures'
folder.mkdir(parents=True, exist_ok=True)
(folder / 'features_b0_golden.json').write_text(json.dumps(fixture, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print('Golden generado desde Clara:', values.shape, 'numpy', np.__version__, 'pandas', pd.__version__)
