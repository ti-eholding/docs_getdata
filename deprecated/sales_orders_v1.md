# Sales Orders v1 — Deprecado

**Fecha de deprecación:** 2026-04-15
**Reemplazado por:** Sales Orders v2 (en diseño — alcance reducido a registro/consulta para integración Ecommerce ↔ ESuite)

## Razón de la deprecación

El módulo v1 fue diseñado como un **CRUD complejo de creación de órdenes** asumiendo un cliente que envía datos completos (cabecera + detalles + impuestos + retenciones + adjuntos), con cálculos monetarios en el lado del API. Este alcance no se alinea con el caso de uso real:

- El Ecommerce sólo necesita **registrar** una intención de venta para que ESuite la procese.
- Toda la lógica de **transformación a Factura Electrónica DIAN** debe vivir dentro del ERP ESuite, no aquí.
- Los cálculos monetarios duplicaban lógica que ya existe en ESuite y eran fuente de inconsistencias.
- El batch processing acoplaba la API a un patrón de ingesta masiva que no aplica al flujo Ecommerce (transacciones puntuales, no lotes).

## Endpoints expuestos (v1)

Todos bajo prefijo `/api/v1/sales-orders`:

| Método | Path | Propósito |
|---|---|---|
| POST | `/validate` | Validar payload sin guardar |
| POST | `/single` | Procesar una orden de venta |
| POST | `/batch` | Procesar lote de órdenes (max 50) |

## Lógica de negocio relevante

### Reglas y validaciones (`SalesOrderService.validate_sales_order`)

- `tipo` debía ser `1` (orden directa). Valores `2` (desde cotización) y `3` (desde comanda) declarados en el modelo pero rechazados por el servicio.
- Validación de existencia con `estado_id = 1` (activo) sobre:
  - `clientes.id` (empresa vendedora — nuestra empresa)
  - `sedes.id` (sucursal/centro operativo)
  - `insumos.id` (cada producto del detalle)
  - `proveedors.identificacion` (cliente comprador)
  - `catalogodetalle` con `catalogotitulo_id = 111` para `formapago_id`
  - `catalogodetalle` con `catalogotitulo_id = 161` para `modalidadpago_id`
- Detalles no podían estar vacíos (`min_items=1`).
- `vencefecha` no podía ser anterior a hoy.

### Cálculos automáticos (`SalesOrderDetail.calculate_values`)

```
descuentounidad     = valorunidad * (tasadescuento / 100)
valordescuento      = descuentounidad * cantidad
valor_post_desc     = valorunidad - descuentounidad
total_pre_imp       = valor_post_desc * cantidad
valorimpuesto       = total_pre_imp * (tasaimpuesto / 100)
impuestounidad      = valor_post_desc * (tasaimpuesto / 100)
valortotal          = total_pre_imp + valorimpuesto
```

`valorunidad` y `tasaimpuesto` se autocompletaban desde la tabla `insumos` y `insumoimpuestos + contableivatipos` si no se enviaban.

### Persistencia

- Tabla cabecera: **`ordenpedidos`** (con `cotizacioneskey` MD5 único generado server-side y `estado_id = 3` Pendiente).
- Tabla detalle: **`ordenpedidodetalles`** (con `estado_id = 1` Activo).
- Adjuntos: **`ordenpedidoarchivos`** (campos `archivo`, `nombre`, `observacion`).
- Toda la operación se ejecutaba dentro de una transacción asyncpg.
- `creadopor` se hardcodeó temporalmente a `6` en lugar de extraer del JWT (deuda técnica conocida).
- Antes de insertar, se llamaba a `ProviderService._insert_proveedor` para upsert del tercero comprador.

### Modelos Pydantic destacados

- `SalesOrderRequest` — cabecera con ~30 campos opcionales (totales, impuestos, monedas, CRM, plazos, etc.)
- `SalesOrderDetail` — línea de detalle con cálculo encapsulado
- `BatchSalesOrderRequest` — wrapper de lote con `validate_only` y `continue_on_error`
- `SalesOrderValidationRequest`, `SalesOrderFile`, `SalesOrderTracking`

## Tablas de ESuite involucradas

```
ordenpedidos           (cabecera)
ordenpedidodetalles    (líneas)
ordenpedidoarchivos    (adjuntos)
clientes               (empresa vendedora)
sedes                  (sucursales)
insumos                (productos/servicios)
insumoimpuestos        (impuestos por producto)
contableivatipos       (tasas de IVA)
proveedors             (terceros)
catalogodetalle        (catálogos: formapago=111, modalidadpago=161, tipodocumento=197)
```

## Lo que SÍ debe sobrevivir en el rediseño v2

1. **Validación de existencia previa** de cliente/sede/proveedor/productos en la BD del cliente — patrón correcto.
2. **Generación de `cotizacioneskey`** server-side (MD5 con timestamp+ids+random) para idempotencia.
3. **Uso de transacciones asyncpg** envolviendo cabecera + detalles.
4. **Upsert del proveedor** vía `ProviderService` antes de la orden.

## Lo que NO debe sobrevivir

1. ❌ Cálculos monetarios server-side (delegar a ESuite o exigirlos del cliente).
2. ❌ Endpoint `/batch` (no aplica al flujo Ecommerce → orden puntual).
3. ❌ `creadopor` hardcodeado.
4. ❌ Acople con `audit_logger.log_invoice_*` que mezcla órdenes y facturas semánticamente.
5. ❌ Adjuntos (`SalesOrderFile`) — no es necesidad del Ecommerce.
6. ❌ Mezcla de "orden directa" con "desde cotización/comanda" en el mismo endpoint.

## Archivos eliminados

- `app/api/routes/sales_orders.py` (341 LOC)
- `app/services/sales_order_service.py` (527 LOC)
- `app/models/sales_orders.py` (237 LOC)

Documentación previa relacionada (también deprecada): `contexto/SALES_ORDERS_ENDPOINTS_DOCUMENTATION.md`.
