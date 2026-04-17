# Sistema de Inventarios — Documentación Principal

Documento guía que explica, de extremo a extremo, cómo funciona el sistema de inventario del ESuite base: cómo se registran los movimientos, cómo se mantienen los saldos, cómo se calculan los combos y cómo se descuenta el stock en facturación.

**Archivos fuente analizados:**
- [inventario-existencias-combos.md](inventario-existencias-combos.md) — especificación funcional
- [setup_inventario_existencias.sql](setup_inventario_existencias.sql) — trigger y funciones PostgreSQL

---

## 1. Arquitectura en dos capas

El sistema separa **movimientos** (historial inmutable) de **saldos** (cache en vivo):

| Capa | Tabla | Rol |
|------|-------|-----|
| Movimientos | `kardexes` | Fuente de verdad — cada entrada/salida queda registrada |
| Saldos | `inventarioexistencias` | Cache por `(insumo_id, bodega_id, lote)` mantenido por trigger |

**Principio clave:** el sistema **nunca recalcula el saldo leyendo todo el kardex** en tiempo de consulta. Un trigger PostgreSQL mantiene `inventarioexistencias` sincronizada automáticamente en cada INSERT/UPDATE sobre `kardexes`. Las consultas de disponibilidad simplemente leen esa tabla.

---

## 2. Tipos de producto

Definidos como constantes en `app/Insumo.php` del sistema base:

| ID | Tipo | ¿Genera kardex propio? |
|----|------|------------------------|
| 1 | Insumo / materia prima | Sí |
| 2 | Producto terminado | Sí |
| 3 | Servicio | **No** — saldo virtual ilimitado (999999999) |
| 4 | **Combo** | **No** — se deriva de sus componentes |
| 5 | Otro tipo físico | Sí |

**Regla fundamental:** solo los tipos `1`, `2` y `5` generan movimientos de kardex propios. Los combos (`4`) **nunca** tienen kardex directo — su saldo se calcula a partir del kardex de sus componentes.

---

## 3. Tablas involucradas

### `kardexes`
Cada fila representa un movimiento de inventario.

| Columna | Descripción |
|---------|-------------|
| `insumo_id` | Item o componente que se movió |
| `bodega_id` | Bodega donde ocurrió el movimiento |
| `movimiento_id` | Tipo de movimiento (ver tabla siguiente) |
| `insumocantidad` | Cantidad movida (siempre positiva; el signo lo determina `movimiento_id`) |
| `estado_id` | `5` = activo/aprobado, `2` o `9` = anulado |
| `lote` | Lote opcional del item |

### `inventarioexistencias`
Cache de saldo actual. **No se edita manualmente** — la mantiene el trigger.

| Columna | Descripción |
|---------|-------------|
| `insumo_id` | Item (puede ser item normal o combo) |
| `bodega_id` | Bodega |
| `lote` | `NULL` si no maneja lotes |
| `saldo` | Existencia actual (`NUMERIC(15,3)`) |

Índices únicos parciales:
- `(insumo_id, bodega_id) WHERE lote IS NULL` → una fila por item/bodega sin lote
- `(insumo_id, bodega_id, lote) WHERE lote IS NOT NULL` → una fila por item/bodega/lote

### `insumocombos`
Define la receta de un combo.

| Columna | Descripción |
|---------|-------------|
| `insumopadre_id` | ID del insumo tipo COMBO |
| `insumo_id` | ID del componente |
| `cantidad` | Cantidad del componente necesaria para armar 1 combo |
| `estadoactivo` | `true` = activo |

---

## 4. Tipos de movimiento

**Movimientos de ENTRADA** (suman saldo): `1, 2, 4, 13, 14, 15`

| ID | Descripción |
|----|-------------|
| 1 | Saldo inicial |
| 2 | Orden de compra / entrada por compra |
| 4 | Devolución de venta |
| 13 | Traslado entre bodegas (destino) |
| 14 | Ajuste de inventario positivo |
| 15 | Entrada directa |

**Movimientos de SALIDA** (restan saldo): `3, 5, 6, 7, 16, 17`

| ID | Descripción |
|----|-------------|
| 3 | Traslado entre bodegas (origen) |
| 5 | Salida por venta |
| 6 | Devolución de compra |
| 7 | Consumo interno |
| 16 | Salida directa |
| 17 | Ajuste de inventario negativo |

---

## 5. El trigger SQL

**Archivo:** [setup_inventario_existencias.sql](setup_inventario_existencias.sql)

El trigger `trg_update_inventario_existencias` se ejecuta `AFTER INSERT OR UPDATE` sobre la tabla `kardexes`.

### Flujo en INSERT (nuevo kardex)

```
1. ¿tipoproducto_id ∈ (3, 4)? → IGNORAR (servicios y combos no tienen kardex propio)
2. ¿movimiento_id reconocido?
   ├─ Entrada (1,2,4,13,14,15) → delta = +ABS(insumocantidad)
   └─ Salida  (3,5,6,7,16,17)  → delta = -ABS(insumocantidad)
3. UPDATE inventarioexistencias SET saldo = saldo + delta
   └─ Si no existe la fila → INSERT nueva
4. PERFORM recalcular_combos_por_componente(insumo_id, bodega_id)
```

### Flujo en UPDATE (solo si cambia `estado_id`)

- **Anulación** (activo → `2` o `9`): se aplica el delta **invertido** (revierte el movimiento).
- **Reactivación** (`2`/`9` → activo): se re-aplica el delta original.

### Manejo de lotes

El trigger normaliza el lote con `NULLIF(TRIM(COALESCE(lote, '')), '')` — strings vacíos se tratan como NULL. Los índices parciales garantizan que pueda coexistir una fila "sin lote" con filas por lote específico para el mismo item/bodega.

---

## 6. Cálculo de existencias de combos

### Concepto

El saldo de un combo responde a la pregunta:

> **¿Cuántos combos completos puedo armar con el stock actual de sus componentes?**

```sql
saldo_combo = MIN( FLOOR( SUM(saldo_componente_todos_lotes) / cantidad_requerida_por_combo ) )
```

### Ejemplo — Combo "Sandwich"

Receta: 2 Pan + 1 Queso + 2 Jamón + 1 Gaseosa

| Componente | Stock en bodega | Cantidad por combo | Combos posibles |
|------------|-----------------|--------------------|-----------------|
| Pan | 10 | 2 | FLOOR(10/2) = 5 |
| Queso | 7 | 1 | FLOOR(7/1) = 7 |
| Jamón | 12 | 2 | FLOOR(12/2) = 6 |
| Gaseosa | 4 | 1 | FLOOR(4/1) = 4 |

**Saldo del combo = MIN(5, 7, 6, 4) = 4 sandwiches**

El componente más escaso limita la producción.

### Función `recalcular_combos_por_componente(p_insumo_id, p_bodega_id)`

Se llama automáticamente cada vez que cambia el saldo de un componente. Su lógica:

1. Busca todos los combos activos que usen ese insumo como componente (`insumocombos.estadoactivo = true` y `insumos.tipoproducto_id = 4`).
2. Para cada combo, suma todos los lotes de cada componente en la bodega y calcula el mínimo de los `FLOOR(total/cantidad_requerida)`.
3. Actualiza (o inserta) la fila del combo en `inventarioexistencias`.
4. Nunca deja saldo negativo (`GREATEST(v_saldo, 0)`).

---

## 7. Descuento de inventario al facturar

**Controlador base:** `app/Http/Controllers/FacturaventaController.php` → `facturaventanuevo()`.

### Items que requieren bodega

```php
$TIPO_REQUIEREN_BODEGA = [1, 2, 5, 4];  // insumo, producto terminado, tipo5, combo
```

Los servicios (tipo 3) no requieren bodega y no afectan inventario.

### Flujo para items simples (tipos 1, 2, 5)

```
1. Obtener bodega del request
2. Crear Facturadetalle
3. Si la factura NO proviene de cotización:
   a. MovimientoAlmacenService::salidaFacturaVenta() crea el MovimientoAlmacen
   b. getSaldoBodegaItem() verifica stock
   c. Si cantidad > saldo → Exception "No hay suficiente inventario"
   d. moveKardex() inserta kardex de SALIDA (movimiento_id=5)
   e. El trigger actualiza inventarioexistencias automáticamente
```

### Flujo para combos (tipo 4)

```
1. Obtener bodega del request
2. Crear Facturadetalle (del combo, para la línea de factura)
3. Si la factura NO proviene de cotización:
   a. Cargar componentes activos desde insumocombos
   b. Validar que saldo_combo ≥ cantidad_vendida
   c. Crear MovimientoAlmacen
   d. Para CADA componente:
      - cantidadTotal = componente.cantidad × combos_vendidos
        (ej: vender 3 sandwiches con 2 panes c/u → 6 panes)
      - Validar stock del componente
      - Insertar kardex del componente
      - El trigger recalcula el combo automáticamente
```

**Punto crítico:** el kardex se inserta únicamente para cada **componente**. El combo nunca tiene kardex propio — su saldo se recalcula automáticamente tras cada cambio de componente.

### Caso especial: cotizaciones

Si la factura viene de una cotización (`cotizacionkey` presente), **no se descuenta inventario**. El descuento ocurre cuando la cotización se convierte en entrega/remisión.

---

## 8. Flujo completo — Vender 3 sandwiches

**Receta:** 2 Pan + 1 Queso + 2 Jamón

**Estado inicial** en bodega B1:

| Insumo | Saldo |
|--------|-------|
| Pan | 10 |
| Queso | 5 |
| Jamón | 8 |
| Combo Sandwich | 4 ← MIN(10/2, 5/1, 8/2) |

**Ejecución de la venta (3 sandwiches):**

1. Valida: `saldo_combo (4) ≥ cantidad_vendida (3)` ✓
2. Crea `MovimientoAlmacen` de salida.
3. **Pan:** `cantidadTotal = 2×3 = 6`
   - Kardex: Pan, -6, B1
   - Trigger: saldo Pan → 4
   - Recalcula combo → MIN(4/2, 5/1, 8/2) = 2
4. **Queso:** `cantidadTotal = 1×3 = 3`
   - Kardex: Queso, -3, B1
   - Trigger: saldo Queso → 2
   - Recalcula combo → MIN(4/2, 2/1, 8/2) = 2
5. **Jamón:** `cantidadTotal = 2×3 = 6`
   - Kardex: Jamón, -6, B1
   - Trigger: saldo Jamón → 2
   - Recalcula combo → MIN(4/2, 2/1, 2/2) = 1

**Estado final:**

| Insumo | Saldo |
|--------|-------|
| Pan | 4 |
| Queso | 2 |
| Jamón | 2 |
| Combo Sandwich | 1 ← recalculado automáticamente |

---

## 9. Búsqueda de items en facturación

**Endpoint base:** `Serviciojson.php` → `catalogodetalleid = 74` (tarea `busqueda-insumo-bodega`).
**Método:** `app/Insumo.php::disponibilidadinventario($texto, $codigointerno, $bodega_id)`.

Realiza dos consultas unificadas:

**Consulta 1 — Items físicos (tipos 1 y 2):**
- Lee `inventarioexistencias` filtrado por `bodega_id`.
- Items sin stock aparecen con saldo 0.
- Campo `detallecombo` vacío.

**Consulta 2 — Servicios y combos (tipos 3 y 4):**
- Servicios: `insumosaldoactual = 999999999` (ilimitado).
- Combos: `insumosaldoactual = COALESCE(sc.saldo_combo, 0)`.
- `detallecombo` con componentes: `COD001 Pan x2;COD002 Queso x1;...`

Los resultados llegan al frontend como `data-*` attributes. El input de cantidad usa `data-saldoactualbodega` como `max`, impidiendo vender más de lo disponible.

---

## 10. Puesta en marcha desde cero

### Paso 1 — Aplicar el trigger

```bash
psql -U usuario -d nombre_bd -f setup_inventario_existencias.sql
```

El script ejecuta en orden:
1. Ajusta tipos de columnas en `inventarioexistencias`.
2. Crea índices únicos parciales (lote NULL / no-NULL).
3. Elimina versiones previas del trigger y funciones.
4. Crea `recalcular_combos_por_componente()`.
5. Crea `update_inventario_existencias()` (función del trigger).
6. Crea el trigger `trg_update_inventario_existencias`.
7. Crea `recalcular_inventario_existencias()` (recálculo histórico).
8. Ejecuta el recálculo histórico completo.

> ⚠ **El paso 8 hace `TRUNCATE inventarioexistencias`.** Si hay datos, hacer backup antes:
> ```sql
> CREATE TABLE inventarioexistencias_bak AS SELECT * FROM inventarioexistencias;
> ```

### Paso 2 — Verificar trigger activo

```sql
SELECT trigger_name, event_manipulation, event_object_table, action_timing
FROM information_schema.triggers
WHERE trigger_name = 'trg_update_inventario_existencias';
```

Debe retornar 2 filas (INSERT y UPDATE).

### Paso 3 — Verificar saldos

```sql
SELECT i.codigointerno, i.nombre, i.tipoproducto_id,
       b.nombre AS bodega, ie.saldo
FROM inventarioexistencias ie
JOIN insumos i ON i.id = ie.insumo_id
JOIN bodegas b ON b.id = ie.bodega_id
ORDER BY i.tipoproducto_id, i.nombre;
```

### Paso 4 — Verificar combos y componentes

```sql
SELECT
    combo.codigointerno AS combo_codigo,
    combo.nombre AS combo_nombre,
    b.nombre AS bodega,
    ie.saldo AS saldo_combo,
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

### Paso 5 — Forzar recálculo manual

```sql
SELECT * FROM recalcular_inventario_existencias();
```

---

## 11. Archivos clave del sistema base

| Archivo | Propósito |
|---------|-----------|
| `storage/app/public/setup_inventario_existencias.sql` | Trigger y funciones PostgreSQL |
| `app/Insumo.php` | Constantes de tipo y `disponibilidadinventario()` |
| `app/Inventarioexistencia.php` | `getSaldoBodegaItem()` |
| `app/Kardex.php` | Alternativa: calcular saldo desde kardex |
| `app/Services/MovimientoAlmacenService.php` | `salidaFacturaVenta()`, `moveKardex()` |
| `app/Http/Controllers/FacturaventaController.php` | `facturaventanuevo()` orquesta facturación |
| `resources/views/facturaventa/panel.blade.php` | Frontend de facturación |

---

## 12. Notas y advertencias

- **Los combos nunca deben tener kardex propio.** Si se inserta un kardex con `insumo_id` de un combo, el trigger lo ignora sin error, pero el saldo del combo no se actualizará. Solo cambia cuando cambia un componente.

- **Facturar desde cotización** no descuenta inventario. El descuento ocurre al convertir la cotización en entrega/remisión.

- **El saldo del combo puede quedar temporalmente desactualizado** entre el insert del kardex del primer componente y el último. Es normal y dura microsegundos dentro de la misma transacción.

- **Servicios (tipo 3)** tienen saldo virtual `999999999`. No se valida ni descuenta inventario para ellos.

- **El `max` del input de cantidad** en el frontend usa `data-saldoactualbodega`, que refleja el saldo del trigger. Si el trigger no está activo o `inventarioexistencias` está desactualizada, el control es inexacto. Siempre ejecutar el recálculo histórico al migrar datos.

---

## 13. Resumen del flujo

```
Venta → Controller crea Facturadetalle
      → Inserta kardex(es) del/los componente(s)
      → Trigger actualiza saldo del componente
      → Trigger recalcula saldo de todos los combos que usen ese componente
      → inventarioexistencias queda consistente
```

**La elegancia del diseño:** la lógica de combos vive en la base de datos (trigger), no en el código de aplicación. El controlador solo descuenta componentes; el recálculo del combo es automático y atómico.
