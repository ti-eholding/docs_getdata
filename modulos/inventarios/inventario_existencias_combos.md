# Sistema de Inventario: Existencias, Items y Combos

## Tabla de contenidos
1. [Visión general](#visión-general)
2. [Tablas involucradas](#tablas-involucradas)
3. [Tipos de producto](#tipos-de-producto)
4. [Cómo se calculan las existencias](#cómo-se-calculan-las-existencias)
5. [El trigger SQL](#el-trigger-sql)
6. [Cómo se calculan las existencias de combos](#cómo-se-calculan-las-existencias-de-combos)
7. [Búsqueda de items en facturación](#búsqueda-de-items-en-facturación)
8. [Descuento de inventario al facturar](#descuento-de-inventario-al-facturar)
9. [Flujo completo: vender un combo](#flujo-completo-vender-un-combo)
10. [Poner en marcha desde cero](#poner-en-marcha-desde-cero)
11. [Archivos clave](#archivos-clave)

---

## Visión general

El inventario se lleva en dos capas:

| Capa | Tabla | Propósito |
|------|-------|-----------|
| **Movimientos** | `kardexes` | Registro de cada entrada/salida. Fuente de verdad. |
| **Saldos** | `inventarioexistencias` | Cache de saldo actual por `(insumo_id, bodega_id, lote)`. Se mantiene actualizada mediante un trigger PostgreSQL. |

El sistema **nunca recalcula el saldo leyendo todo el kardex** en tiempo de consulta. En su lugar, el trigger mantiene `inventarioexistencias` siempre actualizada, y las consultas de disponibilidad simplemente leen esa tabla.

---

## Tablas involucradas

### `kardexes`
Cada fila representa un movimiento de inventario.

| Columna | Descripción |
|---------|-------------|
| `insumo_id` | Item o componente que se movió |
| `bodega_id` | Bodega donde ocurrió el movimiento |
| `movimiento_id` | Tipo de movimiento (ver lista abajo) |
| `insumocantidad` | Cantidad movida (siempre positivo; el signo lo determina `movimiento_id`) |
| `estado_id` | `5` = activo/aprobado, `2` o `9` = anulado |
| `lote` | Lote opcional del item |

**Movimientos de ENTRADA** (suman saldo): `1, 2, 4, 13, 14, 15`
```
1  → Saldo inicial
2  → Orden de compra / entrada por compra
4  → Devolución de venta
13 → Traslado entre bodegas (destino)
14 → Ajuste de inventario positivo
15 → Entrada directa
```

**Movimientos de SALIDA** (restan saldo): `3, 5, 6, 7, 16, 17`
```
3  → Traslado entre bodegas (origen)
5  → Salida por venta
6  → Devolución de compra
7  → Consumo interno
16 → Salida directa
17 → Ajuste de inventario negativo
```

### `inventarioexistencias`
Cache de saldo actual. **No se edita manualmente** — la mantiene el trigger.

| Columna | Descripción |
|---------|-------------|
| `insumo_id` | Item (puede ser un item normal o un combo) |
| `bodega_id` | Bodega |
| `lote` | `NULL` si no maneja lotes |
| `saldo` | Existencia actual (NUMERIC 15,3) |

Índices únicos:
- `(insumo_id, bodega_id) WHERE lote IS NULL` → una fila por item/bodega sin lote
- `(insumo_id, bodega_id, lote) WHERE lote IS NOT NULL` → una fila por item/bodega/lote

### `insumocombos`
Define la receta de un combo.

| Columna | Descripción |
|---------|-------------|
| `insumopadre_id` | ID del insumo de tipo COMBO |
| `insumo_id` | ID del componente |
| `cantidad` | Cantidad del componente necesaria para armar 1 combo |
| `estadoactivo` | `true` = activo |

### `insumos`
Catálogo de todos los items.

| Columna relevante | Descripción |
|-------------------|-------------|
| `tipoproducto_id` | Tipo de producto (ver tabla abajo) |

---

## Tipos de producto

Definidos como constantes en `app/Insumo.php`:

```php
const TIPOPRODUCTO_INSUMO             = 1;  // Item / Materia prima
const TIPOPRODUCTO_PRODUCTO_TERMINADO = 2;  // Producto terminado
const TIPOPRODUCTO_SERVICIO           = 3;  // Servicio (no afecta inventario)
const TIPOPRODUCTO_COMBO_PRODUCTO     = 4;  // Combo (calculado a partir de componentes)
const TIPOPRODUCTO_INSUMO_TIPO5       = 5;  // Otro tipo de item físico
```

**Regla clave:** Solo los tipos `1`, `2` y `5` tienen movimientos de kardex propios. Los combos (`4`) **nunca generan kardex directamente** — su saldo se deriva del kardex de sus componentes.

---

## Cómo se calculan las existencias

### Items normales (tipos 1, 2, 5)

El saldo en `inventarioexistencias` se actualiza automáticamente cada vez que se inserta o anula un `kardex`:

```
saldo = saldo + delta
```

Donde `delta` es:
- `+ABS(insumocantidad)` si el movimiento es de entrada
- `-ABS(insumocantidad)` si el movimiento es de salida

### Leer el saldo de un item

```php
// Modelo: app/Inventarioexistencia.php
Inventarioexistencia::getSaldoBodegaItem($bodegaId, $insumoId);
// → devuelve el saldo actual en esa bodega (suma de todos los lotes)
```

---

## El trigger SQL

**Archivo:** `storage/app/public/setup_inventario_existencias.sql`

El trigger `trg_update_inventario_existencias` se ejecuta `AFTER INSERT OR UPDATE` en la tabla `kardexes`.

### Flujo del trigger

```
INSERT en kardexes
  └─ ¿tipoproducto_id IN (3, 4)? → IGNORAR (servicios y combos no tienen kardex propio)
  └─ ¿movimiento_id reconocido?
       ├─ Entrada (1,2,4,13,14,15) → delta = +ABS(cantidad)
       └─ Salida  (3,5,6,7,16,17)  → delta = -ABS(cantidad)
  └─ UPDATE inventarioexistencias SET saldo = saldo + delta
     └─ Si no existe fila → INSERT
  └─ CALL recalcular_combos_por_componente(insumo_id, bodega_id)

UPDATE en kardexes (solo si cambia estado_id)
  └─ Anulación (nuevo estado IN 2,9): revierte el movimiento (delta invertido)
  └─ Reactivación (estado anterior IN 2,9): reaaplica el movimiento
  └─ CALL recalcular_combos_por_componente(...)
```

### La función de recálculo de combos

```sql
recalcular_combos_por_componente(p_insumo_id INT, p_bodega_id BIGINT)
```

Se llama automáticamente cada vez que cambia el saldo de cualquier componente. Hace lo siguiente:

1. Busca todos los combos activos que usen `p_insumo_id` como componente
2. Para cada combo, calcula:
   ```sql
   saldo_combo = MIN(
     FLOOR(SUM(saldo_componente_en_bodega) / cantidad_requerida_por_combo)
   )
   ```
3. Actualiza o inserta la fila correspondiente en `inventarioexistencias`

---

## Cómo se calculan las existencias de combos

### Concepto

El saldo de un combo responde a la pregunta: **¿Cuántos combos completos puedo armar con el stock actual de sus componentes?**

**Ejemplo:**

| Componente | Stock en bodega | Cantidad requerida por combo | Combos posibles |
|------------|----------------|------------------------------|-----------------|
| Pan        | 10             | 2                            | FLOOR(10/2) = 5 |
| Queso      | 7              | 1                            | FLOOR(7/1) = 7  |
| Jamón      | 12             | 2                            | FLOOR(12/2) = 6 |
| Gaseosa    | 4              | 1                            | FLOOR(4/1) = 4  |

**Saldo del combo = MIN(5, 7, 6, 4) = 4**

Siempre es el componente más escaso el que limita la producción.

### Importante: los combos NO tienen kardex propio

Los movimientos de kardex solo se generan para los **componentes** del combo. El saldo del combo en `inventarioexistencias` es un **valor calculado**, mantenido automáticamente por el trigger cada vez que uno de sus componentes cambia.

### Recálculo histórico completo

Si el inventario queda desincronizado (por migración, carga masiva, etc.) se puede ejecutar:

```sql
SELECT * FROM recalcular_inventario_existencias();
```

⚠️ Esta función hace `TRUNCATE` de `inventarioexistencias` y lo reconstruye desde cero leyendo todo el kardex. Hacer backup antes:

```sql
CREATE TABLE inventarioexistencias_bak AS SELECT * FROM inventarioexistencias;
SELECT * FROM recalcular_inventario_existencias();
```

---

## Búsqueda de items en facturación

**Endpoint:** `Serviciojson.php` → `catalogodetalleid = 74` (tarea `busqueda-insumo-bodega`)

**Modelo:** `app/Insumo.php` → `disponibilidadinventario($texto, $codigointerno, $bodega_id)`

La búsqueda hace **dos consultas unificadas**:

### Consulta 1: Items físicos (tipos 1 y 2)

- Lee `inventarioexistencias` para obtener `insumosaldoactual` filtrado por `bodega_id`
- Solo devuelve items con existencias (join left — sin stock aparece con saldo 0)
- El campo `detallecombo` se retorna vacío (`''`)

### Consulta 2: Servicios y Combos (tipos 3 y 4)

- Para servicios: `insumosaldoactual = 999999999` (ilimitado, no controla inventario)
- Para combos: `insumosaldoactual = COALESCE(sc.saldo_combo, 0)` donde `sc` es un join con `inventarioexistencias` del combo en esa bodega
- El campo `detallecombo` contiene los componentes en formato:
  ```
  COD001 Pan x2;COD002 Queso x1;COD003 Jamón x2;COD004 Gaseosa x1
  ```
  (separados por `;`)

### Datos que llegan al frontend

Cada item en la lista de resultados incluye (como `data-*` attributes del `<li>`):

| Atributo | Descripción |
|----------|-------------|
| `data-saldoactualbodega` | Existencia en la bodega seleccionada |
| `data-detallecombo` | Componentes del combo (vacío si no es combo) |
| `data-valorunidad` | Precio de venta |
| `data-tasaiva` | Tasa de impuesto |
| `data-bodegaitem` | ID de la bodega |

El frontend en `panel.blade.php` usa `data-saldoactualbodega` como atributo `max` del input de cantidad — evitando que el usuario intente vender más de lo disponible.

---

## Descuento de inventario al facturar

**Controlador:** `app/Http/Controllers/FacturaventaController.php` → `facturaventanuevo()`

### ¿Qué items requieren bodega?

```php
$TIPO_REQUIEREN_BODEGA = [
    Insumo::TIPOPRODUCTO_INSUMO,             // 1
    Insumo::TIPOPRODUCTO_PRODUCTO_TERMINADO, // 2
    Insumo::TIPOPRODUCTO_INSUMO_TIPO5,       // 5
    Insumo::TIPOPRODUCTO_COMBO_PRODUCTO,     // 4
];
```

Los **servicios** (tipo 3) no requieren bodega y no afectan inventario.

### Flujo para items simples (tipos 1, 2, 5)

```
1. Obtener bodega del request ($val['bodega_id'])
2. Crear Facturadetalle
3. Si la factura no viene de cotización:
   a. MovimientoAlmacenService::salidaFacturaVenta() → crea MovimientoAlmacen
   b. Inventarioexistencia::getSaldoBodegaItem() → verifica stock
   c. Si cantidad > saldo → Exception "No hay suficiente inventario"
   d. MovimientoAlmacenService::moveKardex() → inserta kardex de SALIDA (movimiento_id=5)
   e. El trigger actualiza inventarioexistencias automáticamente
```

### Flujo para combos (tipo 4)

```
1. Obtener bodega del request ($val['bodega_id'])
2. Crear Facturadetalle (del combo, para la línea de factura)
3. Si la factura no viene de cotización:
   a. Cargar componentes del combo desde insumocombos WHERE estadoactivo=true
   b. Si no hay componentes → Exception
   c. Inventarioexistencia::getSaldoBodegaItem(bodega, combo_id)
      → verifica que haya suficientes combos armables
   d. Si cantidad_combos > saldo_combo → Exception
   e. MovimientoAlmacenService::salidaFacturaVenta() → crea MovimientoAlmacen
   f. Para cada componente:
      - cantidadTotal = componente.cantidad × combos_vendidos
        Ej: vender 3 sandwiches con 2 panes c/u → cantidadTotal = 6 panes
      - Inventarioexistencia::getSaldoBodegaItem(bodega, componente_id)
      - Si cantidadTotal > saldoComponente → Exception con detalle del componente
      - MovimientoAlmacenService::moveKardex() → inserta kardex para el componente
   g. El trigger recalcular_combos_por_componente se dispara por cada kardex
      → actualiza automáticamente inventarioexistencias del combo
```

**Punto crítico:** El kardex se inserta para cada **componente**, nunca para el combo en sí. El trigger recalcula el saldo del combo a partir de los nuevos saldos de los componentes.

---

## Flujo completo: vender un combo

Para ilustrar el flujo completo, tomemos el ejemplo de vender **3 sandwiches**:

**Receta del combo "Sandwich":**
- 2 Panes (stock: 10)
- 1 Queso (stock: 5)
- 2 Jamones (stock: 8)

**Estado antes de la venta:**

| inventarioexistencias | insumo | bodega | saldo |
|-----------------------|--------|--------|-------|
| | Pan | B1 | 10 |
| | Queso | B1 | 5 |
| | Jamón | B1 | 8 |
| | Combo Sandwich | B1 | 4 ← MIN(10/2, 5/1, 8/2) = MIN(5,5,4) |

**Al facturar 3 sandwiches:**

1. Se valida: saldo combo (4) ≥ cantidad vendida (3) ✓
2. Se crea `MovimientoAlmacen` de salida
3. Para Pan:
   - `cantidadTotal = 2 × 3 = 6`
   - stock disponible = 10 ≥ 6 ✓
   - Se inserta kardex: Pan, -6, bodega B1
   - **Trigger:** actualiza `inventarioexistencias` Pan → saldo = 4
   - **Trigger:** llama `recalcular_combos_por_componente(pan_id, B1)`
     → saldo combo = MIN(4/2, 5/1, 8/2) = MIN(2, 5, 4) = 2 → actualiza combo
4. Para Queso:
   - `cantidadTotal = 1 × 3 = 3`
   - stock disponible = 5 ≥ 3 ✓
   - Se inserta kardex: Queso, -3, bodega B1
   - **Trigger:** actualiza `inventarioexistencias` Queso → saldo = 2
   - **Trigger:** recalcula combo → MIN(4/2, 2/1, 8/2) = MIN(2, 2, 4) = 2
5. Para Jamón:
   - `cantidadTotal = 2 × 3 = 6`
   - stock disponible = 8 ≥ 6 ✓
   - Se inserta kardex: Jamón, -6, bodega B1
   - **Trigger:** actualiza `inventarioexistencias` Jamón → saldo = 2
   - **Trigger:** recalcula combo → MIN(4/2, 2/1, 2/2) = MIN(2, 2, 1) = 1

**Estado después de la venta:**

| inventarioexistencias | insumo | bodega | saldo |
|-----------------------|--------|--------|-------|
| | Pan | B1 | 4 |
| | Queso | B1 | 2 |
| | Jamón | B1 | 2 |
| | Combo Sandwich | B1 | 1 ← recalculado automáticamente |

---

## Poner en marcha desde cero

### Paso 1: Aplicar el trigger SQL

Ejecutar el archivo `storage/app/public/setup_inventario_existencias.sql` en PostgreSQL en orden. Cada bloque está separado en `BEGIN/COMMIT`.

```bash
psql -U usuario -d nombre_bd -f storage/app/public/setup_inventario_existencias.sql
```

O ejecutar bloque por bloque desde un cliente SQL (pgAdmin, DBeaver, etc.).

El script hace lo siguiente en orden:
1. Ajusta tipos de columnas en `inventarioexistencias`
2. Crea índices únicos para upsert correcto (lote NULL / no-NULL)
3. Elimina versiones anteriores del trigger y funciones
4. Crea `recalcular_combos_por_componente()`
5. Crea `update_inventario_existencias()` (función principal del trigger)
6. Crea el trigger `trg_update_inventario_existencias` en `kardexes`
7. Crea `recalcular_inventario_existencias()` (recálculo histórico)
8. Ejecuta el recálculo histórico (`TRUNCATE` + reconstrucción desde cero)

⚠️ El paso 8 hace `TRUNCATE inventarioexistencias`. Si ya hay datos, hacer backup primero:
```sql
CREATE TABLE inventarioexistencias_bak AS SELECT * FROM inventarioexistencias;
```

### Paso 2: Verificar que el trigger está activo

```sql
SELECT trigger_name, event_manipulation, event_object_table, action_timing
FROM information_schema.triggers
WHERE trigger_name = 'trg_update_inventario_existencias';
```

Debe retornar 2 filas (INSERT y UPDATE).

### Paso 3: Verificar saldos

```sql
-- Ver saldos actuales por bodega
SELECT i.codigointerno, i.nombre, i.tipoproducto_id,
       b.nombre AS bodega, ie.saldo
FROM inventarioexistencias ie
JOIN insumos i ON i.id = ie.insumo_id
JOIN bodegas b ON b.id = ie.bodega_id
ORDER BY i.tipoproducto_id, i.nombre;
```

### Paso 4: Verificar saldos de combos

```sql
-- Ver combos y sus existencias por bodega
SELECT
    combo.codigointerno AS combo_codigo,
    combo.nombre AS combo_nombre,
    b.nombre AS bodega,
    ie.saldo AS saldo_combo,
    -- Ver componentes del combo
    STRING_AGG(
        comp.codigointerno || ' x' || ic.cantidad ||
        ' (stock: ' || COALESCE(ie_comp.saldo, 0) || ')',
        ', '
    ) AS componentes_con_stock
FROM insumos combo
JOIN insumocombos ic ON ic.insumopadre_id = combo.id AND ic.estadoactivo = true
JOIN insumos comp ON comp.id = ic.insumo_id
JOIN inventarioexistencias ie ON ie.insumo_id = combo.id
JOIN bodegas b ON b.id = ie.bodega_id
LEFT JOIN inventarioexistencias ie_comp
    ON ie_comp.insumo_id = ic.insumo_id AND ie_comp.bodega_id = ie.bodega_id
WHERE combo.tipoproducto_id = 4
GROUP BY combo.id, combo.codigointerno, combo.nombre, b.nombre, b.id, ie.saldo
ORDER BY combo.nombre, b.nombre;
```

### Paso 5: Forzar recálculo manual si es necesario

```sql
SELECT * FROM recalcular_inventario_existencias();
```

---

## Archivos clave

| Archivo | Propósito |
|---------|-----------|
| `storage/app/public/setup_inventario_existencias.sql` | Trigger y funciones PostgreSQL para mantener existencias |
| `app/Insumo.php` | Modelo con constantes de tipo de producto y método `disponibilidadinventario()` |
| `app/Inventarioexistencia.php` | Modelo con `getSaldoBodegaItem()` |
| `app/Kardex.php` | Modelo con `getSaldoBodegaItem()` (calcula desde kardex, usado como alternativa) |
| `app/Services/MovimientoAlmacenService.php` | `salidaFacturaVenta()` crea el documento de movimiento; `moveKardex()` inserta el kardex |
| `app/Http/Controllers/FacturaventaController.php` | `facturaventanuevo()`: orquesta la factura, descuenta inventario de items y combos |
| `app/Insumo.php::disponibilidadinventario()` | Consulta unificada para búsqueda de items con existencias en facturación |
| `resources/views/facturaventa/panel.blade.php` | Frontend de facturación: búsqueda, tabla de items, lógica JS |

---

## Notas y advertencias

- **Los combos nunca deben tener kardex propio.** Si se inserta un kardex con `insumo_id` de un combo, el trigger lo ignorará sin error, pero el saldo del combo no se actualizará correctamente. El saldo del combo solo se actualiza cuando cambia el saldo de uno de sus componentes.

- **Facturar desde cotización** (`cotizacionkey` presente) **no descuenta inventario**. El descuento ocurre en el momento en que la cotización se convierte en entrega/remisión. La condición `if (is_null($_cotizacionkey))` en el controller protege este caso.

- **El saldo del combo en `inventarioexistencias` puede quedar temporalmente desactualizado** entre el insert del kardex del primer componente y el último. Esto es normal y dura microsegundos dentro de la misma transacción.

- **Los servicios** (tipo 3) tienen `insumosaldoactual = 999999999` en la búsqueda. No se valida ni descuenta inventario para ellos.

- **El campo `max` del input de cantidad** en el frontend de facturación usa `data-saldoactualbodega`, que refleja el saldo calculado por el trigger. Si el trigger no está activo o la tabla `inventarioexistencias` está desactualizada, este control puede ser inexacto. Siempre ejecutar el recálculo histórico al migrar datos.
