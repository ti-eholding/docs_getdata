# Contexto - Sistema Kardex

Este directorio contiene toda la información de referencia sobre el sistema de inventarios Kardex integrado con el módulo de facturas.

## Archivos Incluidos

### Código Fuente
- **kardex_models.py** - Modelos Pydantic para validación de datos de inventario
- **kardex_service.py** - Lógica de negocio del sistema Kardex (validación, deducción, movimientos)
- **kardex_routes.py** - Endpoints REST de Kardex (DESHABILITADOS - solo uso interno)

### Documentación
- **KARDEX_README.md** - Documentación general del sistema Kardex
- **KARDEX_INVENTORY_SYSTEM.md** - Detalles técnicos del sistema de inventarios
- **KARDEX_INTEGRATION_GUIDE.md** - Guía de integración con facturas

## Funcionalidad Principal

El sistema Kardex se integró con el módulo de facturas para:

1. **Validar stock ANTES de crear factura**: Evita crear facturas si no hay inventario suficiente
2. **Deducir inventario DESPUÉS de crear factura**: Afecta el inventario automáticamente usando algoritmo FIFO
3. **Soportar diferentes tipos de productos**:
   - Productos simples (Insumo, Producto Terminado)
   - Combos (deduce componentes individuales)
   - Servicios (no afecta inventario)

## Flujo de Integración

```
POST /api/v1/invoices/single
  ↓
  ├─ Si afectar_inventario=true y es_cotizacion=false:
  │   ├─ Validar stock disponible (PRE-transacción)
  │   ├─ Si stock insuficiente → Error 400
  │   └─ Si stock suficiente → Continuar
  ↓
  ├─ Crear factura en DB (dentro de transacción)
  ↓
  └─ Afectar inventario (POST-creación, DENTRO de transacción)
      ├─ Validar stock nuevamente (protección contra race conditions)
      ├─ Deducir de lotes usando FIFO
      └─ Crear movimientos Kardex tipo 5 (VENTA)
```

## Campos Agregados a Facturas

```python
class InvoiceRequest:
    bodega_id: Optional[int]           # Bodega de donde se descuenta
    afectar_inventario: bool = True    # Si debe afectar inventario
    es_cotizacion: bool = False        # Si es cotización (no afecta inventario)

class InvoiceDetail:
    tipoproducto_id: Optional[int] = 1 # Tipo de producto (1=Insumo, 2=Producto, 3=Servicio, 4=Combo)
```

## Endpoints Deshabilitados

Los endpoints REST de Kardex (`/api/v1/kardex/*`) están **deshabilitados** en `main.py` porque:
- El inventario es un proceso interno
- No debe ser manipulado directamente desde el API externo
- Solo se afecta a través de las facturas

## Notas Importantes

- El sistema usa validación en dos fases para evitar race conditions
- Servicios (tipoproducto_id=3) nunca afectan inventario
- Combos deducen sus componentes, no el combo en sí
- El algoritmo FIFO toma de lotes con mayor saldo primero (ORDER BY insumosaldo DESC)
- Toda la operación es atómica (rollback si falla cualquier paso)

## Archivos Relacionados en el Proyecto

- `app/models/invoices.py` - Modelos actualizados con campos de inventario
- `app/services/invoice_service.py` - Servicio actualizado con integración Kardex
- `app/api/routes/invoices.py` - Manejo de errores de stock insuficiente
- `main.py` - Endpoints Kardex comentados