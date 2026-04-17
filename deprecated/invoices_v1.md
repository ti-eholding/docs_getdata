# Invoices v1 — Deprecado

**Fecha de deprecación:** 2026-04-15
**Reemplazo:** Ninguno en este API. La generación de Factura Electrónica DIAN es **competencia exclusiva del ERP ESuite**.

## Razón de la deprecación

El módulo de Invoices v1 permitía a clientes externos (POS) **crear facturas con CUFE pre-emitido**, descontar inventario vía `KardexService`, y persistirlas en la BD del cliente. Esto se eliminó porque:

1. **Acoplamiento incorrecto con kardex**: la facturación disparaba mutaciones de inventario desde el API, duplicando la lógica que ya hace el ERP.
2. **Facturación electrónica = responsabilidad del ERP**: el cliente decide desde su módulo de facturas dentro del software ESuite cuándo transformar una orden de venta en factura DIAN. El API no debe ser un canal alternativo de emisión.
3. **Riesgo fiscal**: aceptar `diancufe` desde fuera del ERP introduce una vía de inconsistencia con el repositorio oficial ante la DIAN.
4. **El nuevo flujo Ecommerce ↔ ESuite** sólo requiere que el Ecommerce **registre Órdenes de Venta**, no facturas. La transformación a factura ocurre dentro de ESuite y, opcionalmente, se notifica vía webhook.

## Endpoints expuestos (v1)

Todos bajo prefijo `/api/v1/invoices`:

| Método | Path | Propósito |
|---|---|---|
| POST | `/validate` | Validar payload de factura (raw o base64) sin guardar |
| POST | `/single` | Procesar una factura individual (raw o base64) |
| POST | `/batch` | Procesar lote de facturas (max 100) |

Soporte dual: **payload raw JSON** o **payload base64-encoded** (vía `app/models/base64_invoices.py`) para clientes que no podían enviar JSON limpio.

## Modelos Pydantic destacados

### `InvoiceRequest` — cabecera de factura

Campos críticos:

- **Identificación**: `consecutivo`, `fecha_emision`, `hora_emision`, `fecha_vencimiento`, `plazodias`
- **Cliente/Vendedor**: `cliente_id`, `proveedor` (ProveedorRequest), `sede_id`, `creadopor_id`
- **Inventario**: `bodega_id` (requerido si `afectar_inventario=True`), `afectar_inventario` (default True), `es_cotizacion` (default False, no afecta inventario)
- **Totales**: `valorinicial`, `valordescuento`, `valoriva`, `valorfinal`, `totalbruto`
- **Configuración**: `formapago_id`, `modalidadpago_id`, `tipoventa_id`, `trm`, `cencosto_id`
- **Series**: `clienteserialfacturas_id` (POS), `clienteseriafacturaelectronica_id`
- **DIAN**: `dianenviado`, `diantrackid` (max 32), `diancufe` (requerido, max 128), `diandataqr`
- **Detalles**: `List[InvoiceDetail]` (min 1)
- **Pagos**: `List[PaymentMethod]` (min 1)
- **Retenciones**: `Optional[List[TaxRetention]]`

### `InvoiceDetail` — línea de detalle

- `codigointerno` (string), `insumo_id` opcional, `cantidad`, `valorunidad`, `valortotal`
- Descuentos e impuestos resumidos
- `tipoproducto_id` (1=Insumo, 2=Producto, 3=Servicio, 4=Combo) — auto-obtenido si no se envía
- `subcuenta_venta` para imputación contable

### `PaymentMethod`

- `metodopago_id`, `valor`, `moneda_id`, `trm`, `referencia`, `banco_id`, `numero_cheque`

### `TaxRetention`

- `tiporetencion_id` (mapea a `contableretencion_id`), `baseretencion`, `tasa_retencion`, `valorretencion`, `subcuenta`, `codigo_dian`

## Validaciones de negocio (v1)

- `cliente_id` requerido.
- `plazodias > 0` requerido cuando `formapago_id == 11` (crédito).
- `clienteserialfacturas_id` requerido.
- `diancufe` no puede ser vacío ni whitespace.
- `bodega_id` requerido cuando `afectar_inventario=True` y NO es cotización.
- `fecha_vencimiento >= fecha_emision`.

## Integración con Kardex (la razón principal del bloqueo)

`InvoiceService.process_invoice` ejecutaba:

1. Validación de stock previa por cada línea de detalle (`KardexService.validar_stock_disponible`).
2. Si `afectar_inventario=True` y NO es cotización: descontaba inventario tras insertar la factura.
3. Manejaba `InsufficientStockError` con HTTP 400 detallando `insumo_id`, `codigo`, `nombre`, `requerido`, `disponible`.

Esta dependencia es la principal razón para deprecar invoices junto con kardex v1.

## Tablas de ESuite involucradas

```
facturaventas                  (cabecera)
facturaventadetalles           (líneas)
facturaventametodopagos        (pagos)
facturaventaretenciones        (retenciones)
clienteserialfacturas          (configuración de series POS)
clienteseriefacturaelectronicas (configuración serie electrónica)
kardexes / movimientoalmacens  (vía KardexService)
contableretencions             (tipos de retención)
catalogodetalle                (formapago, modalidadpago, etc.)
```

## Lo que SÍ puede sobrevivir / reaprovecharse

1. **Validaciones de DIAN**: `diancufe` no vacío, formato, longitud máxima 128.
2. **Validación cruzada `formapago_id == 11 → plazodias`**: regla de negocio válida que se podría usar en órdenes de venta (cuando una orden es a crédito).
3. **Soporte base64** (`app/models/base64_invoices.py`): patrón útil si en el futuro algún cliente requiere wrapping; mantener archivo aunque las factura ya no exista (revisar uso real).
4. **`PaymentMethod` y `TaxRetention`**: modelos genéricos reutilizables si órdenes de venta necesitan declarar pagos/retenciones esperadas.
5. **`ProveedorRequest`**: sigue siendo el modelo canónico de tercero (no se elimina).

## Lo que NO debe sobrevivir

1. ❌ Endpoints de creación/validación de facturas.
2. ❌ Recepción de `diancufe` desde fuera del ERP.
3. ❌ Acople con `KardexService` para descontar inventario.
4. ❌ Procesamiento batch (max 100).
5. ❌ Lógica de `afectar_inventario` / `es_cotizacion`.

## Archivos eliminados

- `app/api/routes/invoices.py` (473 LOC)
- `app/services/invoice_service.py` (740 LOC)
- `app/models/invoices.py` (219 LOC)

> **Nota**: `app/models/base64_invoices.py` se evalúa por separado. Si no es usado por ningún otro módulo activo, también se elimina.

Documentación previa relacionada: `contexto/API_DOCUMENTATION.md`, `contexto/IMPLEMENTATION_STATUS.md`, `contexto/SCHEMA_FIXES.md`, `contexto/CAMBIOS_CAMPOS_ACTUALIZADOS.md`, `contexto/funcionalidad_base64.md`.

## Flujo correcto post-rediseño

```
┌──────────┐   POST /sales-orders   ┌───────┐   (cliente promueve   ┌───────┐
│ Ecommerce│ ─────────────────────► │ ESuite│ ───── manualmente ──► │ DIAN  │
│          │                        │  API  │   en módulo facturas  │       │
│          │                        │       │   del ERP ESuite)     │       │
│          │ ◄──── webhook ──────── │       │ ◄──────────────────── │       │
│          │  sales_order.invoiced  │       │                       │       │
└──────────┘   (CUFE, número, etc)  └───────┘                       └───────┘
```
