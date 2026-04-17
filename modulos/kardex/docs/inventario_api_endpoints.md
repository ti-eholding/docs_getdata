# Inventario - Documentacion de Endpoints API

## Indice

1. [Conceptos fundamentales](#1-conceptos-fundamentales)
2. [POST /kardex/validate-stock](#2-post-kardexvalidate-stock)
3. [POST /kardex/entry](#3-post-kardexentry)
4. [POST /kardex/exit](#4-post-kardexexit)
5. [POST /kardex/transfer](#5-post-kardextransfer)
6. [POST /kardex/void/{id}](#6-post-kardexvoidid)
7. [GET /kardex/stock/{codigointerno}](#7-get-kardexstockcodigointerno)
8. [GET /kardex/movements/{codigointerno}](#8-get-kardexmovementscodigointerno)
9. [Diagrama de afectacion por factura de venta](#9-afectacion-automatica-por-factura-de-venta)
10. [Tabla resumen de efectos en base de datos](#10-tabla-resumen-de-efectos-en-base-de-datos)

---

## 1. Conceptos fundamentales

### Tablas afectadas

| Tabla | Proposito |
|-------|-----------|
| `movimientoalmacen` | Cabecera del movimiento. Un registro por operacion (entrada, salida, traslado, anulacion). |
| `kardexes` | Detalle del movimiento. Uno o mas registros por cada item. Contiene saldo, costo y trazabilidad FIFO. |
| `insumos` | Catalogo de productos. Se consulta para resolver `codigointerno` → `insumo_id`. |
| `insumocombos` | Componentes de productos tipo COMBO. Se consulta al descontar combos. |

### Tipos de movimiento (MovimientoTipo)

Los tipos corresponden al **catalogo 124** de `catalogodetalle` en ESuite.

#### Tipos de ENTRADA (suman stock)

| ID | Nombre | Uso tipico |
|----|--------|------------|
| 1 | SALDO_INICIAL | Carga inicial de inventario |
| 2 | ORDEN_COMPRA | Recepcion de mercancia por compra |
| 4 | DEVOLUCION_VENTA | Cliente devuelve producto |
| 13 | TRASLADO_ENTRADA | Recepcion en bodega destino (generado automaticamente por /transfer) |
| 14 | AJUSTE_INVENTARIO_POSITIVO | Conteo fisico revela mas stock del registrado |
| 15 | ENTRADA_DIRECTA | Entrada general sin documento de origen (valor por defecto) |

#### Tipos de SALIDA (restan stock)

| ID | Nombre | Uso tipico |
|----|--------|------------|
| 3 | TRASLADO_SALIDA | Despacho desde bodega origen (generado automaticamente por /transfer) |
| 5 | SALIDA_VENTA | Despacho por factura de venta (generado por afectar_inventario) |
| 6 | DEVOLUCION_COMPRA | Devolucion de mercancia a proveedor |
| 7 | CONSUMO_INTERNO | Uso interno (limpieza, muestras, etc.) |
| 16 | SALIDA_DIRECTA | Salida general sin documento destino (valor por defecto) |
| 17 | AJUSTE_INVENTARIO_NEGATIVO | Conteo fisico revela menos stock del registrado |

### Tipos de producto (TipoProducto)

| ID | Nombre | Maneja inventario? | Comportamiento |
|----|--------|--------------------|----------------|
| 1 | INSUMO | Si | Descuenta directamente del kardex |
| 2 | PRODUCTO_TERMINADO | Si | Descuenta directamente del kardex |
| 3 | SERVICIO | No | Se ignora en operaciones de inventario |
| 4 | COMBO | Si (componentes) | Descuenta cada componente individualmente |
| 5 | INSUMO_TIPO5 | Si | Descuenta directamente del kardex |

### Estados

| Entidad | Estado | ID | Significado |
|---------|--------|----|-------------|
| movimientoalmacen | ACTIVO | 1 | Movimiento vigente |
| movimientoalmacen | ANULADO | 9 | Movimiento anulado |
| kardexes | APROBADO | 5 | Registro de kardex valido para calculo de stock |

### Autenticacion

Todos los endpoints requieren:
- **JWT Token** en header `Authorization: Bearer <token>` (autenticacion de usuario)
- **API Key** en header `X-API-Key: <key>` (identifica al cliente/tenant)

Ademas, cada endpoint recibe por **query parameters**:
- `cliente_id`: ID del tenant dentro de la base de datos ESuite
- `usuario_id`: ID del usuario que realiza la operacion (para auditoria)

---

## 2. POST /kardex/validate-stock

**Valida que haya stock suficiente para una lista de productos sin modificar nada.**

### Request

```
POST /api/v1/kardex/validate-stock
```

```json
{
    "bodega_id": 1,
    "items": [
        {"codigointerno": "PROD001", "cantidad": 10},
        {"codigointerno": "PROD002", "cantidad": 5}
    ]
}
```

### Que hace internamente

1. Por cada item, busca el producto en `insumos` por `codigointerno`.
2. Segun el `tipoproducto_id`:
   - **Tipo 1, 2, 5 (productos simples):** Calcula `SUM(insumosaldo)` en `kardexes` donde `bodega_id`, `estado_id=5`, `insumosaldo > 0`.
   - **Tipo 4 (combo):** Busca componentes en `insumocombos`, calcula stock de cada componente, y retorna el minimo de combos posibles.
   - **Tipo 3 (servicio):** Retorna 0 (no maneja inventario).
3. Compara stock disponible vs cantidad requerida.

### Efecto en base de datos

**Ninguno.** Es una operacion de solo lectura.

### Response

```json
{
    "valido": false,
    "items": [
        {
            "codigointerno": "PROD001",
            "insumo_id": 42,
            "nombre": "Producto Ejemplo",
            "cantidad_disponible": 8,
            "cantidad_requerida": 10,
            "suficiente": false,
            "lotes_disponibles": []
        },
        {
            "codigointerno": "PROD002",
            "insumo_id": 55,
            "nombre": "Otro Producto",
            "cantidad_disponible": 20,
            "cantidad_requerida": 5,
            "suficiente": true,
            "lotes_disponibles": []
        }
    ],
    "mensaje": "Stock insuficiente para algunos items"
}
```

### Cuando usarlo

- Antes de crear una factura de venta con `afectar_inventario=true`.
- Para mostrar al usuario si puede completar un pedido.
- No bloquea stock; otro proceso podria consumirlo entre la validacion y la factura.

---

## 3. POST /kardex/entry

**Crea un movimiento de entrada de inventario. Suma stock.**

### Request

```
POST /api/v1/kardex/entry?cliente_id=1&usuario_id=10
```

```json
{
    "bodega_id": 1,
    "movimiento_id": 2,
    "nota": "Recepcion de compra OC-2024-001",
    "fecha": "2026-03-17",
    "proveedor_id": 5,
    "items": [
        {
            "codigointerno": "PROD001",
            "cantidad": 100,
            "valor": 15000,
            "valordescuento": 50000,
            "lote": "LOTE-2026-03",
            "fecha_vencimiento": "2027-03-17",
            "nota": "Primera entrega"
        },
        {
            "codigointerno": "PROD002",
            "cantidad": 50,
            "valor": 8000,
            "valordescuento": 0
        }
    ]
}
```

### Que hace internamente (paso a paso)

```
INICIO TRANSACCION
│
├─ 1. Crear cabecera en movimientoalmacen
│     INSERT INTO movimientoalmacen (
│         tipo_id=2,         -- ORDEN_COMPRA
│         estado_id=1,       -- ACTIVO
│         bodega_id=1,
│         cliente_id=1,
│         creadopor=10,
│         nota='Recepcion de compra OC-2024-001',
│         fecha='2026-03-17',
│         proveedor_id=5
│     ) → movimientoalmacen_id = 501
│
├─ 2. Para cada item:
│     │
│     ├─ 2a. Resolver insumo
│     │     SELECT id, tipoproducto_id, nombre FROM insumos
│     │     WHERE codigointerno = 'PROD001' AND estado_id = 1
│     │     → insumo_id = 42
│     │
│     ├─ 2b. Obtener saldo actual (con FOR UPDATE para lock)
│     │     SELECT saldoacumulado FROM kardexes
│     │     WHERE insumo_id=42 AND bodega_id=1
│     │     ORDER BY id DESC LIMIT 1
│     │     → saldo_actual = 200
│     │
│     ├─ 2c. Calcular costo unitario neto
│     │     valor_neto = (15000 * 100 - 50000) / 100 = 14500
│     │
│     └─ 2d. Crear registro kardex
│           INSERT INTO kardexes (
│               kardexkey     = 'a3f2...md5...',
│               cliente_id    = 1,
│               estado_id     = 5,           -- APROBADO
│               insumo_id     = 42,
│               bodega_id     = 1,
│               movimiento_id = 2,           -- ORDEN_COMPRA
│               insumocantidad = +100,       -- POSITIVO (entrada)
│               insumovalor    = 14500,      -- Costo unitario neto
│               insumosaldo    = 100,        -- Todo disponible para FIFO
│               saldoacumulado = 300,        -- 200 + 100
│               movimientoalmacen_id = 501,
│               lote = 'LOTE-2026-03',
│               fecha_vencimiento = '2027-03-17',
│               creadopor = 10
│           ) → kardex_id = 1050
│
│     (repite para PROD002...)
│
COMMIT TRANSACCION
```

### Campos clave en kardexes (entrada)

| Campo | Valor | Explicacion |
|-------|-------|-------------|
| `insumocantidad` | +100 | **Positivo** = entrada |
| `insumovalor` | 14500 | Costo unitario neto despues de descuento |
| `insumosaldo` | 100 | Cantidad disponible para ser consumida por FIFO |
| `saldoacumulado` | 300 | Total acumulado en esa bodega (saldo_anterior + cantidad) |
| `kardex_id` | NULL | No referencia a otro registro (es registro padre) |

### Response

```json
{
    "success": true,
    "movimientoalmacen_id": 501,
    "movimientos_creados": 2,
    "detalles": [
        {
            "insumo_id": 42,
            "codigointerno": "PROD001",
            "cantidad": 100,
            "valor_unitario": 14500,
            "saldoacumulado": 300,
            "kardex_id": 1050
        }
    ]
}
```

---

## 4. POST /kardex/exit

**Crea un movimiento de salida de inventario usando el algoritmo FIFO. Resta stock.**

### Request

```
POST /api/v1/kardex/exit?cliente_id=1&usuario_id=10
```

```json
{
    "bodega_id": 1,
    "movimiento_id": 7,
    "nota": "Consumo interno para limpieza",
    "items": [
        {"codigointerno": "PROD001", "cantidad": 25},
        {"codigointerno": "PROD002", "cantidad": 10, "lote": "LOTE-2026-01"}
    ]
}
```

### Que hace internamente (paso a paso)

```
INICIO TRANSACCION
│
├─ 1. PRE-VALIDAR stock de TODOS los items (antes de modificar nada)
│     Para cada item:
│     │
│     ├─ Resolver insumo por codigointerno
│     │
│     ├─ SELECT id FROM kardexes WHERE bodega_id=1 AND insumo_id=42
│     │   AND estado_id=5 FOR UPDATE          ← Lock para evitar race condition
│     │
│     ├─ SELECT SUM(insumosaldo) FROM kardexes
│     │   WHERE insumo_id=42 AND bodega_id=1
│     │   AND estado_id=5 AND insumosaldo > 0
│     │   → stock = 300
│     │
│     └─ Si 300 < 25 → ERROR InsufficientStockError (se aborta TODO)
│
│     ✓ Todos los items tienen stock suficiente. Continuar.
│
├─ 2. Crear cabecera en movimientoalmacen
│     INSERT → movimientoalmacen_id = 502
│
├─ 3. Consumir stock FIFO para cada item
│     │
│     │  ┌─────────────── ALGORITMO FIFO ───────────────┐
│     │  │                                               │
│     │  │  Obtener registros con saldo > 0,             │
│     │  │  ordenados por:                               │
│     │  │    1. fecha_vencimiento ASC NULLS LAST        │
│     │  │    2. created_at ASC                          │
│     │  │                                               │
│     │  │  Ejemplo para PROD001 (necesita 25):          │
│     │  │                                               │
│     │  │  kardex #1001: saldo=10, valor=12000,         │
│     │  │                lote=LOTE-2025-11, venc=2026-06│
│     │  │  kardex #1020: saldo=50, valor=13000,         │
│     │  │                lote=LOTE-2026-01, venc=2026-12│
│     │  │  kardex #1050: saldo=100, valor=14500,        │
│     │  │                lote=LOTE-2026-03, venc=2027-03│
│     │  │                                               │
│     │  │  Iteracion 1: kardex #1001                    │
│     │  │    descontar = min(10, 25) = 10               │
│     │  │    pendiente = 25 - 10 = 15                   │
│     │  │    UPDATE kardexes SET insumosaldo = 0        │
│     │  │      WHERE id = 1001                          │
│     │  │    INSERT kardex salida (insumocantidad=-10,  │
│     │  │      kardex_id=1001, insumovalor=12000)       │
│     │  │                                               │
│     │  │  Iteracion 2: kardex #1020                    │
│     │  │    descontar = min(50, 15) = 15               │
│     │  │    pendiente = 15 - 15 = 0                    │
│     │  │    UPDATE kardexes SET insumosaldo = 35       │
│     │  │      WHERE id = 1020                          │
│     │  │    INSERT kardex salida (insumocantidad=-15,  │
│     │  │      kardex_id=1020, insumovalor=13000)       │
│     │  │                                               │
│     │  │  pendiente = 0 → Completado                   │
│     │  └───────────────────────────────────────────────┘
│     │
│     │  Costo total item = (10 * 12000) + (15 * 13000) = 315,000
│     │
│     (repite para PROD002 con filtro de lote...)
│
COMMIT TRANSACCION
```

### Campos clave en kardexes (salida)

| Campo | Valor | Explicacion |
|-------|-------|-------------|
| `insumocantidad` | -10 | **Negativo** = salida |
| `insumovalor` | 12000 | Costo unitario heredado del lote consumido |
| `insumosaldo` | 0 | **Siempre 0** en registros de salida |
| `saldoacumulado` | 290 | Total actualizado (300 - 10) |
| `kardex_id` | 1001 | **Referencia al registro padre** (del cual se consumio) |

### Codigos de error

| HTTP | Codigo | Cuando |
|------|--------|--------|
| 409 | InsufficientStockError | No hay stock suficiente para algun item |
| 400 | KardexServiceError | Producto no encontrado, tipo de movimiento invalido |

### Response

```json
{
    "success": true,
    "movimientoalmacen_id": 502,
    "movimientos_creados": 3,
    "costo_total": 395000,
    "detalles": [
        {
            "insumo_id": 42,
            "codigointerno": "PROD001",
            "kardex_origen_id": 1001,
            "cantidad_tomada": 10,
            "valor_unitario": 12000,
            "lote": "LOTE-2025-11",
            "saldo_restante": 0
        },
        {
            "insumo_id": 42,
            "codigointerno": "PROD001",
            "kardex_origen_id": 1020,
            "cantidad_tomada": 15,
            "valor_unitario": 13000,
            "lote": "LOTE-2026-01",
            "saldo_restante": 35
        },
        {
            "insumo_id": 55,
            "codigointerno": "PROD002",
            "kardex_origen_id": 1030,
            "cantidad_tomada": 10,
            "valor_unitario": 8000,
            "lote": "LOTE-2026-01",
            "saldo_restante": 40
        }
    ]
}
```

---

## 5. POST /kardex/transfer

**Traslada inventario de una bodega a otra. Ejecuta salida FIFO en origen + entrada en destino, todo en una sola transaccion.**

### Request

```
POST /api/v1/kardex/transfer?cliente_id=1&usuario_id=10
```

```json
{
    "bodega_id": 1,
    "bodegadestino_id": 3,
    "nota": "Traslado a sucursal norte",
    "items": [
        {"codigointerno": "PROD001", "cantidad": 30}
    ]
}
```

### Que hace internamente (paso a paso)

```
INICIO TRANSACCION
│
├─ 1. Validar que bodega_id != bodegadestino_id
│
├─ 2. Pre-validar stock en bodega ORIGEN para todos los items
│     (misma logica que /exit: lock + SUM(insumosaldo))
│
├─ 3. Crear cabecera en movimientoalmacen
│     INSERT (tipo_id=3, bodega_id=1, bodegadestino_id=3)
│     → movimientoalmacen_id = 503
│
├─ 4. Para cada item:
│     │
│     ├─ 4a. SALIDA FIFO en bodega ORIGEN (bodega_id=1)
│     │     ┌──────────────────────────────────────┐
│     │     │ Misma logica que /exit               │
│     │     │ movimiento_id = 3 (TRASLADO_SALIDA)  │
│     │     │ destinobodega_id = 3                  │
│     │     │                                       │
│     │     │ UPDATE kardexes (reduce insumosaldo)  │
│     │     │ INSERT kardexes (insumocantidad < 0)  │
│     │     └──────────────────────────────────────┘
│     │
│     └─ 4b. ENTRADA en bodega DESTINO (bodega_id=3)
│           │
│           ├─ Obtener valor promedio de bodega origen
│           │   AVG(insumovalor) WHERE insumosaldo > 0
│           │   → valor_promedio = 13500
│           │
│           ├─ Obtener saldo actual en bodega destino
│           │   → saldo_destino = 0 (no habia stock ahi)
│           │
│           └─ INSERT INTO kardexes (
│                 bodega_id       = 3,           -- DESTINO
│                 movimiento_id   = 13,          -- TRASLADO_ENTRADA
│                 insumocantidad  = +30,         -- POSITIVO
│                 insumovalor     = 13500,       -- Promedio del origen
│                 insumosaldo     = 30,          -- Todo disponible
│                 saldoacumulado  = 30,          -- 0 + 30
│                 destinobodega_id = 1           -- Ref. inversa al origen
│             )
│
COMMIT TRANSACCION
```

### Efecto neto en las bodegas

| Bodega | Antes | Despues | Cambio |
|--------|-------|---------|--------|
| Bodega 1 (origen) | 300 | 270 | -30 |
| Bodega 3 (destino) | 0 | 30 | +30 |

### Response

```json
{
    "success": true,
    "movimientoalmacen_id": 503,
    "movimientos_creados": 3,
    "detalles_salida": [
        {
            "insumo_id": 42,
            "codigointerno": "PROD001",
            "kardex_origen_id": 1020,
            "cantidad_tomada": 30,
            "valor_unitario": 13000,
            "lote": "LOTE-2026-01",
            "saldo_restante": 5
        }
    ],
    "detalles_entrada": [
        {
            "insumo_id": 42,
            "codigointerno": "PROD001",
            "cantidad": 30,
            "valor_unitario": 13500,
            "saldoacumulado": 30,
            "kardex_id": 1055
        }
    ]
}
```

---

## 6. POST /kardex/void/{id}

**Anula un movimiento de inventario creando un movimiento inverso. Revierte el efecto original.**

### Request

```
POST /api/v1/kardex/void/502?cliente_id=1&usuario_id=10
```

```json
{
    "nota": "Error en cantidad, se registra de nuevo"
}
```

### Que hace internamente (paso a paso)

```
INICIO TRANSACCION
│
├─ 1. Validar movimiento original
│     SELECT * FROM movimientoalmacen WHERE id = 502
│     ├─ Existe? Si
│     ├─ estado_id = 9 (ANULADO)? No → Continuar
│     └─ cliente_id = 1? Si → Continuar
│
├─ 2. Crear cabecera INVERSA en movimientoalmacen
│     INSERT (
│         tipo_id = 7,           -- Mismo tipo del original
│         estado_id = 1,         -- ACTIVO (la anulacion es vigente)
│         nota = 'ANULACION de Mov#502. Error en cantidad...',
│         movimientoalmacen_anulacion_id = 502  -- Referencia al original
│     )
│     → movimientoalmacen_id = 504
│
├─ 3. Para cada kardex del movimiento original:
│     │
│     │  Ejemplo: kardex original tenia insumocantidad = -10 (era salida)
│     │
│     ├─ Obtener saldo actual del producto
│     │
│     ├─ Calcular delta invertido:
│     │   delta = -(-10) = +10
│     │
│     ├─ Calcular insumosaldo del registro inverso:
│     │   Era salida (negativo)? → insumosaldo = abs(-10) = 10
│     │   (Restaura el saldo que se consumio)
│     │
│     │   Era entrada (positivo)? → insumosaldo = 0
│     │   (No hay saldo que restaurar)
│     │
│     └─ INSERT INTO kardexes (
│           kardex_id        = id_original,
│           insumocantidad   = +10,          -- INVERTIDO
│           insumovalor      = 12000,        -- Mismo valor
│           insumosaldo      = 10,           -- Saldo restaurado
│           saldoacumulado   = 280,          -- saldo_actual + 10
│           movimientoalmacen_id = 504       -- Ref. al mov. inverso
│       )
│
├─ 4. Marcar original como ANULADO
│     UPDATE movimientoalmacen
│     SET estado_id = 9 WHERE id = 502
│
COMMIT TRANSACCION
```

### Ejemplo visual: anulacion de una salida

```
ANTES de anular (movimiento 502 = salida de 25 unidades):

  kardex #1001: insumosaldo = 0   (se consumio todo)
  kardex #1020: insumosaldo = 35  (se consumieron 15)
  Saldo total PROD001 en Bodega 1 = 275

DESPUES de anular:

  kardex #1001: insumosaldo = 0   (no se modifica el original)
  kardex #1020: insumosaldo = 35  (no se modifica el original)

  Nuevos registros creados:
  kardex #1060: insumocantidad = +10, insumosaldo = 10  (revierte consumo de #1001)
  kardex #1061: insumocantidad = +15, insumosaldo = 15  (revierte consumo de #1020)

  Saldo total PROD001 en Bodega 1 = 275 + 10 + 15 = 300 ← Restaurado
```

### Response

```json
{
    "success": true,
    "movimientoalmacen_original_id": 502,
    "movimientoalmacen_anulacion_id": 504,
    "registros_revertidos": 3,
    "mensaje": "Movimiento #502 anulado exitosamente"
}
```

---

## 7. GET /kardex/stock/{codigointerno}

**Consulta el saldo actual de un producto en una bodega.**

### Request

```
GET /api/v1/kardex/stock/PROD001?bodega_id=1&cliente_id=1
```

### Que hace internamente

```sql
-- 1. Resolver insumo
SELECT id, nombre FROM insumos WHERE codigointerno = 'PROD001' AND estado_id = 1

-- 2. Sumar saldo disponible
SELECT COALESCE(SUM(insumosaldo), 0)
FROM kardexes
WHERE insumo_id = 42 AND bodega_id = 1 AND estado_id = 5
  AND cliente_id = 1 AND insumosaldo > 0

-- 3. Obtener valor promedio
SELECT ROUND(AVG(insumovalor), 2)
FROM kardexes
WHERE insumo_id = 42 AND bodega_id = 1 AND estado_id = 5
  AND cliente_id = 1 AND insumosaldo > 0
```

### Efecto en base de datos

**Ninguno.** Solo lectura.

### Response

```json
{
    "found": true,
    "codigointerno": "PROD001",
    "insumo_id": 42,
    "nombre": "Producto Ejemplo",
    "bodega_id": 1,
    "saldo_disponible": 300,
    "valor_promedio": 13500
}
```

---

## 8. GET /kardex/movements/{codigointerno}

**Consulta el historial de movimientos de un producto.**

### Request

```
GET /api/v1/kardex/movements/PROD001?bodega_id=1&cliente_id=1&limit=50
```

### Que hace internamente

```sql
SELECT k.id, k.created_at, k.movimiento_id,
       k.insumocantidad, k.insumovalor, k.saldoacumulado,
       k.lote, k.nota
FROM kardexes k
WHERE k.insumo_id = 42
  AND k.bodega_id = 1       -- Opcional
  AND k.cliente_id = 1
  AND k.estado_id = 5
ORDER BY k.created_at DESC
LIMIT 50
```

Cada registro se clasifica como ENTRADA o SALIDA segun su `movimiento_id`.

### Efecto en base de datos

**Ninguno.** Solo lectura.

### Response

```json
{
    "codigointerno": "PROD001",
    "insumo_id": 42,
    "nombre": "Producto Ejemplo",
    "bodega_id": 1,
    "total_registros": 5,
    "movimientos": [
        {
            "kardex_id": 1055,
            "fecha": "2026-03-17T14:30:00",
            "movimiento_id": 13,
            "movimiento_tipo": "TRASLADO_ENTRADA",
            "naturaleza": "ENTRADA",
            "cantidad": 30,
            "valor_unitario": 13500,
            "saldoacumulado": 300,
            "lote": null,
            "nota": null
        },
        {
            "kardex_id": 1050,
            "fecha": "2026-03-17T10:00:00",
            "movimiento_id": 2,
            "movimiento_tipo": "ORDEN_COMPRA",
            "naturaleza": "ENTRADA",
            "cantidad": 100,
            "valor_unitario": 14500,
            "saldoacumulado": 300,
            "lote": "LOTE-2026-03",
            "nota": "Primera entrega"
        }
    ]
}
```

---

## 9. Afectacion automatica por factura de venta

Cuando se crea una factura con `afectar_inventario=true`, el sistema llama internamente a `afectar_inventario_factura()`. **No es un endpoint directo**, sino una operacion interna de `invoice_service`.

### Flujo por tipo de producto

```
┌──────────────────────────────────────────────────────────────┐
│                  FACTURA DE VENTA                             │
│  afectar_inventario=true, bodega_id=1                        │
│                                                              │
│  Detalle:                                                    │
│  ├─ 10x PROD001 (tipo 1 - INSUMO)                          │
│  ├─  3x SERV001 (tipo 3 - SERVICIO)                        │
│  └─  5x COMBO01 (tipo 4 - COMBO)                           │
│       ├─ componente: 2x COMP_A                              │
│       └─ componente: 3x COMP_B                              │
└──────────────────────────┬───────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────┐
│  1. Crear cabecera movimientoalmacen                         │
│     tipo_id = 5 (SALIDA_VENTA)                               │
│     documento_id = factura_id                                │
│     nota = "Salida de items por venta - Factura #123"        │
└──────────────────────────┬───────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────┐
│  2. Procesar cada detalle de la factura:                     │
│                                                              │
│  PROD001 (tipo 1 - INSUMO):                                │
│  ├─ Validar stock: SUM(insumosaldo) >= 10? Si               │
│  └─ Consumir FIFO: 10 unidades                              │
│     → Puede generar 1 o mas registros kardex                 │
│     → Cada uno con facturaventa_id = 123                     │
│                                                              │
│  SERV001 (tipo 3 - SERVICIO):                               │
│  └─ IGNORAR (no afecta inventario)                           │
│                                                              │
│  COMBO01 (tipo 4 - COMBO):                                  │
│  ├─ Buscar componentes en insumocombos                       │
│  ├─ COMP_A: 2 x 5 combos = 10 unidades                     │
│  │   ├─ Validar stock >= 10                                  │
│  │   └─ Consumir FIFO: 10 unidades                          │
│  └─ COMP_B: 3 x 5 combos = 15 unidades                     │
│      ├─ Validar stock >= 15                                  │
│      └─ Consumir FIFO: 15 unidades                          │
└──────────────────────────────────────────────────────────────┘
```

### Registros creados

| Tabla | Cantidad | Detalle |
|-------|----------|---------|
| movimientoalmacen | 1 | Cabecera con tipo_id=5, documento_id=factura_id |
| kardexes (salidas) | Variable | Depende de cuantos lotes FIFO se consuman por item |
| kardexes (updates) | Variable | Se reduce insumosaldo en los registros de entrada consumidos |

---

## 10. Tabla resumen de efectos en base de datos

### Por operacion

| Operacion | movimientoalmacen | kardexes INSERT | kardexes UPDATE | insumocantidad | insumosaldo |
|-----------|-------------------|-----------------|-----------------|----------------|-------------|
| **Entry** | 1 INSERT | 1 por item | Ninguno | +cantidad | =cantidad |
| **Exit** | 1 INSERT | 1+ por item (FIFO) | Reduce saldo en lotes origen | -cantidad | =0 |
| **Transfer** | 1 INSERT | 1+ salida + 1 entrada por item | Reduce saldo en lotes origen | -/+ | 0/cantidad |
| **Void** | 1 INSERT + 1 UPDATE | 1 por kardex original | Ninguno (no toca originales) | Signo invertido | Invertido |
| **Validate** | Ninguno | Ninguno | Ninguno | N/A | N/A |
| **Stock** | Ninguno | Ninguno | Ninguno | N/A | N/A |
| **Movements** | Ninguno | Ninguno | Ninguno | N/A | N/A |

### Locks y concurrencia

| Operacion | Lock aplicado | Nivel |
|-----------|---------------|-------|
| Entry | `SELECT ... FOR UPDATE` al leer saldo actual | Fila |
| Exit | `SELECT id FROM kardexes ... FOR UPDATE` sobre todas las filas del producto/bodega | Fila |
| Transfer | Mismo lock que Exit (sobre bodega origen) | Fila |
| Void | Lock implicito por transaccion | Transaccion |
| Validate | Ninguno (lectura sin lock) | Ninguno |

### Seguridad transaccional

- **Todas las operaciones de escritura** estan envueltas en `async with conn.transaction()`.
- Si cualquier paso falla (stock insuficiente, producto no encontrado, error de BD), se hace **ROLLBACK automatico** de toda la operacion.
- La pre-validacion de stock en `/exit` y `/transfer` ocurre **antes** de cualquier INSERT/UPDATE, garantizando atomicidad.
