"""Safe explanations of aggregate validation issues for the operational report."""

ISSUES = {
    'NO_REFERENCE': ('No hay una referencia hist?rica versionada para comparar la distribuci?n de entrada.',
        'Construir y versionar una referencia de entrenamiento para medir drift; no implica que los datos sean inv?lidos.', 'evento'),
    'UNCALIBRATED_WEIGHTED_SCORE': ('MAIN usa un score ponderado que no es una probabilidad calibrada de BAJA+2.',
        'Interpretar el score como ranking. Calibrar y validar por separado si se necesitan probabilidades.', 'evento'),
    'TARGET_PROVENANCE_UNKNOWN': ('BASE_EQ tiene pendiente documentar el target y los pesos de entrenamiento.',
        'Completar esa procedencia con el equipo antes de promover el modelo alternativo.', 'evento'),
    'IMPUTATION_NOT_DEFINED_PRESERVE_MISSING': ('Se conservaron los faltantes porque la pol?tica de imputaci?n no est? activada.',
        'Este es el comportamiento nativo validado de MAIN; habilitar imputaci?n solo con evidencia favorable.', 'evento'),
    'ALL_MISSING_COLUMN': ('La feature no tiene valores observados en este mes.',
        'Revisar disponibilidad de origen y lags; MAIN admite faltantes, pero controlar estabilidad.', 'feature'),
    'CONSTANT_COLUMN': ('Todos los valores observados de la feature son iguales.',
        'Verificar si es esperable para este mes o si cambió el origen. Puede haber faltantes además de la constante.', 'feature'),
    'ALL_MISSING_ROWS': ('Hay filas sin ninguna feature observada.',
        'Revisar cobertura del origen y la construcción de features antes de interpretar sus scores.', 'filas'),
    'INCOMPLETE_HISTORY_DIAGNOSTIC': ('Faltan fotos mensuales requeridas para construir la historia completa.',
        'Cargar los meses faltantes. La ejecución diagnóstica no acredita validación del modelo.', 'meses'),
    'PROVISIONAL_MAIN_TOP_K_POLICY': ('La campaña usa una política provisional de cantidad fija de envíos.',
        'Definir y validar con el equipo la política de cada modelo antes de promoverla.', 'evento'),
    'IMPUTATION_SKIPPED_FALLBACK_NATIVE': ('Falló la imputación o su lectura; el mismo modelo continuó con faltantes.',
        'Revisar el artefacto y el reporte de imputación. No se aplicó el relleno al scoring efectivo.', 'evento'),
    'IMPUTER_FIT_WARNING': ('El imputador guardó advertencias durante su ajuste offline.',
        'Revisar los tipos de advertencia del artefacto; si hay ConvergenceWarning, alcanzó el límite sin converger.', 'tipos de aviso'),
    'IMPUTER_LOAD_WARNING': ('Se registraron advertencias al cargar el imputador.',
        'Revisar versiones de dependencias y los tipos de aviso del reporte.', 'tipos de aviso'),
    'SOURCE_FRESHNESS_UNKNOWN': ('No pudo establecerse la fecha de actualización del origen.',
        'Completar y verificar los metadatos de actualización de la fuente.', 'eventos'),
    'UNKNOWN_SOURCE': ('El origen informado no está reconocido por el contrato.',
        'Verificar el origen y los metadatos del archivo recibido.', 'eventos'),
    'NO_OBSERVED_FEATURES': ('La variable no tiene datos observados en el archivo recibido.',
        'Revisar el archivo y la cobertura de esa variable antes de imputar o puntuar.', 'variable'),
    'STALE_SOURCE': ('La fuente tiene una antigüedad mayor a la permitida.',
        'Actualizar la entrega o revisar el contrato de frescura.', 'eventos'),
    'WORKFLOW_FAILED': ('La corrida terminó con un fallo registrado.',
        'Consultar los reportes por nodo y los logs privados antes de reintentar.', 'evento'),
}


def describe_issue(code):
    return ISSUES.get(code, (
        'El control registró '+code+'. No hay una explicación específica disponible.',
        'Consultar el contrato del nodo y el reporte original; conservar el código para diagnóstico.',
        'ocurrencias del control'))
