# Credit Notes / Debit Notes v1 — Deprecado

**Fecha de deprecación:** 2026-04-15
**Reemplazo:** Ninguno en este API. La emisión de Notas de Crédito/Débito es **competencia exclusiva del ERP ESuite** (mismo principio que la facturación electrónica).

## Razón de la deprecación

El módulo fue construido para permitir a clientes externos crear notas de crédito/débito que **modifican saldos contables** (`facturas.porpagar`, `contablefacturas.porpagar`, `contabledocsoportes.porpagar`) y registran movimientos en tablas contables (`contablenotascreditos`, `contablenotacreditoconceptos`, `contablenotascreditoretenciones`, `contablenotacreditopagos`). Problemas:

1. **Mal construido**: lógica acoplada, validaciones inconsistentes (varias rutas comentadas/deshabilitadas — `GET /{id}`, `GET /`, `POST /{id}/void`), endpoints de consulta y anulación nunca expuestos.
2. **Responsabilidad fuera de alcance**: las notas son ajustes contables/fiscales que afectan saldos pendientes y reportes DIAN. Permitir su creación desde un API externo (Ecommerce, POS) es un riesgo fiscal análogo al de facturas.
3. **Mismo patrón que invoices v1**: aceptaba `diancufe` y `diantrackid` desde el cliente, lo que abre la puerta a inconsistencias con el repositorio oficial DIAN.
4. **No alineado con flujo Ecommerce ↔ ESuite**: el Ecommerce no necesita emitir notas; si requiere registrar una devolución/ajuste, debe hacerlo el operador desde el ERP.

## Endpoints expuestos (v1)

Todos bajo prefijo `/api/v1/credit-notes`:

| Método | Path | Estado | Propósito |
|---|---|---|---|
| POST | `/validate` | Activo | Validar payload sin crear |
| POST | `/single` | Activo | Crear nota individual |
| POST | `/batch` | Activo | Crear hasta 100 notas en lote |
| GET | `/{credit_note_id}` | **Comentado** | Consultar nota por ID |
| GET | `/` | **Comentado** | Listar con filtros + paginación |
| POST | `/{credit_note_id}/void` | **Comentado** | Anular (solo cambia `estado_id` a 2, no revierte ajustes) |

## Modelo de datos

### `CreditNoteRequest` — cabecera

- **Multi-tenant**: `cliente_id`
- **Tercero**: `proveedor` (`ProveedorRequest`)
- **Documento afectado**:
  - `tipodocumentointerno_id` — validado a `3` (Factura Venta) únicamente en runtime (en docstring se mencionan también 2=Soporte, 4=Compra, pero el validador los rechaza)
  - `numerodocumento` — consecutivo de la factura afectada
- **Datos de la nota**: `prefijo` (auto desde `clienteserialfacturas`), `fechaemision`, `motivonotadian` (catálogo `190`), `naturaleza` (`credito` | `debito`), `descripcion`, `creadopor_id`
- **Configuración contable**: `subcuenta_id` o `subcuenta_codigo`, `clienteserialfactura_id` (auto)
- **Totales**: `totalbruto`, `valordescuentos`, `valorretenciones`, `valorimpuestos`, `totalneto`
- **Colecciones**: `conceptos` (min 1), `retenciones` (opt), `pagos` (opt)
- **DIAN**: `dianenviado` (default `False`), `diantrackid` (max 32), `diancufe` (max 128), `diandataqr`

### `CreditNoteConceptRequest`

- Subcuenta por `subcuenta_id` **o** `subcuenta_codigo` (al menos uno)
- `precio`, `cantidad`, `tasadescuento` (0–99.99), `valordescuento`, `impuesto_id` (FK `contableivatipos`), `valorimpuesto`, `totalsubcuenta`, `descripcion`
- Sede por `sede_id` o `sede_nombre`; centro de costo por `cencosto_id` o `cencosto_nombre`
- `item_id` (FK `insumos`)

### `CreditNoteRetentionRequest`

- `tiporetencion_id` (FK `contableretencions`), `baseretencion`, `valorretencion`
- Subcuenta + sede + centro de costo (por id o por nombre/código)

### `CreditNotePaymentRequest`

- `subcuentapago_id`, `moneda_id`, `formapago_id`, `valorpago`

### `BatchCreditNoteRequest`

- `batch_id`, `credit_notes` (1–100), `continue_on_error` (default `True`)

## Lógica del servicio (`CreditNoteService`)

### Validación (`validate_credit_note`)

- Resuelve subcuenta por id o por código contable.
- Resuelve sede y centro de costo por id o por nombre.
- Valida cada concepto/retención/pago contra catálogos de la BD del cliente.
- Verifica existencia del **documento afectado** (factura) para extraer `prefijo` y `clienteserialfactura_id`.

### Creación (`create_credit_note`)

1. Resuelve `prefijo` y `clienteserialfactura_id` desde el documento afectado si no se enviaron.
2. Inserta cabecera en `contablenotascreditos`.
3. Inserta líneas en `contablenotacreditoconceptos`.
4. Inserta retenciones en `contablenotascreditoretenciones`.
5. Inserta pagos en `contablenotacreditopagos`.
6. **Actualiza saldo del documento afectado** (`facturas`, `contablefacturas` o `contabledocsoportes`):
   - Naturaleza `credito` → `porpagar = porpagar - valor`
   - Naturaleza `debito`  → `porpagar = porpagar + valor`

### Anulación (`void_credit_note`, deshabilitada)

- Sólo cambia `estado_id` a `2` en `contablenotascreditos`.
- **No revierte el ajuste al saldo** del documento afectado — deuda funcional conocida.

### Lote (`process_batch`)

- Recorre la lista, llama `create_credit_note` por cada una, agrega resultados.
- Respeta `continue_on_error`.

## Tablas de ESuite involucradas

```
contablenotascreditos              (cabecera)
contablenotacreditoconceptos       (líneas)
contablenotascreditoretenciones    (retenciones aplicadas)
contablenotacreditopagos           (pagos asociados)
clienteserialfacturas              (resolución de prefijo y serial)
contablesubcuentas                 (resolución por código)
sedes                              (resolución por nombre)
cencostos                          (resolución por nombre)
contableivatipos                   (impuestos)
contableretencions                 (tipos de retención)
catalogodetalle                    (motivonotadian: catálogo 190)
facturas / contablefacturas /      (documentos afectados — saldo porpagar)
contabledocsoportes
```

## Lo que SÍ podría reaprovecharse en el futuro

1. **Patrón de "resolución dual"** (id o código/nombre) en `_resolve_subcuenta_id`, `_resolve_sede_id`, `_resolve_cencosto_id` — útil cuando el cliente externo no conoce IDs internos.
2. **Validación contra catálogos de catálogodetalle** (motivos DIAN, etc.).
3. **Mapeo `tipodocumentointerno_id` → tabla afectada** (`facturas` / `contablefacturas` / `contabledocsoportes`).

## Lo que NO debe sobrevivir

1. ❌ Endpoints de creación/validación/anulación de notas crédito/débito.
2. ❌ Recepción de `diancufe` / `diantrackid` desde fuera del ERP.
3. ❌ Mutación directa de `porpagar` en tablas de facturas/documentos soporte.
4. ❌ Procesamiento batch.
5. ❌ Lógica de anulación que no revierte ajustes (deuda funcional, no replicar).

## Archivos eliminados

- `app/api/routes/credit_notes.py` (387 LOC)
- `app/services/credit_note_service.py` (1061 LOC)
- `app/models/credit_notes.py` (171 LOC)

## Flujo correcto post-rediseño

Si el Ecommerce necesita reflejar una devolución o ajuste:

```
┌──────────┐   (operador registra la       ┌───────┐
│ Ecommerce│    devolución manualmente     │ ESuite│
│          │    en el ERP ESuite)          │  ERP  │
│          │                               │       │
│          │ ◄──── webhook ──────────────  │       │
│          │  inventory.movement.created   │       │
│          │  (o un evento futuro:         │       │
│          │   sales_order.refunded)       │       │
└──────────┘                               └───────┘
```
