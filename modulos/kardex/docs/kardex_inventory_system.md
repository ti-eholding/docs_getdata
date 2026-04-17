# Sistema de Inventario Kardex - ESuite GetData API

## Descripción General

Este documento describe la implementación del sistema de gestión de inventario basado en **Kardex** para la API ESuite GetData. El sistema Kardex es un método de inventario perpetuo que registra todos los movimientos de entrada y salida de productos, manteniendo trazabilidad completa por lotes.

## Características Principales

- ✅ **Gestión de inventario perpetuo** con sistema Kardex
- ✅ **Trazabilidad por lotes** (números de lote y fechas de vencimiento)
- ✅ **Soporte para múltiples tipos de productos**:
  - Insumos (materia prima)
  - Productos terminados
  - Combos/Paquetes
  - Servicios (no afectan inventario)
- ✅ **Algoritmo FIFO inverso** (ordena por saldo descendente)
- ✅ **Validación de stock disponible** antes de afectar inventario
- ✅ **Afectación automática de inventario** al crear facturas de venta
- ✅ **Manejo de combos** con deducción de componentes
- ✅ **Operaciones asíncronas** con asyncpg
- ✅ **Transacciones atómicas** para integridad de datos

## Estructura de Archivos

```
/home/gojofx/projects/eholding/esuite_getdata_api/
├── app/
│   ├── models/
│   │   └── kardex.py                 # Modelos Pydantic para Kardex
│   └── services/
│       └── kardex_service.py         # Lógica de negocio de inventario
└── KARDEX_INVENTORY_SYSTEM.md        # Esta documentación
```

## Modelos de Datos

### 1. KardexMovimientoRequest

Modelo para crear movimientos de inventario (entradas o salidas).

```python
from app.models.kardex import KardexMovimientoRequest, MovimientoTipo

movimiento = KardexMovimientoRequest(
    cliente_id=1,
    bodega_id=2,
    insumo_id=150,
    movimiento_id=MovimientoTipo.COMPRA,  # 1 = Compra
    insumocantidad=100,
    insumovalor=25000,  # Valor unitario
    lote="LOTE-2025-001",
    fecha_vencimiento="2026-12-31",
    creadopor=5,  # Usuario ID
    facturacompra_id=450,
    notas="Compra inicial de inventario"
)
```

### 2. AfectacionInventarioRequest

Modelo para afectar (deducir) inventario al crear una factura de venta.

```python
from app.models.kardex import AfectacionInventarioRequest, AfectacionInventarioDetalle

request = AfectacionInventarioRequest(
    factura_id=1250,
    bodega_id=2,
    usuario_id=5,
    detalles=[
        AfectacionInventarioDetalle(
            insumo_id=150,
            cantidad=10,
            tipoproducto_id=2  # Producto terminado
        ),
        AfectacionInventarioDetalle(
            insumo_id=200,
            cantidad=5,
            tipoproducto_id=4  # Combo
        )
    ]
)
```

### 3. ValidacionStockRequest

Modelo para validar disponibilidad de stock antes de crear una factura.

```python
from app.models.kardex import ValidacionStockRequest, ItemValidacionStock

request = ValidacionStockRequest(
    bodega_id=2,
    items=[
        ItemValidacionStock(
            insumo_id=150,
            cantidad_requerida=10,
            tipoproducto_id=2
        )
    ]
)
```

## Uso del Servicio

### Inicialización

```python
from app.services.kardex_service import KardexService

# Inicializar servicio para un cliente específico
kardex_service = KardexService(client_code="CLIENTE001")
```

### 1. Validar Stock Disponible

Antes de crear una factura, valida que hay suficiente stock:

```python
from app.models.kardex import ValidacionStockRequest, ItemValidacionStock

request = ValidacionStockRequest(
    bodega_id=2,
    items=[
        ItemValidacionStock(
            insumo_id=150,
            cantidad_requerida=10,
            tipoproducto_id=2
        ),
        ItemValidacionStock(
            insumo_id=200,
            cantidad_requerida=5,
            tipoproducto_id=4
        )
    ]
)

resultado = await kardex_service.validar_stock_disponible(request)

if resultado.valido:
    print("✅ Stock disponible para todos los items")
else:
    print("❌ Stock insuficiente:")
    for item in resultado.items:
        if not item.suficiente:
            print(f"  - Producto {item.insumo_id}: "
                  f"Disponible: {item.cantidad_disponible}, "
                  f"Requerido: {item.cantidad_requerida}")
```

### 2. Afectar Inventario al Crear Factura de Venta

Cuando se crea una factura de venta, deducir automáticamente el inventario:

```python
# Detalles de la factura (desde el request de factura)
detalles = [
    {
        'insumo_id': 150,
        'cantidad': 10,
        'tipoproducto_id': 2
    },
    {
        'insumo_id': 200,
        'cantidad': 5,
        'tipoproducto_id': 4  # Combo - deducirá componentes
    }
]

try:
    resultado = await kardex_service.afectar_inventario_factura(
        factura_id=1250,
        bodega_id=2,
        usuario_id=5,
        detalles=detalles,
        cliente_id=1,
        validar_stock=True  # Lanzará excepción si no hay stock
    )

    print(f"✅ Inventario afectado exitosamente")
    print(f"   Movimientos creados: {resultado.movimientos_creados}")

    for linea in resultado.detalles:
        print(f"   - Kardex origen: {linea.kardex_origen_id}, "
              f"Cantidad: {linea.cantidad_tomada}, "
              f"Lote: {linea.lote}")

except InsufficientStockError as e:
    print(f"❌ Stock insuficiente: {e}")
    print(f"   Producto: {e.codigo} - {e.nombre}")
    print(f"   Requerido: {e.requerido}, Disponible: {e.disponible}")
```

### 3. Crear Movimiento de Entrada (Compra, Producción, Ajuste)

Registrar entradas de inventario por compras, producción o ajustes:

```python
from app.models.kardex import KardexMovimientoRequest, MovimientoTipo

movimiento = KardexMovimientoRequest(
    cliente_id=1,
    bodega_id=2,
    insumo_id=150,
    movimiento_id=MovimientoTipo.COMPRA,  # 1 = Compra
    insumocantidad=100,
    insumovalor=25000,
    lote="LOTE-2025-001",
    fecha_vencimiento="2026-12-31",
    creadopor=5,
    facturacompra_id=450
)

kardex_id = await kardex_service.crear_movimiento_entrada(movimiento)
print(f"✅ Movimiento de entrada creado: Kardex ID {kardex_id}")
```

### 4. Consultar Saldo de un Producto

Obtener el stock disponible actual de un producto:

```python
saldo = await kardex_service.obtener_saldo_producto(
    insumo_id=150,
    bodega_id=2
)

print(f"Stock disponible: {saldo} unidades")
```

### 5. Consultar Movimientos de un Producto

Obtener historial de movimientos:

```python
movimientos = await kardex_service.obtener_movimientos_producto(
    insumo_id=150,
    bodega_id=2,
    limit=50
)

for mov in movimientos:
    print(f"Fecha: {mov['created_at']}, "
          f"Tipo: {mov['movimiento_nombre']}, "
          f"Cantidad: {mov['insumocantidad']}, "
          f"Saldo: {mov['insumosaldo']}")
```

## Integración con el Servicio de Facturas

### Modificar InvoiceService para Afectar Inventario

Editar `/app/services/invoice_service.py`:

```python
from app.services.kardex_service import KardexService, InsufficientStockError

class InvoiceService:
    def __init__(self, client_code: str):
        self.client_code = client_code
        self.kardex_service = KardexService(client_code)

    async def create_invoice(self, invoice: InvoiceRequest, ...) -> int:
        async with get_client_connection(self.client_code) as conn:
            async with conn.transaction():
                # 1. Crear factura
                factura_id = await self._insert_invoice(conn, invoice, ...)

                # 2. Crear detalles de factura
                await self._insert_invoice_details(conn, factura_id, invoice.detalles)

                # 3. AFECTAR INVENTARIO
                if not invoice.es_cotizacion:  # Solo si no es cotización
                    try:
                        detalles_inventario = [
                            {
                                'insumo_id': det.insumo_id,
                                'cantidad': det.cantidad,
                                'tipoproducto_id': det.tipoproducto_id
                            }
                            for det in invoice.detalles
                        ]

                        resultado = await self.kardex_service.afectar_inventario_factura(
                            factura_id=factura_id,
                            bodega_id=invoice.bodega_id,  # Obtener de auth user o request
                            usuario_id=invoice.creadopor_id,
                            detalles=detalles_inventario,
                            cliente_id=invoice.cliente_id,
                            validar_stock=True
                        )

                        logger.info(
                            "inventory_affected",
                            factura_id=factura_id,
                            movimientos_creados=resultado.movimientos_creados
                        )

                    except InsufficientStockError as e:
                        # La transacción se revertirá automáticamente
                        logger.error("insufficient_stock", error=str(e))
                        raise InvoiceValidationError([
                            ValidationError(
                                field="stock",
                                message=str(e),
                                code="INSUFFICIENT_STOCK"
                            )
                        ])

                # 4. Crear métodos de pago, etc.
                ...

                return factura_id
```

## Tipos de Movimientos

```python
class MovimientoTipo(IntEnum):
    COMPRA = 1               # Entrada por compra
    DEVOLUCION_COMPRA = 2    # Salida por devolución de compra
    PRODUCCION = 3           # Entrada por producción
    AJUSTE_ENTRADA = 4       # Entrada por ajuste de inventario
    VENTA = 5                # Salida por venta
    DEVOLUCION_VENTA = 6     # Entrada por devolución de venta
    AJUSTE_SALIDA = 7        # Salida por ajuste de inventario
    TRASLADO_ENTRADA = 8     # Entrada por traslado entre bodegas
    TRASLADO_SALIDA = 9      # Salida por traslado entre bodegas
```

## Tipos de Productos

```python
class TipoProducto(IntEnum):
    INSUMO = 1              # Materia prima / Insumo
    PRODUCTO_TERMINADO = 2  # Producto terminado
    SERVICIO = 3            # Servicio (NO afecta inventario)
    COMBO = 4               # Combo/Paquete de productos
```

## Algoritmo de Deducción de Inventario

### Para Productos Simples (Insumos y Productos Terminados)

1. **Consultar registros de Kardex disponibles:**
   - Bodega específica
   - Estado activo (`estado_id = 5`)
   - Saldo mayor a 0 (`insumosaldo > 0`)
   - **Ordenar por `insumosaldo DESC`** (tomar primero de lotes con más stock)

2. **Validar stock total disponible:**
   - Sumar todos los `insumosaldo`
   - Si total < cantidad requerida → lanzar `InsufficientStockError`

3. **Deducir de cada lote hasta completar:**
   ```
   cantidad_restante = cantidad_requerida

   Para cada registro en inventario:
       Si cantidad_restante == 0:
           break

       Si cantidad_restante >= saldo_lote:
           # Tomar todo el lote
           cantidad_tomar = saldo_lote
           cantidad_restante -= saldo_lote
       Sino:
           # Tomar solo lo necesario
           cantidad_tomar = cantidad_restante
           cantidad_restante = 0

       Crear movimiento Kardex (salida):
           - kardex_id = kardex_origen_id
           - movimiento_id = 5 (VENTA)
           - insumocantidad = cantidad_tomar
           - facturaventa_id = ID de factura
   ```

### Para Combos (Paquetes de Productos)

1. **Obtener componentes del combo:**
   - Consultar tabla `insumocombos`
   - Filtrar por `insumopadre_id = combo_id`
   - Solo componentes activos (`estadoactivo = true`)

2. **Para cada componente:**
   - Calcular cantidad total: `cantidad_componente * cantidad_combo`
   - Deducir usando el algoritmo de productos simples

3. **Validación:**
   - Si algún componente no tiene stock suficiente → lanzar excepción
   - Especificar qué componente específico falta

### Ejemplo de Flujo Completo

```
Venta de 15 unidades del producto X:
Inventario disponible:
  - Lote A: 20 unidades @ $1000
  - Lote B: 8 unidades @ $1200
  - Lote C: 5 unidades @ $950

Algoritmo (ordenado por saldo DESC):
1. Tomar de Lote A (20 > 15):
   → Tomar 15 unidades
   → Crear Kardex: cantidad=15, valor=1000, kardex_id=LOTE_A_ID
   → cantidad_restante = 0
   → FIN

Resultado:
- 1 movimiento Kardex creado
- Lote A queda con saldo: 5 unidades
```

```
Venta de 30 unidades del producto Y:
Inventario disponible:
  - Lote D: 20 unidades @ $500
  - Lote E: 12 unidades @ $520

Algoritmo:
1. Tomar de Lote D (20 < 30):
   → Tomar 20 unidades
   → Crear Kardex: cantidad=20, valor=500
   → cantidad_restante = 10

2. Tomar de Lote E (12 > 10):
   → Tomar 10 unidades
   → Crear Kardex: cantidad=10, valor=520
   → cantidad_restante = 0
   → FIN

Resultado:
- 2 movimientos Kardex creados
- Lote D queda con saldo: 0
- Lote E queda con saldo: 2
```

## Estructura de la Tabla Kardex

```sql
CREATE TABLE kardexes (
    id SERIAL PRIMARY KEY,
    kardex_id INTEGER,  -- ID del kardex padre (para salidas)
    kardexkey VARCHAR(32) UNIQUE NOT NULL,  -- Hash MD5 único

    -- Referencias
    cliente_id INTEGER NOT NULL,
    bodega_id INTEGER NOT NULL,
    insumo_id INTEGER NOT NULL,
    movimiento_id INTEGER NOT NULL,
    estado_id INTEGER NOT NULL DEFAULT 5,

    -- Cantidades y valores
    insumocantidad NUMERIC(15,4) NOT NULL,  -- Cantidad del movimiento
    insumovalor NUMERIC(15,4) NOT NULL,     -- Valor unitario
    insumosaldo NUMERIC(15,4),               -- Saldo restante (NULL para salidas)

    -- Trazabilidad
    lote VARCHAR(50),
    fecha_vencimiento DATE,

    -- Referencias a documentos
    facturaventa_id INTEGER,
    facturacompra_id INTEGER,
    ordenproduccion_id INTEGER,
    ajusteinventario_id INTEGER,

    -- Auditoría
    creadopor INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP,

    -- Notas adicionales
    notas TEXT,

    -- Índices
    INDEX idx_kardex_insumo_bodega (insumo_id, bodega_id),
    INDEX idx_kardex_saldo (insumosaldo),
    INDEX idx_kardex_estado (estado_id),
    INDEX idx_kardex_facturaventa (facturaventa_id)
);
```

## Manejo de Errores

### InsufficientStockError

Se lanza cuando no hay suficiente stock para completar una venta:

```python
try:
    resultado = await kardex_service.afectar_inventario_factura(...)
except InsufficientStockError as e:
    # e.insumo_id: ID del producto
    # e.codigo: Código interno del producto
    # e.nombre: Nombre del producto
    # e.requerido: Cantidad requerida
    # e.disponible: Cantidad disponible

    return JSONResponse(
        status_code=400,
        content={
            "error": "INSUFFICIENT_STOCK",
            "message": str(e),
            "details": {
                "insumo_id": e.insumo_id,
                "codigo": e.codigo,
                "nombre": e.nombre,
                "requerido": float(e.requerido),
                "disponible": float(e.disponible)
            }
        }
    )
```

## Consideraciones Importantes

### 1. Transacciones Atómicas

Siempre usar transacciones al afectar inventario junto con otras operaciones:

```python
async with get_client_connection(client_code) as conn:
    async with conn.transaction():
        # Crear factura
        factura_id = await crear_factura(conn, ...)

        # Afectar inventario
        await kardex_service.afectar_inventario_factura(...)

        # Si hay error, se revierte TODO automáticamente
```

### 2. Orden de Deducción (FIFO Inverso)

El sistema ordena por `insumosaldo DESC`, lo que significa que toma primero de los lotes con **más stock**, no necesariamente los más antiguos. Si necesitas FIFO tradicional (First In, First Out), cambiar a:

```python
ORDER BY id ASC  -- O por fecha de entrada
```

### 3. Validación de Stock

Siempre validar stock ANTES de crear la factura:

```python
# Paso 1: Validar stock
validacion = await kardex_service.validar_stock_disponible(request)
if not validacion.valido:
    raise HTTPException(400, "Stock insuficiente")

# Paso 2: Crear factura y afectar inventario
factura_id = await invoice_service.create_invoice(...)
```

### 4. Servicios NO Afectan Inventario

Los productos con `tipoproducto_id = 3` (Servicios) no generan movimientos de Kardex.

### 5. Manejo de Combos

Los combos deducen COMPONENTES, no el combo en sí. Asegúrate de que:
- Todos los componentes estén configurados en `insumocombos`
- Todos los componentes tengan stock suficiente

## Testing

### Ejemplo de Pruebas Unitarias

```python
import pytest
from app.services.kardex_service import KardexService, InsufficientStockError
from app.models.kardex import ValidacionStockRequest, ItemValidacionStock

@pytest.mark.asyncio
async def test_validar_stock_suficiente():
    service = KardexService("TEST_CLIENT")

    request = ValidacionStockRequest(
        bodega_id=1,
        items=[
            ItemValidacionStock(
                insumo_id=100,
                cantidad_requerida=5,
                tipoproducto_id=2
            )
        ]
    )

    resultado = await service.validar_stock_disponible(request)
    assert resultado.valido == True

@pytest.mark.asyncio
async def test_afectar_inventario_insuficiente():
    service = KardexService("TEST_CLIENT")

    with pytest.raises(InsufficientStockError) as exc_info:
        await service.afectar_inventario_factura(
            factura_id=999,
            bodega_id=1,
            usuario_id=1,
            detalles=[{'insumo_id': 100, 'cantidad': 1000, 'tipoproducto_id': 2}],
            cliente_id=1
        )

    assert exc_info.value.insumo_id == 100
```

## Próximos Pasos

1. **Crear endpoints REST** en `/app/api/routes/kardex.py`:
   - `POST /api/v1/kardex/validate-stock` - Validar stock
   - `POST /api/v1/kardex/movements/entry` - Crear entrada
   - `GET /api/v1/kardex/stock/{insumo_id}` - Consultar saldo
   - `GET /api/v1/kardex/movements/{insumo_id}` - Historial

2. **Integrar con InvoiceService** (ver sección anterior)

3. **Agregar reportes de inventario:**
   - Stock valorizado por bodega
   - Productos bajo stock mínimo
   - Movimientos por rango de fechas
   - Productos próximos a vencer

4. **Implementar ajustes de inventario** (correcciones, mermas, etc.)

5. **Agregar soporte para traslados** entre bodegas

## Soporte

Para dudas o problemas con la implementación, consultar:
- Este documento
- Código fuente en `/app/services/kardex_service.py`
- Modelos en `/app/models/kardex.py`

---

**Autor:** Sistema ESuite GetData API
**Fecha:** 2025-12-31
**Versión:** 1.0