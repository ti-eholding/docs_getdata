# Proyecto de Rediseño del API — ESuite GetData

**Versión:** 1.1
**Fecha:** 2026-04-15
**Estado:** En progreso (DDL recibido)
**Rama:** `dev`

---

## 1. Contexto del Proyecto

### 1.1 Propósito del API

El API **no es un sistema de facturación ni de inventario independiente**. Es el **puente de sincronización** entre un **Ecommerce** (o sistema POS externo) y el **ERP ESuite**.

Esto significa:
- El API **no crea facturas electrónicas DIAN** — eso es responsabilidad exclusiva del ERP ESuite.
- El API **no ejecuta mutaciones de inventario** (entradas, salidas, traslados) — eso es responsabilidad del ERP.
- El API **no emite Notas de Crédito/Débito** — eso es responsabilidad del ERP.

### 1.2 Problema que Resuelve

El Ecommerce necesita:
1. **Consultar disponibilidad de stock** antes de vender.
2. **Sincronizar inventario bidireccional** (detectar ventas en POS que no se han reflejando, detectar compras en ESuite que el Ecommerce no conoce).
3. **Registrar Órdenes de Venta** que luego el operador transforma manualmente en Factura Electrónica desde el ERP.
4. **Recibir notificaciones** cuando occuren eventos relevantes (movimientos de inventario, cambio de estado de órdenes, facturación de una orden).

### 1.3 Módulos Involucrados en el Rediseño

| Módulo | Alias v1 | Alias v2 | Estado |
|---|---|---|---|
| Órden de Venta | Sales Orders v1 | Sales Orders v2 | ✅ Schema recibido |
| Inventario | Kardex v1 | Kardex v2 | ✅ Schema recibido |
| Bodegas | — | Warehouses v1 | ✅ Schema recibido |
| Webhooks | — | Webhooks v1 | ⏸ Pendiente diseño |
| Facturación | Invoices v1 | ❌ Eliminado | ✅ Hecho |
| Notas Crédito | Credit Notes v1 | ❌ Eliminado | ✅ Hecho |

---

## 2. Decisiones de Arquitectura

### 2.1 Principios Rectores

1. **El API es read-only para el cliente externo** — No acepta creación de facturas, notas, ni operaciones de inventario. El cliente externo **consulta** y **registra** únicamente Órdenes de Venta.
2. **La transformación a Factura Electrónica es exclusiva del ERP** — El API no provee endpoint para convertir orden en factura. El webhook `sales_order.invoiced` notifica al Ecommerce cuando el ERP la genera.
3. **Filtro multi-tenant por API Key** — Toda query SQL filtra por `cliente_id` derivado del API Key. No se aceptan `cliente_id` por query string del cliente.
4. **Cursor robusto para conciliación** — Los endpoints de movimientos usan cursor compuesto `(fecha_movimiento, id)` para soportar backdating y no perder registros en sincronizaciones incrementales.
5. **Webhooks con firma HMAC** — Las notificaciones salientes incluyen `X-Signature` (HMAC-SHA256) para que el Ecommerce valide autenticidad.

### 2.2 Módulos Eliminados (y Por Qué)

| Módulo | LOC Eliminados | Razón |
|---|---|---|
| Invoices v1 | ~1,432 | La facturación DIAN es responsabilidad del ERP. El API no debe accepting `diancufe` desde fuera. |
| Sales Orders v1 | ~1,105 | Lógica demasiado acoplada a cálculo contable. El flujo real es registro → consulta → transformación manual en ERP. |
| Kardex v1 | ~2,387 | Expuesta API de mutación (entradas/salidas/traslados) cuando el Ecommerce solo necesita consultas de stock y deltas para conciliación. |
| Credit Notes v1 | ~1,619 | Mal construido (rutas comentadas, anulación incompleta). La emisión de notas es responsabilidad del ERP. |

### 2.3 Documentación de Deprecated

Cada módulo eliminado tiene su propia documentación en [contexto/deprecated/](deprecated/):
- `sales_orders_v1.md`
- `kardex_v1.md`
- `invoices_v1.md`
- `credit_notes_v1.md`
- `README.md` (índice)

Esta documentación incluye: endpoints, modelos, queries SQL relevantes, validaciones, y **qué debe y no debe sobrevivir** en el rediseño.

---

## 3. Alcance del Rediseño v2

### 3.1 Módulo: Bodegas (Warehouses)

**Propósito:** Proveer catálogo de bodegas disponibles para el cliente, usado como referencia para filtrar stock.

| Endpoint | Método | Descripción |
|---|---|---|
| `/warehouses` | GET | Listabodegas activas del cliente (filtradas por `cliente_id` del API Key) |
| `/warehouses/{bodega_id}` | GET | Consulta individual (opcional) |

**Respuesta:**
```json
[
  { "bodega_id": 1, "nombre": "Principal", "activa": true },
  { "bodega_id": 2, "nombre": "Sucursal Norte", "activa": true }
]
```

**Notas:**
- Siempre filtra por `cliente_id = <del API Key>` en la query SQL.
- No muestra bodegas inactivas.
- El `bodega_id` es el mismo identificador usado en endpoints de stock.

**Schema de BD (tabla `bodegas`):**

| Campo | Tipo | Nullable | Default |
|---|---|---|---|
| id | integer | NO | auto |
| nombre | varchar(255) | NO | — |
| bodegakey | varchar(32) | NO | — |
| tipobodega_id | smallint | NO | — |
| cliente_id | smallint | NO | — |
| estado_id | smallint NO | 1 |
| codigo | varchar(50) | YES | — |
| capacidad_maxima | numeric | YES | — |

**Query base:**
```sql
SELECT id AS bodega_id, nombre, estado_id
FROM bodegas
WHERE cliente_id = :cliente_id AND estado_id = 1
ORDER BY nombre;
```

---

### 3.2 Módulo: Kardex v2 (Inventario — Read-Only)

**Propósito:** Consulta de stock y movimientos para sincronización bidireccional.

| Endpoint | Método | Descripción |
|---|---|---|
| `/kardex/stock/{codigointerno}` | GET | Stock consolidado **+** desglose por bodega |
| `/kardex/stock/bulk` | POST | Consulta masiva de stock (para cargar catálogo Ecommerce) |
| `/kardex/movements` | GET | Delta de movimientos desde cursor `(fecha,id)` para conciliación |

**Respuesta de stock:**
```json
{
  "codigo_interno": "PROD-001",
  "stock_total": 150,
  "bodegas": [
    { "bodega_id": 1, "bodega_nombre": "Principal", "stock": 100 },
    { "bodega_id": 2, "bodega_nombre": "Sucursal Norte", "stock": 50 }
  ]
}
```

Filtro opcional `?bodega_id=` → devuelve solo esa bodega pero mantiene estructura.

**Cursor de movimientos:**
- Query params: `since=<timestamp>`, `cursor=(fecha_movimiento,id)`, `limit`
- Ordenado por `(fecha_movimiento ASC, id ASC)` para consistencia.

**Schema de BD (tablas `kardexes` + `insumos`):**

| Tabla | Campo | Tipo | Notas |
|---|---|---|---|
| kardexes | id | integer | PK |
| kardexes | kardexkey | varchar(32) | Clave única |
| kardexes | cliente_id | smallint | Multi-tenant |
| kardexes | estado_id | smallint | 5 = aprobado |
| kardexes | bodega_id | integer | FK a bodegas |
| kardexes | insumo_id | integer | FK a insumos |
| kardexes | movimiento_id | smallint | Tipo de movimiento (1=entrada, 3=salida traslado, etc.) |
| kardexes | insumocantidad | numeric | Cantidad (+ entrada, - salida) |
| kardexes | insumosaldo | numeric | Saldo disponible |
| kardexes | saldoacumulado | numeric | Saldo acumulado |
| kardexes | lote | varchar(50) | Número de lote |
| kardexes | created_at | timestamp | Fecha del movimiento |
| kardexes | movimientoalmacen_id | bigint | FK a movimientoalmacens |
| insumos | id | integer | PK |
| insumos | codigointerno | varchar(16) | Código del producto |
| insumos | nombre | text | Nombre del producto |
| insumos | tipoproducto_id | smallint | 1=insumo, 2=producto terminado, 3=servicio, 4=combo |
| insumos | estado_id | smallint | 1 = activo |

**Queries clave:**

```sql
-- Stock consolidado + desglose por bodega
SELECT
    i.codigointerno,
    COALESCE(SUM(k.insumosaldo), 0) AS stock_total
FROM kardexes k
JOIN insumos i ON k.insumo_id = i.id
WHERE k.cliente_id = :cliente_id
    AND k.estado_id = 5  -- APROBADO
    AND i.codigointerno = :codigointerno
GROUP BY i.codigointerno;

-- Stock por bodega
SELECT
    b.id AS bodega_id,
    b.nombre AS bodega_nombre,
    COALESCE(SUM(k.insumosaldo), 0) AS stock
FROM kardexes k
JOIN insumos i ON k.insumo_id = i.id
JOIN bodegas b ON k.bodega_id = b.id
WHERE k.cliente_id = :cliente_id
    AND k.estado_id = 5
    AND i.codigointerno = :codigointerno
    AND b.estado_id = 1
GROUP BY b.id, b.nombre
ORDER BY b.nombre;
```

**Tipos de movimiento (catálogo 124):**
- Entradas: 1 (saldo inicial), 2 (orden compra), 4 (devolución venta), 13 (traslado entrada), 14 (ajuste +), 15 (entrada directa)
- Salidas: 3 (traslado salida), 5 (salida venta), 6 (devolución compra), 7 (consumo interno), 16 (salida directa), 17 (ajuste -)

---

### 3.3 Módulo: Sales Orders v2

**Propósito:** Registro de Órdenes de Venta desde el Ecommerce, consulta de estado.

| Endpoint | Método | Descripción |
|---|---|---|
| `/sales-orders` | POST | Crear orden de venta (estado: pendiente) |
| `/sales-orders/{id}` | GET | Consultar orden por ID |
| `/sales-orders` | GET | Listar órdenes con filtros (estado, fecha, etc.) |

**Notas:**
- ❌ **NO hay** endpoint para convertir orden en factura.
- El flujo es: Ecommerce crea orden → operador ESuite verifica y transforma manualmente → webhook notifica al Ecommerce.
- Estados: `draft` → `pending_verification` → `verified` → `invoiced` | `rejected`

**Schema de BD (tablas `ordenpedidos` + `ordenpedidodetalles`):**

| Tabla | Campo | Tipo | Notas |
|---|---|---|---|
| ordenpedidos | id | integer | PK |
| ordenpedidos | proveedor_id | integer | FK a proveedors |
| ordenpedidos | cliente_id | smallint | Empresa vendedora (multi-tenant) |
| ordenpedidos | sede_id | smallint | Sucursal |
| ordenpedidos | estado_id | smallint | 1=activo, 2=anulado, 3=pendiente, etc. |
| ordenpedidos | tipo | integer | 1=directa, 2=desde cotización, 3=desde comanda |
| ordenpedidos | tipodocumento_id | smallint | Tipo de documento |
| ordenpedidos | cotizacioneskey | varchar(32) | Clave única (MD5) |
| ordenpedidos | consecutivos | integer | Número consecutivo |
| ordenpedidos | valorinicial | numeric | Subtotal |
| ordenpedidos | valordescuento | numeric | Descuento total |
| ordenpedidos | valoriva | numeric | IVA |
| ordenpedidos | valorfinal | numeric | Total |
| ordenpedidos | valorporpagar | numeric | Por pagar |
| ordenpedidos | nota | text | Observaciones |
| ordenpedidos | formapago_id | smallint | Forma de pago |
| ordenpedidos | modalidadpago_id | smallint | Modalidad de pago |
| ordenpedidos | metodopago_id | smallint | Método de pago |
| ordenpedidos | creadopor_id | smallint | Usuario creador |
| ordenpedidos | created_at | timestamp | Fecha de creación |
| ordenpedidos | updated_at | timestamp | Fecha de actualización |
| ordenpedidodetalles | id | integer | PK |
| ordenpedidodetalles | ordenpedido_id | integer | FK a ordenpedidos |
| ordenpedidodetalles | insumo_id | integer | FK a insumos |
| ordenpedidodetalles | cantidad | smallint | Cantidad |
| ordenpedidodetalles | valorunidad | numeric | Precio unitario |
| ordenpedidodetalles | tasadescuento | numeric | % descuento |
| ordenpedidodetalles | valordescuento | numeric | Valor descuento |
| ordenpedidodetalles | tasaimpuesto | numeric | % impuesto |
| ordenpedidodetalles | valorimpuesto | numeric | Valor impuesto |
| ordenpedidodetalles | valortotal | numeric | Total línea |
| ordenpedidodetalles | estado_id | smallint | Estado del detalle |
| ordenpedidodetalles | indice | smallint | Orden de línea |

**Foreign keys relevantes:**
- `ordenpedidodetalles.ordenpedido_id` → `ordenpedidos.id`
- `ordenpedidos.proveedor_id` → `proveedors.id`
- `ordenpedidos.cliente_id` → `clientes.id`
- `ordenpedidos.sede_id` → `sedes.id`

**Query base para crear orden:**
```sql
INSERT INTO ordenpedidos (
    proveedor_id, cliente_id, sede_id, tipo, tipodocumento_id,
    cotizacioneskey, estado_id, formapago_id, modalidadpago_id,
    metodopago_id, moneda_id, tipoventa_id, vencefecha,
    creadopor_id, created_at, updated_at
) VALUES (
    :proveedor_id, :cliente_id, :sede_id, 1, :tipodocumento_id,
    :cotizacioneskey, 3, :formapago_id, :modalidadpago_id,
    :metodopago_id, 1, 0, :vencefecha,
    :creadopor_id, NOW(), NOW()
) RETURNING id;
```

---

### 3.4 Módulo: Webhooks

**Propósito:** Notificaciones salientes del API hacia el Ecommerce cuando occuren eventos relevantes.

#### Eventos a implementar:

| Evento | Descripción | Payload clave |
|---|---|---|
| `inventory.movement.created` | Nuevo movimiento de inventario (entrada, salida, ajuste) | `producto_id`, `bodega_id`, `cantidad`, `tipo`, `fecha` |
| `inventory.stock.changed` | Cambio relevante en stock (umbral, cambio significativo) | `producto_id`, `stock_anterior`, `stock_nuevo` |
| `sales_order.status_changed` | Cambio de estado de una orden | `orden_id`, `estado_anterior`, `estado_nuevo` |
| `sales_order.invoiced` | Orden transformada a factura en ESuite | `orden_id`, `factura_id`, `cufe`, `numero_factura` |

#### Infraestructura:

- **Tabla de suscripciones** (`webhook_subscriptions`) en master DB:
  - `id`, `client_id`, `url`, `events` (array), `secret_hmac`, `activo`, `created_at`
- **Tabla de entregas** (`webhook_deliveries`) para reintentos:
  - `id`, `subscription_id`, `event`, `payload`, `intentos`, `ultimo_estado`, `response_code`, `created_at`
- **Worker emisor**: reintentos exponenciales (1min, 5min, 15min, 1h), máximo 5 intentos.
- **Firma**: header `X-Signature` con HMAC-SHA256 del payload usando `secret_hmac`.

#### Endpoints de gestión (por cliente):

| Endpoint | Método | Descripción |
|---|---|---|
| `/webhooks` | POST | Crear suscripción |
| `/webhooks` | GET | Listar suscripciones |
| `/webhooks/{id}` | DELETE | Eliminar suscripción |

---

## 4. Historial de Cambios

### 4.1 Commit Inicial (2026-04-15)

```
ab30584 refactor: Eliminar módulos deprecated para redesign
```

**Archivos eliminados (12):**
- `app/api/routes/{invoices,sales_orders,kardex,credit_notes}.py`
- `app/services/{invoice_service,sales_order_service,kardex_service,credit_note_service}.py`
- `app/models/{invoices,sales_orders,kardex,credit_notes}.py`

**Líneas eliminadas:** 6,573

**Documentación creada en `contexto/deprecated/`:**
- `README.md`
- `sales_orders_v1.md`
- `kardex_v1.md`
- `invoices_v1.md`
- `credit_notes_v1.md`

**Actualización en `main.py`:**
- Removidos imports y routers de los 4 módulos eliminados
- Ajustado esquema OpenAPI (security requirements)

---

## 5. Pendientes (DDL y Próximos Pasos)

### 5.1 Esquemas Recibidos (2026-04-15)

Los esquemas de BD fueron extraídos y guardado en `contexto/tablas_schemas/`:

| Tabla | Archivo | Estado |
|---|---|---|
| `ordenpedidos` | [ordenpedidos.csv](tablas_schemas/ordenpedidos.csv) | ✅ Recibido |
| `ordenpedidodetalles` | [ordenpedidodetalles.csv](tablas_schemas/ordenpedidodetalles.csv) | ✅ Recibido |
| `kardexes` | [kardexes.csv](tablas_schemas/kardexes.csv) | ✅ Recibido |
| `bodegas` | [bodegas.csv](tablas_schemas/bodegas.csv) | ✅ Recibido |
| `insumos` | [insumos.csv](tablas_schemas/insumos.csv) | ✅ Recibido |
| Foreign keys | [foreign keys.csv](tablas_schemas/foreign keys.csv) | ✅ Recibido |
| Índices | [indices de las tablas.csv](tablas_schemas/indices de las tablas.csv) | ✅ Recibido |

### 5.2 Próximos Pasos (Orden Sugerido)

1. ✅ **DDL recibido** — esquemas documentados en `contexto/tablas_schemas/`
2. **Implementar módulo Bodegas** (el más simple, valida el patrón multi-tenant)
3. **Implementar módulo Kardex v2** (stock consolidado + movimientos)
4. **Implementar módulo Sales Orders v2** (registro + consulta, sin conversión)
5. **Implementar infraestructura de Webhooks** (tablas, worker, endpoints de gestión)
6. **Actualizar `contexto/GUIA_USO_API_CLIENTE.md`** con nuevos endpoints
7. **Tests de integración** (validar queries contra BD real)

---

## 6. Recursos Adicionales

- **CLAUDE.md** — Instrucciones del proyecto (comandos, arquitectura, API structure)
- **contexto/deprecated/** — Documentación histórica de módulos eliminados
- **contexto/tablas_schemas/** — Esquemas de tablas de ESuite (CSV exportados)
- **contexto/GUIA_USO_API_CLIENTE.md** — Guía actual del cliente (actualizar al final)

---

## 7. Glosario

| Término | Definición |
|---|---|
| ESuite | ERP empresarial (sistema autoritativo de facturas, inventario, órdenes) |
| Ecommerce | Sistema externo del cliente (tienda virtual, POS) |
| API Key | Credencial que identifica al cliente y su base de datos |
| Multi-tenant | Arquitectura donde cada cliente tiene su propia BD ESuite |
| CUFE | Clave Única de Factura Electrónica (identificador DIAN) |
| Kardex | Sistema de inventario perpetuo (FIFO) |
| Cursor | Punto de restauración para paginación robusta (fecha + id) |
| Webhook | Notificación HTTP saliente del API hacia el Ecommerce |
| HMAC | Hash-based Message Authentication Code (firma de webhooks) |

---

*Documento actualizado el 2026-04-15 — Versión 1.1 — DDL recibido y documentado.*