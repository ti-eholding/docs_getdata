# Sistema de Inventario - ESuite GetData API

## Especificacion tecnica basada en ESuite Base

---

## Tabla de Contenido

1. [Resumen y Alcance](#1-resumen-y-alcance)
2. [Arquitectura del Sistema](#2-arquitectura-del-sistema)
3. [Estructura de Base de Datos](#3-estructura-de-base-de-datos)
4. [Tipos de Movimiento](#4-tipos-de-movimiento)
5. [Tipos de Producto](#5-tipos-de-producto)
6. [Operaciones de Inventario](#6-operaciones-de-inventario)
7. [Algoritmo FIFO](#7-algoritmo-fifo)
8. [Calculo de Saldos](#8-calculo-de-saldos)
9. [Endpoints API](#9-endpoints-api)
10. [Modelos de Request/Response](#10-modelos-de-requestresponse)
11. [Integracion Contable](#11-integracion-contable)
12. [Validaciones](#12-validaciones)
13. [Concurrencia y Locks](#13-concurrencia-y-locks)
14. [Analisis de Brechas (Estado Actual vs Requerido)](#14-analisis-de-brechas)
15. [Plan de Implementacion](#15-plan-de-implementacion)

---

## 1. Resumen y Alcance

### 1.1 Que es

El sistema de inventario de la API se basa en un modelo de **Kardex perpetuo** con metodo de valuacion **FIFO** (First In, First Out). Cada movimiento de inventario genera registros en la tabla `kardexes` que actua como libro mayor de inventario.

### 1.2 Alcance en esta API

Esta API recibe operaciones de inventario desde sistemas POS externos. Las operaciones que debe soportar son:

| Operacion | Descripcion | Prioridad |
|---|---|---|
| **Validar stock** | Verificar disponibilidad antes de operar | Alta (ya existe) |
| **Entrada directa** | Ingreso de inventario (saldo inicial, compra, ajuste+, devolucion venta) | Alta |
| **Salida directa** | Salida de inventario (venta, ajuste-, consumo interno, devolucion compra) | Alta |
| **Salida por factura** | Descuento automatico de inventario al crear factura de venta | Alta (parcial) |
| **Traslado entre bodegas** | Salida en origen + entrada en destino | Media |
| **Anulacion de movimiento** | Reversion de un movimiento existente | Media |
| **Consulta de saldo** | Obtener stock actual de un producto en una bodega | Alta |
| **Consulta de movimientos** | Historial de movimientos de un producto | Baja |

> **Fuera de alcance (por ahora):** Sistema de borradores, reporte kardex consolidado. Estas operaciones se manejan desde ESuite Base directamente.

### 1.3 Principios de diseno

1. **Compatibilidad total con ESuite Base**: Los registros creados por esta API deben ser identicos a los que crea ESuite Base. Misma estructura, mismos tipos, mismas convenciones.
2. **FIFO estricto**: Las salidas siempre consumen del lote mas antiguo (por fecha de vencimiento y luego por fecha de creacion).
3. **Transaccionalidad**: Toda operacion es atomica. Si falla cualquier paso, se revierte todo.
4. **Locks contra race conditions**: Se usan `FOR UPDATE` para evitar lecturas sucias en operaciones concurrentes.
5. **Auditoria completa**: Todo movimiento registra quien lo hizo y cuando.

---

## 2. Arquitectura del Sistema

### 2.1 Flujo general

```
                    +-------------------+
                    |   API Request     |
                    |   (POS externo)   |
                    +--------+----------+
                             |
                    +--------v----------+
                    |  Autenticacion    |
                    |  (API Key)        |
                    +--------+----------+
                             |
                    +--------v----------+
                    |  Route Handler    |
                    |  (kardex.py)      |
                    +--------+----------+
                             |
              +--------------v--------------+
              |  KardexService              |
              |  (Logica de negocio)        |
              +--------------+--------------+
                             |
              +--------------v--------------+
              |     DB Transaction          |
              +--------------+--------------+
                             |
           +-----------------+------------------+
           |                 |                   |
    +------v------+   +-----v------+   +--------v--------+
    |movimiento   |   |  kardexes  |   | comprobante     |
    |almacen      |   | (registros)|   | contable        |
    |(cabecera)   |   |            |   | (opcional)      |
    +-------------+   +------------+   +-----------------+
```

### 2.2 Componentes

| Componente | Archivo | Responsabilidad |
|---|---|---|
| **Route Handler** | `app/api/routes/kardex.py` | Endpoints HTTP, validacion de request |
| **KardexService** | `app/services/kardex_service.py` | Logica de negocio de inventario |
| **Models** | `app/models/kardex.py` | Modelos Pydantic de request/response |
| **Database** | `app/core/database.py` | Conexion a BD del cliente (multi-tenant) |

---

## 3. Estructura de Base de Datos

### 3.1 Tabla `kardexes` (Libro mayor de inventario)

Es la tabla central. Cada fila representa un movimiento individual de inventario.

```sql
kardexes (
    id                    BIGINT PRIMARY KEY,
    kardex_id             BIGINT NULL,          -- Referencia al kardex padre (para salidas FIFO)
    kardexkey             VARCHAR,              -- Clave unica MD5
    cliente_id            BIGINT,               -- Empresa/tenant
    estado_id             BIGINT,               -- 5 = APROBADO (el unico que cuenta para saldo)
    insumo_id             BIGINT,               -- Producto/item
    bodega_id             BIGINT,               -- Bodega donde ocurre el movimiento
    movimiento_id         BIGINT,               -- Tipo de movimiento (1-17)

    insumocantidad        DECIMAL,              -- Cantidad (+entrada, -salida)
    insumovalor           DECIMAL,              -- Valor/costo unitario
    insumosaldo           DECIMAL,              -- Saldo disponible de ESTA entrada (se reduce con FIFO)
    saldoacumulado        DECIMAL(15,3),        -- Saldo total acumulado hasta este registro

    ordencompra_id        BIGINT NULL,          -- FK a ordencompras
    trasladoinsumo_id     BIGINT NULL,          -- FK legacy
    facturaventa_id       BIGINT NULL,          -- FK a facturas
    pedidoinsumo_id       BIGINT NULL,          -- FK a pedidos internos
    devolucioninsumo_id   BIGINT NULL,          -- FK a devoluciones
    movimientoalmacen_id  BIGINT NULL,          -- FK a movimientoalmacen
    destinobodega_id      BIGINT NULL,          -- Bodega destino (traslados)

    lote                  VARCHAR NULL,         -- Numero de lote
    fecha_vencimiento     DATE NULL,            -- Fecha de vencimiento del lote
    nota                  TEXT NULL,

    creadopor             BIGINT,
    modificadopor         BIGINT NULL,
    created_at            TIMESTAMP,
    updated_at            TIMESTAMP
)
```

**Campos clave:**

| Campo | Significado |
|---|---|
| `insumocantidad` | **Positivo** en entradas, **negativo** en salidas FIFO |
| `insumosaldo` | Para **entradas**: cantidad aun disponible (se reduce al consumir FIFO). Para **salidas**: siempre 0 |
| `saldoacumulado` | Total acumulado hasta ese punto en el tiempo |
| `estado_id = 5` | Solo registros con estado **APROBADO** cuentan para el calculo de saldo |
| `kardex_id` | Referencia al registro de ENTRADA del cual se consumio (solo en salidas FIFO) |

### 3.2 Tabla `movimientoalmacen` (Cabecera de documentos)

Cada operacion de inventario (entrada, salida, traslado) crea una cabecera en esta tabla, y los items individuales van a `kardexes`.

```sql
movimientoalmacen (
    id                              BIGINT PRIMARY KEY,
    tipodocumentointerno_id         BIGINT NULL,     -- Tipo doc contable (16 = Mov. Almacen)
    documento_id                    BIGINT NULL,     -- ID del documento origen (OC, factura, etc.)
    tipo_id                         BIGINT NULL,     -- Tipo de movimiento (1-17)
    clienteserialfactura_id         BIGINT NULL,     -- Serial para consecutivo
    consecutivo                     VARCHAR NULL,    -- Numero consecutivo del documento
    nota                            TEXT NULL,
    fecha                           DATE NULL,       -- Fecha del movimiento
    subcuenta_puente_id             BIGINT NULL,     -- Subcuenta puente contable
    sede_id                         BIGINT NULL,     -- Sede (para comprobante contable)
    estado_id                       BIGINT NULL,     -- 1=ACTIVO, 9=ANULADO
    cliente_id                      BIGINT NULL,
    bodega_id                       BIGINT NULL,     -- Bodega origen
    bodegadestino_id                BIGINT NULL,     -- Bodega destino (traslados)
    proveedor_id                    BIGINT NULL,
    creadopor                       BIGINT NULL,
    movimientoalmacen_anulacion_id  BIGINT NULL,     -- Referencia al mov. que anula
    created_at                      TIMESTAMP,
    updated_at                      TIMESTAMP
)
```

**Estados del documento:**

| Estado | Valor | Descripcion |
|---|---|---|
| ACTIVO | 1 | Movimiento confirmado, afecta kardex |
| ANULADO | 9 | Movimiento anulado |

### 3.3 Tabla `insumos` (Maestro de productos)

Campos relevantes para inventario:

```sql
insumos (
    id                              BIGINT PRIMARY KEY,
    insumokey                       VARCHAR,
    nombre                          VARCHAR,
    codigointerno                   VARCHAR,        -- Codigo para busqueda desde POS
    tipoproducto_id                 INTEGER,        -- 1=Item, 2=Prod.Terminado, 3=Servicio, 4=Combo, 5=Insumo
    valorbase                       DECIMAL,        -- Costo base del producto
    contablesubcuentacompra_id      BIGINT NULL,    -- Subcuenta contable inventarios (14xx)
    contablesubcuentacostoventa_id  BIGINT NULL,    -- Subcuenta costo de ventas
    estado_id                       INTEGER         -- 1=Activo
)
```

---

## 4. Tipos de Movimiento

Los tipos de movimiento corresponden al catalogo 124 en la tabla `catalogodetalle` de ESuite.

### 4.1 Tipos de ENTRADA (suman stock)

| Constante | Valor | Descripcion | Uso en API |
|---|---|---|---|
| `TIPO_SALDO_INICIAL` | 1 | Carga inicial de inventario | Si |
| `TIPO_ORDEN_COMPRA` | 2 | Entrada por compra | Si |
| `TIPO_DEVOLUCION_VENTA` | 4 | Devolucion de cliente (regresa stock) | Si |
| `TIPO_TRASLADO_ENTRADA` | 13 | Entrada por traslado entre bodegas | Si (auto) |
| `TIPO_AJUSTE_INVENTARIO_POSITIVO` | 14 | Ajuste manual positivo | Si |
| `TIPO_ENTRADA_DIRECTA` | 15 | Entrada directa sin documento origen | Si |

```python
TIPOS_ENTRADA = [1, 2, 4, 13, 14, 15]
```

### 4.2 Tipos de SALIDA (restan stock)

| Constante | Valor | Descripcion | Uso en API |
|---|---|---|---|
| `TIPO_TRASLADO_SALIDA` | 3 | Salida por traslado entre bodegas | Si (auto) |
| `TIPO_SALIDA_VENTA` | 5 | Salida por venta | Si |
| `TIPO_DEVOLUCION_COMPRA` | 6 | Devolucion a proveedor | Si |
| `TIPO_CONSUMO_INTERNO` | 7 | Consumo interno | Si |
| `TIPO_SALIDA_DIRECTA` | 16 | Salida directa sin documento origen | Si |
| `TIPO_AJUSTE_INVENTARIO_NEGATIVO` | 17 | Ajuste manual negativo | Si |

```python
TIPOS_SALIDA = [3, 5, 6, 7, 16, 17]
```

> **IMPORTANTE**: Estos valores son FIJOS y vienen de la BD de ESuite. No deben cambiarse.

---

## 5. Tipos de Producto

| Constante | Valor | Maneja inventario | Descripcion |
|---|---|---|---|
| `TIPOPRODUCTO_INSUMO` | 1 | **SI** | Item / materia prima |
| `TIPOPRODUCTO_PRODUCTO_TERMINADO` | 2 | **SI** | Producto terminado |
| `TIPOPRODUCTO_SERVICIO` | 3 | NO | Servicio (no afecta bodega) |
| `TIPOPRODUCTO_COMBO` | 4 | **Indirecto** | Combo (se descuentan sus componentes) |
| `TIPOPRODUCTO_INSUMO_TIPO5` | 5 | **SI** | Insumo (nuevo tipo) |

```python
TIPOS_REQUIEREN_BODEGA = [1, 2, 5]
```

---

## 6. Operaciones de Inventario

### 6.1 Entrada de Inventario

Crea stock nuevo en una bodega.

**Flujo:**

```
1. Validar items (al menos 1, cada uno con insumo_id y cantidad > 0)
2. Crear cabecera en movimientoalmacen (estado_id=1, tipo_id segun movimiento)
3. Por cada item:
   a. Obtener saldo actual con lock (FOR UPDATE)
   b. Calcular costo unitario neto: (precio * cantidad - descuento) / cantidad
   c. Crear registro en kardexes:
      - insumocantidad  = +cantidad (positivo)
      - insumovalor     = costo unitario neto
      - insumosaldo     = cantidad (todo disponible)
      - saldoacumulado  = saldo_anterior + cantidad
      - estado_id       = 5 (APROBADO)
      - movimientoalmacen_id = cabecera.id
4. (Opcional) Generar comprobante contable
```

**Diagrama del registro kardex:**

```
+-----------------------------------------------------------+
|                   KARDEX DE ENTRADA                        |
+-----------------------------------------------------------+
| estado_id       = 5 (APROBADO)                            |
| movimiento_id   = 15 (ENTRADA_DIRECTA) u otro tipo        |
| insumocantidad  = +100  <-- cantidad positiva              |
| insumovalor     = 5000  <-- costo unitario neto            |
| insumosaldo     = 100   <-- todo disponible inicialmente   |
| saldoacumulado  = 250   <-- saldo previo (150) + 100      |
| lote            = "LOTE-001"                               |
| fecha_vencimiento = "2027-06-15"                           |
+-----------------------------------------------------------+
```

### 6.2 Salida de Inventario (FIFO)

Descuenta stock de una bodega usando el algoritmo FIFO.

**Flujo:**

```
1. Validar items
2. PRE-VALIDAR stock de TODOS los items ANTES de hacer cambios
   (Si alguno no tiene stock, lanza error sin modificar nada)
3. Crear cabecera en movimientoalmacen
4. Por cada item:
   a. Ejecutar consumirStockFIFO() (ver seccion 7)
   b. Acumular costo por subcuenta contable
5. (Opcional) Generar comprobante contable
```

### 6.3 Traslado entre Bodegas

Es una combinacion de salida en bodega origen + entrada en bodega destino.

**Flujo:**

```
1. Validar que bodega_origen != bodega_destino
2. Validar items y pre-validar stock en bodega ORIGEN
3. Crear cabecera en movimientoalmacen (tipo_id=3, con bodegadestino_id)
4. Por cada item:
   a. SALIDA en bodega origen usando consumirStockFIFO (tipo=3)
   b. ENTRADA en bodega destino creando nuevo kardex (tipo=13)
      - insumovalor = valor promedio del producto en bodega origen
      - insumosaldo = cantidad trasladada
      - saldoacumulado = saldo_destino_anterior + cantidad
5. (Opcional) Comprobante contable (debito destino, credito origen)
```

**Diagrama:**

```
BODEGA ORIGEN                           BODEGA DESTINO
+------------------+                    +------------------+
| Saldo: 200 uds   |                    | Saldo: 50 uds    |
|                   |                    |                   |
|  consumirFIFO()   |                    |  Kardex::create() |
|  tipo: 3          |   TRASLADO 80 uds  |  tipo: 13         |
|  cantidad: -80    | -----------------> |  cantidad: +80    |
|                   |                    |                   |
| Saldo: 120 uds   |                    | Saldo: 130 uds   |
+------------------+                    +------------------+
```

### 6.4 Salida por Factura de Venta

Cuando la API crea una factura de venta con `afectar_inventario=true`, se descuenta el inventario automaticamente.

**Flujo:**

```
1. Por cada producto en la factura:
   a. Verificar tipoproducto_id
   b. Si es tipo 1, 2 o 5 (requiere bodega):
      - Crear cabecera movimientoalmacen (tipo_id=5, SALIDA_VENTA)
      - Validar stock disponible
      - Ejecutar consumirStockFIFO() con facturaventa_id
   c. Si es tipo 4 (combo):
      - Obtener componentes del combo
      - Descontar cada componente como producto simple
   d. Si es tipo 3 (servicio):
      - No afecta inventario, saltar
```

### 6.5 Anulacion de Movimiento

Crea un movimiento inverso que revierte el efecto del original.

**Flujo:**

```
1. Validar que el movimiento original:
   - Existe
   - No esta ya anulado (estado_id != 9)
   - Pertenece al mismo cliente
2. Crear movimiento inverso en movimientoalmacen
   (con movimientoalmacen_anulacion_id = original.id)
3. Por cada registro kardex del original:
   a. Obtener saldo actual con lock
   b. Crear kardex inverso:
      - insumocantidad = -(original.insumocantidad) -- signo invertido
      - Si el original era salida (-): insumosaldo = abs(original.insumocantidad)
      - Si el original era entrada (+): insumosaldo = 0
      - saldoacumulado = saldo_actual + delta_invertido
4. Marcar movimiento original como estado_id = 9 (ANULADO)
```

---

## 7. Algoritmo FIFO

### 7.1 Descripcion

FIFO (First In, First Out) consume inventario de los lotes mas antiguos primero, priorizando por fecha de vencimiento.

### 7.2 Pseudocodigo: `consumir_stock_fifo()`

```python
async def consumir_stock_fifo(
    conn,                    # Conexion a BD (dentro de transaccion)
    insumo_id: int,
    bodega_id: int,
    cantidad: Decimal,
    movimientoalmacen_id: int,
    movimiento_id: int,      # Tipo de salida (3, 5, 6, 7, 16, 17)
    cliente_id: int,
    usuario_id: int,
    extras: dict = {}        # facturaventa_id, lote, destinobodega_id, etc.
) -> Decimal:                # Retorna costo total consumido
    """
    Algoritmo FIFO para consumir stock
    """
    lote_filtro = extras.get('lote')

    # 1. CONSULTAR registros con saldo disponible
    query = """
        SELECT id, insumosaldo, insumovalor, lote, fecha_vencimiento
        FROM kardexes
        WHERE insumo_id = $1
          AND bodega_id = $2
          AND estado_id = 5
          AND cliente_id = $3
          AND insumosaldo > 0
    """
    # Filtro opcional por lote
    if lote_filtro:
        query += " AND lote = $4"

    # 2. ORDENAR FIFO: primero por fecha de vencimiento, luego por antiguedad
    query += """
        ORDER BY fecha_vencimiento ASC NULLS LAST,
                 created_at ASC
    """

    registros = await conn.fetch(query, ...)

    pendiente = cantidad
    saldo_actual = await obtener_saldo_actual(conn, insumo_id, bodega_id)
    costo_total = Decimal('0')

    # Fallback: promedio ponderado si no hay costo en la entrada
    costo_promedio_fallback = await obtener_valor_promedio(conn, insumo_id, bodega_id, cliente_id)

    # 3. ITERAR sobre cada registro de entrada disponible
    for kardex in registros:
        if pendiente <= 0:
            break

        # 3a. Calcular cuanto descontar de ESTE registro
        descontar = min(kardex['insumosaldo'], pendiente)
        saldo_actual -= descontar

        # 3b. Determinar valor unitario (con fallback)
        valor_unitario = kardex['insumovalor'] if kardex['insumovalor'] > 0 else costo_promedio_fallback
        costo_total += descontar * valor_unitario

        # 3c. ACTUALIZAR el registro de entrada existente (reducir saldo)
        await conn.execute("""
            UPDATE kardexes
            SET insumosaldo = insumosaldo - $1,
                modificadopor = $2,
                updated_at = NOW()
            WHERE id = $3
        """, descontar, usuario_id, kardex['id'])

        # 3d. CREAR registro Kardex de SALIDA
        await conn.execute("""
            INSERT INTO kardexes (
                kardex_id, kardexkey, cliente_id, estado_id,
                insumo_id, bodega_id, movimiento_id,
                insumocantidad, insumovalor, insumosaldo,
                saldoacumulado, movimientoalmacen_id,
                facturaventa_id, destinobodega_id,
                lote, fecha_vencimiento,
                creadopor, created_at, updated_at
            ) VALUES (
                $kardex_id,          -- Referencia al registro padre
                $kardexkey,          -- MD5 unico
                $cliente_id,
                5,                   -- APROBADO
                $insumo_id,
                $bodega_id,
                $movimiento_id,      -- Tipo de salida
                -$descontar,         -- NEGATIVO (salida)
                $valor_unitario,     -- Costo del lote consumido
                0,                   -- Salidas siempre tienen saldo 0
                $saldo_actual,       -- Saldo acumulado actualizado
                $movimientoalmacen_id,
                ...extras,
                $lote,               -- Hereda lote de la entrada si no se especifico
                $fecha_vencimiento,  -- Hereda del registro padre
                $usuario_id,
                NOW(), NOW()
            )
        """)

        pendiente -= descontar

    # 4. Si quedo pendiente = stock insuficiente
    if pendiente > 0:
        raise InsufficientStockError(...)

    return costo_total  # Costo total consumido
```

### 7.3 Ejemplo visual

```
ANTES (stock de "Tornillos" en Bodega A):
+----+----------+----------+------------+------------------+
| ID | cantidad |  saldo   |   valor    | fecha_vencimiento|
+----+----------+----------+------------+------------------+
| 10 |  +50     |    30    |   100.00   | 2026-06-01       |  <- Primero (vence antes)
| 15 |  +80     |    80    |   120.00   | 2026-12-01       |  <- Segundo
| 20 |  +100    |   100    |   110.00   | NULL             |  <- Ultimo (sin vencimiento)
+----+----------+----------+------------+------------------+
Saldo total disponible: 30 + 80 + 100 = 210 unidades

Se solicita SALIDA de 90 unidades:

PASO 1: Consumir del ID 10 -> min(30, 90) = 30 unidades
  - Kardex ID 10: insumosaldo = 30 - 30 = 0   <- agotado
  - Nuevo kardex de salida: insumocantidad = -30, valor = 100.00
  - Costo parcial: 30 x 100 = 3,000
  - Pendiente: 90 - 30 = 60

PASO 2: Consumir del ID 15 -> min(80, 60) = 60 unidades
  - Kardex ID 15: insumosaldo = 80 - 60 = 20   <- queda parcial
  - Nuevo kardex de salida: insumocantidad = -60, valor = 120.00
  - Costo parcial: 60 x 120 = 7,200
  - Pendiente: 60 - 60 = 0

Costo total FIFO: 3,000 + 7,200 = 10,200

DESPUES:
+----+----------+----------+------------+------------------+
| ID | cantidad |  saldo   |   valor    | fecha_vencimiento|
+----+----------+----------+------------+------------------+
| 10 |  +50     |     0    |   100.00   | 2026-06-01       |  <- Agotado
| 15 |  +80     |    20    |   120.00   | 2026-12-01       |  <- Parcial
| 20 |  +100    |   100    |   110.00   | NULL             |  <- Intacto
| 31 |  -30     |     0    |   100.00   | 2026-06-01       |  <- Salida (ref: ID 10)
| 32 |  -60     |     0    |   120.00   | 2026-12-01       |  <- Salida (ref: ID 15)
+----+----------+----------+------------+------------------+
Saldo total: 0 + 20 + 100 = 120 unidades
```

---

## 8. Calculo de Saldos

### 8.1 Saldo disponible (metodo simple)

Suma `insumosaldo` de registros de entrada con saldo > 0:

```sql
SELECT COALESCE(SUM(insumosaldo), 0) as saldo_disponible
FROM kardexes
WHERE insumo_id = :insumo_id
  AND bodega_id = :bodega_id
  AND estado_id = 5
  AND cliente_id = :cliente_id
  AND insumosaldo > 0;
```

### 8.2 Saldo por tipo de movimiento (metodo preciso - `getSaldoBodegaItem`)

Mas preciso, considera el tipo de movimiento para determinar el signo:

```sql
SELECT SUM(
    CASE
        WHEN movimiento_id IN (1, 2, 4, 13, 14, 15)    -- Entradas
        THEN COALESCE(insumocantidad, 0)
        ELSE -ABS(COALESCE(insumocantidad, 0))          -- Salidas
    END
) as saldo
FROM kardexes
WHERE bodega_id = :bodega_id
  AND insumo_id = :insumo_id
  AND estado_id = 5
FOR UPDATE;  -- Lock para evitar race conditions
```

### 8.3 Saldo acumulado (con lock)

Obtiene el saldo acumulado del ultimo registro:

```sql
-- Intento 1: ultimo saldoacumulado
SELECT saldoacumulado
FROM kardexes
WHERE insumo_id = :insumo_id
  AND bodega_id = :bodega_id
ORDER BY id DESC
LIMIT 1
FOR UPDATE;

-- Fallback para registros historicos (saldoacumulado puede ser 0 por migracion)
SELECT COALESCE(SUM(insumosaldo), 0)
FROM kardexes
WHERE insumo_id = :insumo_id
  AND bodega_id = :bodega_id
  AND cliente_id = :cliente_id
  AND estado_id = 5;
```

### 8.4 Valor promedio ponderado

```sql
SELECT ROUND(AVG(insumovalor), 2) as valor_promedio
FROM kardexes
WHERE insumo_id = :insumo_id
  AND bodega_id = :bodega_id
  AND estado_id = 5
  AND cliente_id = :cliente_id
  AND insumosaldo > 0;
```

---

## 9. Endpoints API

### 9.1 Validar Stock (existente)

```
POST /api/v1/kardex/validate-stock
```

Valida disponibilidad de stock para una lista de productos. Sin cambios respecto a la implementacion actual.

### 9.2 Entrada de Inventario (nuevo)

```
POST /api/v1/kardex/entry
```

Crea un movimiento de entrada de inventario.

### 9.3 Salida de Inventario (nuevo)

```
POST /api/v1/kardex/exit
```

Crea un movimiento de salida de inventario usando FIFO.

### 9.4 Traslado entre Bodegas (nuevo)

```
POST /api/v1/kardex/transfer
```

Traslada inventario de una bodega a otra.

### 9.5 Anular Movimiento (nuevo)

```
POST /api/v1/kardex/void/{movimientoalmacen_id}
```

Anula un movimiento de inventario existente.

### 9.6 Consultar Saldo (nuevo)

```
GET /api/v1/kardex/stock/{codigointerno}?bodega_id=X
```

Obtiene el saldo actual de un producto en una bodega.

### 9.7 Consultar Movimientos (nuevo)

```
GET /api/v1/kardex/movements/{codigointerno}?bodega_id=X&limit=100
```

Obtiene el historial de movimientos de un producto.

---

## 10. Modelos de Request/Response

### 10.1 Entrada de Inventario

**Request:**

```json
{
    "bodega_id": 1,
    "movimiento_id": 15,
    "nota": "Entrada directa de mercancia",
    "fecha": "2026-03-17",
    "proveedor_id": null,
    "subcuenta_puente_id": null,
    "sede_id": null,
    "items": [
        {
            "codigointerno": "PROD001",
            "cantidad": 100,
            "valor": 5000.00,
            "valordescuento": 0,
            "lote": "LOTE-001",
            "fecha_vencimiento": "2027-06-15",
            "nota": "Producto nuevo",
            "subcuenta_id": null
        }
    ]
}
```

**Response:**

```json
{
    "success": true,
    "movimientoalmacen_id": 456,
    "consecutivo": "MA-0001",
    "movimientos_creados": 1,
    "detalles": [
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "cantidad": 100,
            "valor_unitario": 5000.00,
            "saldoacumulado": 250,
            "kardex_id": 789
        }
    ]
}
```

### 10.2 Salida de Inventario

**Request:**

```json
{
    "bodega_id": 1,
    "movimiento_id": 16,
    "nota": "Salida directa",
    "fecha": "2026-03-17",
    "subcuenta_puente_id": null,
    "sede_id": null,
    "items": [
        {
            "codigointerno": "PROD001",
            "cantidad": 90,
            "lote": null
        }
    ]
}
```

**Response:**

```json
{
    "success": true,
    "movimientoalmacen_id": 457,
    "movimientos_creados": 2,
    "costo_total": 10200.00,
    "detalles": [
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "kardex_origen_id": 10,
            "cantidad_tomada": 30,
            "valor_unitario": 100.00,
            "lote": "LOTE-A",
            "saldo_restante": 0
        },
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "kardex_origen_id": 15,
            "cantidad_tomada": 60,
            "valor_unitario": 120.00,
            "lote": "LOTE-B",
            "saldo_restante": 20
        }
    ]
}
```

### 10.3 Traslado entre Bodegas

**Request:**

```json
{
    "bodega_id": 1,
    "bodegadestino_id": 2,
    "nota": "Traslado a sucursal norte",
    "fecha": "2026-03-17",
    "subcuenta_puente_id": null,
    "sede_id": null,
    "items": [
        {
            "codigointerno": "PROD001",
            "cantidad": 50,
            "lote": null
        }
    ]
}
```

**Response:**

```json
{
    "success": true,
    "movimientoalmacen_id": 458,
    "movimientos_creados": 3,
    "detalles_salida": [
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "kardex_origen_id": 15,
            "cantidad_tomada": 20,
            "valor_unitario": 120.00,
            "bodega_id": 1
        },
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "kardex_origen_id": 20,
            "cantidad_tomada": 30,
            "valor_unitario": 110.00,
            "bodega_id": 1
        }
    ],
    "detalles_entrada": [
        {
            "insumo_id": 123,
            "codigointerno": "PROD001",
            "cantidad": 50,
            "valor_unitario": 114.00,
            "bodega_id": 2,
            "kardex_id": 801
        }
    ]
}
```

### 10.4 Anulacion de Movimiento

**Request:**

```
POST /api/v1/kardex/void/458
Content-Type: application/json

{
    "nota": "Anulacion por error en traslado"
}
```

**Response:**

```json
{
    "success": true,
    "movimientoalmacen_original_id": 458,
    "movimientoalmacen_anulacion_id": 459,
    "registros_revertidos": 3,
    "mensaje": "Movimiento #458 anulado exitosamente"
}
```

---

## 11. Integracion Contable

Cada movimiento de inventario puede generar un comprobante contable automaticamente. Esto es **opcional** desde la API (depende de si se envian los campos contables).

### 11.1 Entrada: DEBITO inventario, CREDITO puente

```
ASIENTO CONTABLE - ENTRADA:
+----------------------------------------------+
| DEBITO:  14xx Inventarios (por subcuenta)     |
| CREDITO: Cuenta Puente (subcuenta_puente_id)  |
+----------------------------------------------+
```

Se agrupan los debitos por subcuenta contable de cada item (`contablesubcuentacompra_id` del insumo).

### 11.2 Salida: DEBITO puente, CREDITO inventario

```
ASIENTO CONTABLE - SALIDA:
+----------------------------------------------+
| DEBITO:  Cuenta Puente (subcuenta_puente_id)  |
| CREDITO: 14xx Inventarios (por subcuenta)     |
+----------------------------------------------+
```

### 11.3 Traslado: misma subcuenta, diferente sede

```
ASIENTO CONTABLE - TRASLADO:
+----------------------------------------------+
| DEBITO:  14xx Inventarios (Sede DESTINO)      |
| CREDITO: 14xx Inventarios (Sede ORIGEN)       |
+----------------------------------------------+
```

La diferenciacion es por `sede_id`, no por subcuenta.

---

## 12. Validaciones

### 12.1 Resumen de validaciones

| Validacion | Donde se aplica | Que verifica |
|---|---|---|
| Items no vacios | Entrada, Salida, Traslado | Al menos 1 item con codigointerno y cantidad > 0 |
| Producto existe | Todas | codigointerno existe en insumos con estado_id=1 |
| Tipo de producto | Salida, Factura | tipoproducto_id IN (1, 2, 5) requiere bodega |
| Stock suficiente | Salida, Traslado, Factura | `SUM(insumosaldo) >= cantidad_requerida` |
| Bodega distinta | Traslado | `bodega_id != bodegadestino_id` |
| Movimiento existe | Anulacion | movimientoalmacen con ese ID existe |
| No doble anulacion | Anulacion | `estado_id != 9` |
| Tipo movimiento valido | Entrada, Salida | movimiento_id pertenece a TIPOS_ENTRADA o TIPOS_SALIDA segun corresponda |
| Bodega existe | Todas | bodega_id existe en tabla bodegas |

### 12.2 Pre-validacion de stock

**Critico**: En salidas y traslados, se DEBE validar el stock de TODOS los items ANTES de hacer cualquier cambio. Esto asegura que si un item no tiene stock, no se haya modificado nada en la BD.

```python
# PRIMERO validar todos
for item in items:
    stock = await obtener_stock(item.insumo_id, bodega_id)
    if stock < item.cantidad:
        raise InsufficientStockError(...)

# LUEGO hacer los movimientos
for item in items:
    await consumir_stock_fifo(...)
```

---

## 13. Concurrencia y Locks

### 13.1 Problema

Dos requests simultaneos podrían leer el mismo saldo y sobregirar el inventario.

### 13.2 Solucion: FOR UPDATE

Toda lectura de saldo que preceda una escritura debe usar `FOR UPDATE`:

```sql
-- Bloquear filas antes de leer saldo
SELECT id FROM kardexes
WHERE bodega_id = $1
  AND insumo_id = $2
  AND estado_id = 5
FOR UPDATE;

-- Ahora leer el saldo (con las filas bloqueadas)
SELECT COALESCE(SUM(insumosaldo), 0) as saldo
FROM kardexes
WHERE bodega_id = $1
  AND insumo_id = $2
  AND estado_id = 5
  AND insumosaldo > 0;
```

### 13.3 Transacciones

Toda operacion de inventario DEBE ejecutarse dentro de una transaccion:

```python
async with conn.transaction():
    # Lock -> Validar -> Modificar -> Todo o nada
```

---

## 14. Analisis de Brechas (Estado Actual vs Requerido)

### 14.1 Problemas criticos en la implementacion actual

| # | Problema | Impacto | Detalle |
|---|---|---|---|
| 1 | **Tipos de movimiento incorrectos** | CRITICO | El enum `MovimientoTipo` actual no coincide con ESuite Base. Ejemplo: `PRODUCCION=3` deberia ser `TRASLADO_SALIDA=3`, `AJUSTE_ENTRADA=4` deberia ser `DEVOLUCION_VENTA=4` |
| 2 | **Falta tipo producto 5** | ALTO | `TipoProducto` no incluye `INSUMO_TIPO5=5`, que SI maneja inventario |
| 3 | **Algoritmo FIFO incorrecto** | CRITICO | Actualmente ordena por `insumosaldo DESC` (mayor stock primero). Deberia ser `fecha_vencimiento ASC NULLS LAST, created_at ASC` (FIFO real) |
| 4 | **No actualiza insumosaldo del origen** | CRITICO | `_afectar_producto_simple()` crea registros de salida pero **NO reduce el `insumosaldo`** del registro de entrada original. Esto causa stock fantasma |
| 5 | **Falta `saldoacumulado`** | ALTO | Los registros de kardex creados no calculan ni guardan `saldoacumulado` |
| 6 | **`insumocantidad` con signo incorrecto** | ALTO | Las salidas guardan `insumocantidad` como positivo. En ESuite Base, las salidas FIFO usan negativo |
| 7 | **No crea cabecera `movimientoalmacen`** | ALTO | Las operaciones van directo a kardexes sin crear la cabecera del movimiento |
| 8 | **Sin locks FOR UPDATE** | MEDIO | No hay proteccion contra race conditions |

### 14.2 Funcionalidad faltante

| # | Funcionalidad | Estado |
|---|---|---|
| 1 | Entrada de inventario (endpoint) | Logica existe pero endpoint comentado |
| 2 | Salida de inventario (endpoint) | No existe |
| 3 | Traslado entre bodegas | No existe |
| 4 | Anulacion de movimientos | No existe |
| 5 | Consulta de saldo por codigointerno (endpoint) | Logica existe pero endpoint comentado |
| 6 | Consulta de movimientos (endpoint) | Logica existe pero endpoint comentado |
| 7 | Integracion contable | No existe |

### 14.3 Lo que funciona correctamente

| # | Funcionalidad | Estado |
|---|---|---|
| 1 | Validacion de stock (`validate-stock`) | OK - funciona bien |
| 2 | Manejo de combos (obtener componentes) | OK |
| 3 | Generacion de kardexkey (MD5 unico) | OK |
| 4 | Estructura multi-tenant | OK |
| 5 | Modelos base de Pydantic | OK (necesitan actualizacion) |

---

## 15. Plan de Implementacion

### Fase 1: Corregir modelo de datos (Prioridad CRITICA)

1. **Corregir `MovimientoTipo`** para que coincida con ESuite Base
2. **Agregar `TipoProducto.INSUMO_TIPO5 = 5`**
3. **Agregar constantes** `TIPOS_ENTRADA` y `TIPOS_SALIDA`
4. **Crear modelos** para entrada, salida, traslado, anulacion

### Fase 2: Reescribir KardexService (Prioridad CRITICA)

1. **Implementar `consumir_stock_fifo()`** con:
   - Orden FIFO correcto (`fecha_vencimiento ASC NULLS LAST, created_at ASC`)
   - Actualizacion de `insumosaldo` en registro origen
   - `insumocantidad` negativo en salidas
   - Calculo de `saldoacumulado`
   - Locks `FOR UPDATE`
2. **Implementar `crear_entrada()`** con cabecera en movimientoalmacen
3. **Implementar `crear_salida()`** con pre-validacion y FIFO
4. **Implementar `crear_traslado()`** (salida origen + entrada destino)
5. **Implementar `anular()`** con movimiento inverso
6. **Implementar metodos de saldo** (`obtener_saldo_actual`, `obtener_valor_promedio`)

### Fase 3: Endpoints API (Prioridad ALTA)

1. Habilitar y conectar endpoints de entrada, salida, traslado, anulacion
2. Habilitar endpoints de consulta (saldo, movimientos)
3. Corregir la integracion con factura de venta (`afectar_inventario`)

### Fase 4: Integracion contable (Prioridad MEDIA)

1. Implementar generacion de comprobante contable para movimientos
2. Soporte para subcuenta_puente_id y sede_id

---

## Formulas de Referencia

| Concepto | Formula |
|---|---|
| **Costo unitario neto** | `(precio * cantidad - descuento) / cantidad` |
| **Saldo acumulado** | `saldo_anterior + cantidad` (entrada) o `saldo_anterior - cantidad` (salida) |
| **Stock disponible** | `SUM(insumosaldo) WHERE estado_id=5 AND insumosaldo > 0` |
| **Valor promedio** | `AVG(insumovalor) WHERE insumosaldo > 0` |
| **Costo FIFO total** | `SUM(cantidad_consumida_i * valor_unitario_i)` por cada lote consumido |
| **Saldo por tipos** | `SUM(CASE WHEN entrada THEN +cant ELSE -ABS(cant) END)` |

---

## Indices Requeridos en BD del Cliente

```sql
-- Indice compuesto principal (el mas usado)
CREATE INDEX CONCURRENTLY IF NOT EXISTS kardexes_bodega_insumo_index
    ON kardexes (bodega_id, insumo_id);

-- Indices individuales
CREATE INDEX CONCURRENTLY IF NOT EXISTS kardexes_insumo_id_index
    ON kardexes (insumo_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS kardexes_bodega_id_index
    ON kardexes (bodega_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS kardexes_created_at_index
    ON kardexes (created_at);
CREATE INDEX CONCURRENTLY IF NOT EXISTS kardexes_movimientoalmacen_id_index
    ON kardexes (movimientoalmacen_id);
```

> **Nota:** Estos indices se crean desde ESuite Base via migraciones. La API no los crea, pero depende de que existan para buen rendimiento.
