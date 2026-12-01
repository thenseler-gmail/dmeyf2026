# Checklist de validación independiente

Completar por persona/VM/commit. Una casilla vacía significa pendiente, no aprobada. Registrar evidencias privadas por canal del equipo. Consultar [resultado de referencia](RESULTADO_ENSAYO_20261201.md); no exigir igualdad de métricas si los datos o la configuración difieren sin explicar por qué.

## Instalación

- [ ] Identidad del operador, proyecto, VM, zona, CPU/RAM/disco y commit registrados.
- [ ] Código limpio y paquete reinstalado desde ese commit; versiones registradas.
- [ ] Insumos completos y hashes comprobados; no hay clases en inputs/bootstrap.
- [ ] DuckDB 1.5.6, LightGBM 4.7.0, SQL instalado y 13 migraciones verificadas.
- [ ] MAIN 20 / BASE_EQ (3 pesos) pesos instalados, manifiestos verificados, dos recetas correctas.
- [ ] Configuración efectiva con rutas absolutas; MAIN oficial / BASE_EQ solo comparación.
- [ ] Bootstrap 201904–201912 ingresado por CLI, sin campañas históricas.
- [ ] Suites unitarias, integración y DuckDB aprobadas; logs adjuntos.

## Meses reales

| Mes | Clientes | Envíos MAIN / BASE_EQ | Copia→CSV+reporte (s) | Ready/hash | Negocio/DS | Estado |
|---|---|---|---|---|---|---|
| 202001 | | | | | | |
| 202002 | | | | | | |
| 202003 | | | | | | |
| 202004 | | | | | | |
| 202005 | | | | | | |
| 202006 | | | | | | |

- [ ] Todos los meses <900 s desde inicio de copia; sin excluir validaciones/artefactos.
- [ ] Cada CSV tiene encabezado obligatorio, IDs únicos y enviar binario, población completa.
- [ ] Ambos modelos ejecutados; una sola recomendación oficial por cliente.
- [ ] Selector de mes y modelo funciona en ambos dashboards, conserva historial.
- [ ] Enero se evalúa con febrero/marzo completos; AUC/ganancia coinciden con cálculo independiente.
- [ ] Con junio: evaluaciones hasta abril; mayo/junio pendientes, no cero.
- [ ] Acumulado por modelo no suma alternativas ni duplicados.
- [ ] Cambiar selector no altera archivos oficiales ni resultados del modelo.

## Operación y recuperación

- [ ] Entrega `.part`→rename no procesa archivos incompletos.
- [ ] Replay idéntico devuelve ALREADY_PUBLISHED y conserva hashes sin duplicar campañas.
- [ ] CSV inválido/modelo faltante no publica marketing consumible; conserva diagnóstico.
- [ ] Reinicio de VM conserva BD, releases, publicaciones e historial.
- [ ] Backup consistente y restauración en otro directorio probados con referencias verificadas.
- [ ] Solo dashboards expuestos por túnel; datos/BD/modelos quedan privados.
- [ ] Acceso individual del segundo integrante probado si se usa VM compartida.
- [ ] Ficha de devolución completa; servicio detenido/VM apagada al cerrar prueba.

## Aceptación pendiente del grupo/docentes

- [ ] Método/ubicación de imputación y pruebas de compatibilidad.
- [ ] Política final por modelo sin cupo fijo, definida con 2019.
- [ ] Semántica/calibración del score y contrato BASE_EQ aclarados.
- [ ] Riesgos conocidos de publicación/reconciliación aceptados o resueltos.
- [ ] Curvas de ganancia, drift, alertas y contenido final de dashboards acordados.

La prueba de enero ya realizada no marca automáticamente estas casillas para una instalación nueva.
