# Kardex v1 — Deprecado

**Fecha de deprecación:** 2026-04-15
**Reemplazado por:** Kardex v2 (en diseño — sólo lectura: stock consolidado por bodega + movimientos paginados con cursor para conciliación)

## Razón de la deprecación

El módulo v1 implementaba un **kardex perpetuo completo** dentro del API (entradas, salidas FIFO, traslados, anulaciones). Esto invade responsabilidades que pertenecen al ERP ESuite:

- El **API es un puente de sincronización**, no debe ser el sistema autoritativo de inventario.
- Las operaciones de mutación (entrada/salida/traslado/anulación) replicaban lógica del ERP, generando riesgo de divergencia y duplicación de movimientos.
- El Ecommerce sólo necesita: **(a)** consultar stock disponible, **(b)** recibir/leer deltas para conciliar.
- El alcance v1 confundía "API de ingesta" con "API de operación de inventario".

## Endpoints expuestos (v1)

Todos bajo prefijo `/api/v1/kardex`:

| Método | Path | Propósito | Sobrevive en v2 |
|---|---|---|---|
| POST | `/validate-stock` | Pre-validar stock antes de venta | ✅ Sí (refactorizado) |
| POST | `/entry` | Crear entrada de inventario | ❌ No |
| POST | `/exit` | Crear salida FIFO | ❌ No |
| POST | `/transfer` | Traslado entre bodegas | ❌ No |
| POST | `/void/{id}` | Anular movimiento | ❌ No |
| GET | `/stock/{codigointerno}` | Consultar saldo | ✅ Sí (con desglose por bodega) |
| GET | `/movements/{codigointerno}` | Historial movimientos producto | ✅ Sí (extendido a delta global) |
| GET | `/recent-activity` | Productos con actividad reciente | ⚠️ Reemplazado por endpoint genérico de movimientos con cursor |

## Constantes del dominio (catálogo 124 de ESuite)

### Tipos de movimiento (`MovimientoTipo`)

**Entradas (suman stock):**
| ID | Tipo |
|---|---|
| 1 | `SALDO_INICIAL` |
| 2 | `ORDEN_COMPRA` |
| 4 | `DEVOLUCION_VENTA` |
| 13 | `TRASLADO_ENTRADA` |
| 14 | `AJUSTE_INVENTARIO_POSITIVO` |
| 15 | `ENTRADA_DIRECTA` |

**Salidas (restan stock):**
| ID | Tipo |
|---|---|
| 3 | `TRASLADO_SALIDA` |
| 5 | `SALIDA_VENTA` |
| 6 | `DEVOLUCION_COMPRA` |
| 7 | `CONSUMO_INTERNO` |
| 16 | `SALIDA_DIRECTA` |
| 17 | `AJUSTE_INVENTARIO_NEGATIVO` |

### Tipos de producto (`TipoProducto`)

| ID | Tipo | Maneja inventario |
|---|---|---|
| 1 | `INSUMO` | Sí |
| 2 | `PRODUCTO_TERMINADO` | Sí |
| 3 | `SERVICIO` | No |
| 4 | `COMBO` | Sí (descuenta componentes) |
| 5 | `INSUMO_TIPO5` | Sí |

### Estados

- `EstadoMovimiento`: `1=ACTIVO`, `9=ANULADO`
- `EstadoKardex`: `5=APROBADO`

## Algoritmos clave

### FIFO de salida (`KardexService.crear_salida`)

1. **Pre-validación**: verificar stock total disponible de TODOS los items antes de modificar (atomicidad lógica).
2. Para cada item: ordenar lotes por `fecha_vencimiento ASC, created_at ASC`.
3. Consumir del lote más antiguo, decrementar `insumosaldo` del registro origen.
4. Crear nuevo registro de salida con `insumocantidad` negativo y referencia al `kardex_origen_id`.

### Combos (tipo 4)

Al consumir un combo, se descuentan los componentes definidos en la receta del producto. La cantidad de componente = `cantidad_combo * factor_componente`.

### Anulación

- Crea movimientos **inversos** (no borra).
- Marca el `movimientoalmacen` original con `estado_id = 9` (anulado).
- Inversa: si era entrada (+), genera salidas (-); si era salida (-), genera entradas (+).

### Traslado entre bodegas

Ejecuta secuencialmente:
1. Salida FIFO en bodega origen (movimiento tipo 3).
2. Entrada en bodega destino (movimiento tipo 13).
3. Valor de entrada en destino = promedio ponderado del consumo en origen.

### Saldo (`/stock/{codigointerno}`)

```sql
SELECT
  SUM(insumosaldo) AS saldo_disponible,
  AVG(insumovalor WEIGHTED) AS valor_promedio
FROM kardexes
WHERE insumo_id = :id
  AND bodega_id = :bodega_id
  AND estado_id = 5  -- APROBADO
```

## Tablas de ESuite involucradas

```
kardexes              (movimientos perpetuos — cada lote es una fila)
movimientoalmacens    (cabecera de un grupo de movimientos)
insumos               (productos)
bodegas               (almacenes)
catalogodetalle       (tipos de movimiento — catálogo 124)
```

## Modelos Pydantic destacados

- **Requests de mutación (a eliminar):** `EntradaInventarioRequest`, `SalidaInventarioRequest`, `TrasladoInventarioRequest`, `AnulacionMovimientoRequest`
- **Items:** `ItemEntrada`, `ItemSalida`, `ItemTraslado`
- **Responses:** `EntradaInventarioResponse`, `SalidaInventarioResponse`, `TrasladoInventarioResponse`, `AnulacionMovimientoResponse`, `ConsultaSaldoResponse`, `ConsultaMovimientosResponse`, `ActividadRecienteResponse`
- **Legacy (usados por invoice_service):** `KardexLineaDetalle`, `InventarioDisponible`, `AfectacionInventarioRequest/Detalle`, `ComponenteCombo`, `AfectacionInventarioResponse`, `KardexMovimientoRequest`
- **Validación de stock (sobrevive):** `ValidacionStockRequest`, `ItemValidacionStock`, `StockDisponibleResponse`, `ValidacionStockResponse`

## Lo que SÍ debe sobrevivir en el rediseño v2

1. **Constantes** `MovimientoTipo`, `TIPOS_ENTRADA/SALIDA`, `TipoProducto`, `EstadoKardex` — son contrato con ESuite y no cambian.
2. **Lógica de validación de stock** que considera tipo de producto (combos descomponen en componentes; servicios se ignoran).
3. **Query de saldo agregado** por producto+bodega filtrando `estado_id = 5`.
4. **Filtro multi-tenant** por `cliente_id` en todas las queries.

## Lo que NO debe sobrevivir

1. ❌ Todos los endpoints de mutación (`/entry`, `/exit`, `/transfer`, `/void`).
2. ❌ Algoritmo FIFO de salida server-side (ESuite lo hace).
3. ❌ Lógica de anulación.
4. ❌ Lógica de traslado.
5. ❌ Cálculo de promedio ponderado.
6. ❌ `KardexService.crear_*` y métodos de mutación.
7. ❌ Modelos legacy `AfectacionInventario*` (eran soporte para invoice_service, también deprecado).
8. ❌ Pasar `cliente_id` y `usuario_id` por query string — debe derivarse del API Key.

## Lo que cambia en v2

| v1 | v2 |
|---|---|
| `GET /stock/{codigointerno}?bodega_id=X` | `GET /kardex/stock/{codigointerno}` (consolidado **+** desglose por bodegas activas; filtro opcional `?bodega_id=`) |
| `GET /movements/{codigointerno}?limit=100` | `GET /kardex/movements?since=...&cursor=(fecha,id)&limit=...` (delta global para conciliación, no por producto) |
| `GET /recent-activity?minutes=60` | (eliminado, lo cubre `/movements` con filtro `since`) |
| `cliente_id` en query | derivado del API Key (server-side) |

## Archivos eliminados

- `app/api/routes/kardex.py` (557 LOC)
- `app/services/kardex_service.py` (1404 LOC)
- `app/models/kardex.py` (426 LOC)

Documentación previa relacionada: `contexto/KARDEX_*.md`, `contexto/INVENTARIO_*.md`, `contexto/kardex/`, `contexto/inventarios/`.
