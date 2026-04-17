# Guía de Integración del Sistema Kardex con InvoiceService

## Descripción

Esta guía muestra cómo integrar el sistema Kardex de inventario con el servicio de facturas (`InvoiceService`) para que el inventario se afecte automáticamente al crear facturas de venta.

## Paso 1: Modificar el Modelo de Factura

### Archivo: `/app/models/invoices.py`

Agregar campos opcionales para control de inventario:

```python
class InvoiceRequest(BaseModel):
    """Complete invoice request model"""

    # ... campos existentes ...

    # Agregar estos campos:
    bodega_id: Optional[int] = Field(None, description="Warehouse ID to deduct inventory from")
    afectar_inventario: bool = Field(True, description="Whether to affect inventory (default: True)")
    es_cotizacion: bool = Field(False, description="Whether this is a quotation (no inventory affectation)")

    # ... resto de campos ...
```

### Archivo: `/app/models/invoices.py` - InvoiceDetail

Agregar tipo de producto si no existe:

```python
class InvoiceDetail(BaseModel):
    """Invoice line item detail"""

    # ... campos existentes ...

    # Agregar:
    tipoproducto_id: Optional[int] = Field(None, description="Product type ID (1=Insumo, 2=Producto, 3=Servicio, 4=Combo)")

    # ... resto de campos ...
```

## Paso 2: Modificar InvoiceService

### Archivo: `/app/services/invoice_service.py`

#### 2.1 Importar el servicio de Kardex

Agregar al inicio del archivo:

```python
from app.services.kardex_service import KardexService, InsufficientStockError
from app.models.kardex import ValidacionStockRequest, ItemValidacionStock
```

#### 2.2 Inicializar KardexService en el constructor

```python
class InvoiceService:
    """Service for processing invoices in ESuite"""

    def __init__(self, client_code: str):
        self.client_code = client_code
        self.kardex_service = KardexService(client_code)  # AGREGAR ESTA LÍNEA
```

#### 2.3 Agregar método de validación de stock

```python
async def _validar_stock_factura(
    self,
    detalles: List[InvoiceDetail],
    bodega_id: int
) -> None:
    """
    Validate that sufficient stock exists for all invoice items

    Args:
        detalles: Invoice details
        bodega_id: Warehouse ID

    Raises:
        InvoiceValidationError: If insufficient stock
    """
    items = []

    for detalle in detalles:
        # Only validate inventory for products (not services)
        if detalle.tipoproducto_id not in [1, 2, 4]:  # Skip services
            continue

        items.append(ItemValidacionStock(
            insumo_id=detalle.insumo_id,
            cantidad_requerida=detalle.cantidad,
            tipoproducto_id=detalle.tipoproducto_id
        ))

    if not items:
        return  # No items to validate

    request = ValidacionStockRequest(
        bodega_id=bodega_id,
        items=items
    )

    resultado = await self.kardex_service.validar_stock_disponible(request)

    if not resultado.valido:
        # Build error messages
        errores = []
        for item in resultado.items:
            if not item.suficiente:
                errores.append(ValidationError(
                    field=f"stock.insumo_{item.insumo_id}",
                    message=f"Stock insuficiente para producto {item.insumo_id}. "
                            f"Disponible: {item.cantidad_disponible}, "
                            f"Requerido: {item.cantidad_requerida}",
                    code="INSUFFICIENT_STOCK"
                ))

        raise InvoiceValidationError(errores)
```

#### 2.4 Agregar método para afectar inventario

```python
async def _afectar_inventario_factura(
    self,
    conn,
    factura_id: int,
    bodega_id: int,
    usuario_id: int,
    cliente_id: int,
    detalles: List[InvoiceDetail]
) -> None:
    """
    Deduct inventory for invoice items

    Args:
        conn: Database connection
        factura_id: Created invoice ID
        bodega_id: Warehouse ID
        usuario_id: User ID
        cliente_id: Client ID
        detalles: Invoice details

    Raises:
        InsufficientStockError: If stock is insufficient
    """
    # Prepare details for kardex service
    detalles_inventario = []

    for detalle in detalles:
        # Get product type if not provided
        tipoproducto_id = detalle.tipoproducto_id
        if tipoproducto_id is None:
            tipoproducto_id = await conn.fetchval(
                "SELECT tipoproducto_id FROM insumos WHERE id = $1",
                detalle.insumo_id
            )

        # Skip services
        if tipoproducto_id == 3:
            continue

        detalles_inventario.append({
            'insumo_id': detalle.insumo_id,
            'cantidad': detalle.cantidad,
            'tipoproducto_id': tipoproducto_id
        })

    if not detalles_inventario:
        logger.info("no_inventory_items", factura_id=factura_id)
        return

    # Deduct inventory
    try:
        resultado = await self.kardex_service.afectar_inventario_factura(
            factura_id=factura_id,
            bodega_id=bodega_id,
            usuario_id=usuario_id,
            detalles=detalles_inventario,
            cliente_id=cliente_id,
            validar_stock=True
        )

        logger.info(
            "inventory_affected",
            factura_id=factura_id,
            movimientos_creados=resultado.movimientos_creados
        )

    except InsufficientStockError as e:
        logger.error(
            "insufficient_stock_on_invoice",
            factura_id=factura_id,
            insumo_id=e.insumo_id,
            error=str(e)
        )
        raise
```

#### 2.5 Modificar el método create_invoice

Integrar las validaciones y afectación de inventario en el flujo de creación de facturas.

**OPCIÓN A: Validar stock ANTES de crear la factura (Recomendado)**

```python
async def create_invoice(
    self,
    invoice: InvoiceRequest,
    validate_references: bool = True
) -> int:
    """
    Create a new invoice in ESuite

    Args:
        invoice: Invoice data
        validate_references: Whether to validate references

    Returns:
        Created invoice ID

    Raises:
        InvoiceValidationError: If validation fails
        InsufficientStockError: If insufficient stock
    """
    # 1. Validate invoice data
    errors = await self.validate_invoice(invoice, validate_references)
    if errors:
        raise InvoiceValidationError(errors)

    # 2. VALIDAR STOCK (NUEVO) - Solo si no es cotización
    if invoice.afectar_inventario and not invoice.es_cotizacion:
        if not invoice.bodega_id:
            raise InvoiceValidationError([
                ValidationError(
                    field="bodega_id",
                    message="bodega_id is required when afectar_inventario=True",
                    code="BODEGA_REQUIRED"
                )
            ])

        await self._validar_stock_factura(invoice.detalles, invoice.bodega_id)

    # 3. Create invoice in transaction
    async with get_client_connection(self.client_code) as conn:
        async with conn.transaction():
            # 3.1 Process provider (create/update)
            proveedor_id = await self._process_provider(conn, invoice.proveedor)

            # 3.2 Insert invoice
            factura_id = await self._insert_invoice(
                conn,
                invoice,
                proveedor_id
            )

            # 3.3 Insert invoice details
            await self._insert_invoice_details(conn, factura_id, invoice.detalles)

            # 3.4 Insert payment methods
            await self._insert_payment_methods(conn, factura_id, invoice.metodos_pago)

            # 3.5 Insert tax retentions
            if invoice.retenciones:
                await self._insert_tax_retentions(conn, factura_id, invoice.retenciones)

            # 3.6 AFECTAR INVENTARIO (NUEVO)
            if invoice.afectar_inventario and not invoice.es_cotizacion:
                await self._afectar_inventario_factura(
                    conn=conn,
                    factura_id=factura_id,
                    bodega_id=invoice.bodega_id,
                    usuario_id=invoice.creadopor_id,
                    cliente_id=invoice.cliente_id,
                    detalles=invoice.detalles
                )

            logger.info(
                "invoice_created_successfully",
                factura_id=factura_id,
                client_code=self.client_code,
                consecutivo=invoice.consecutivo
            )

            return factura_id
```

**OPCIÓN B: Validar stock DENTRO de la transacción**

Si prefieres validar todo dentro de la transacción:

```python
async def create_invoice(
    self,
    invoice: InvoiceRequest,
    validate_references: bool = True
) -> int:
    """Create a new invoice in ESuite"""

    # 1. Validate invoice data (basic validation)
    errors = await self.validate_invoice(invoice, validate_references)
    if errors:
        raise InvoiceValidationError(errors)

    # 2. Create invoice in transaction
    async with get_client_connection(self.client_code) as conn:
        async with conn.transaction():
            # 2.1 VALIDAR STOCK dentro de la transacción
            if invoice.afectar_inventario and not invoice.es_cotizacion:
                if not invoice.bodega_id:
                    raise InvoiceValidationError([
                        ValidationError(
                            field="bodega_id",
                            message="bodega_id is required",
                            code="BODEGA_REQUIRED"
                        )
                    ])

                # Usar el mismo conn para validar stock
                # (requiere adaptar _validar_stock_factura para aceptar conn)
                await self._validar_stock_factura_conn(
                    conn,
                    invoice.detalles,
                    invoice.bodega_id
                )

            # 2.2 Process provider
            proveedor_id = await self._process_provider(conn, invoice.proveedor)

            # 2.3 Insert invoice
            factura_id = await self._insert_invoice(conn, invoice, proveedor_id)

            # 2.4 Insert details
            await self._insert_invoice_details(conn, factura_id, invoice.detalles)

            # 2.5 Insert payment methods
            await self._insert_payment_methods(conn, factura_id, invoice.metodos_pago)

            # 2.6 Insert retentions
            if invoice.retenciones:
                await self._insert_tax_retentions(conn, factura_id, invoice.retenciones)

            # 2.7 AFECTAR INVENTARIO
            if invoice.afectar_inventario and not invoice.es_cotizacion:
                await self._afectar_inventario_factura(
                    conn=conn,
                    factura_id=factura_id,
                    bodega_id=invoice.bodega_id,
                    usuario_id=invoice.creadopor_id,
                    cliente_id=invoice.cliente_id,
                    detalles=invoice.detalles
                )

            return factura_id
```

## Paso 3: Actualizar el Endpoint de Facturas

### Archivo: `/app/api/routes/invoices.py`

Modificar el endpoint de creación de facturas para manejar errores de inventario:

```python
from app.services.kardex_service import InsufficientStockError

@router.post(
    "/single",
    response_model=InvoiceProcessingResult,
    status_code=status.HTTP_201_CREATED,
    summary="Create a single invoice"
)
async def create_single_invoice(
    invoice: InvoiceRequest,
    client_config: ClientConfig = Depends(get_current_client),
    current_user: dict = Depends(get_current_user)
):
    """Create a single invoice"""
    try:
        invoice_service = InvoiceService(client_config.client_code)

        # ... código existente ...

        factura_id = await invoice_service.create_invoice(
            invoice=invoice,
            validate_references=True
        )

        # ... código existente ...

    except InsufficientStockError as e:
        # Handle insufficient stock error
        logger.error("insufficient_stock", error=str(e))

        await audit_logger.log_api_usage(
            client_code=client_config.client_code,
            endpoint="/api/v1/invoices/single",
            method="POST",
            status_code=400,
            user_id=current_user.get('id'),
            error_message=str(e)
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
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

    except InvoiceValidationError as e:
        # ... manejo existente ...
        pass

    except Exception as e:
        # ... manejo existente ...
        pass
```

## Paso 4: Registrar las Rutas de Kardex

### Archivo: `/main.py`

Agregar el router de Kardex:

```python
from app.api.routes import (
    invoices,
    sales_orders,
    accounting_vouchers,
    api_clients,
    admin_users,
    auth,
    batches,
    health,
    kardex  # AGREGAR
)

# ... código existente ...

# Include routers
app.include_router(invoices.router, prefix="/api/v1")
app.include_router(sales_orders.router, prefix="/api/v1")
app.include_router(accounting_vouchers.router, prefix="/api/v1")
app.include_router(kardex.router, prefix="/api/v1")  # AGREGAR
app.include_router(api_clients.router, prefix="/api/v1")
app.include_router(admin_users.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(batches.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
```

## Paso 5: Testing

### Prueba 1: Validar Stock

```bash
curl -X POST "http://localhost:8000/api/v1/kardex/validate-stock" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "bodega_id": 1,
    "items": [
      {
        "insumo_id": 100,
        "cantidad_requerida": 10,
        "tipoproducto_id": 2
      }
    ]
  }'
```

### Prueba 2: Crear Factura con Afectación de Inventario

```bash
curl -X POST "http://localhost:8000/api/v1/invoices/single" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "consecutivo": 1001,
    "fecha_emision": "2025-12-31",
    "cliente_id": 1,
    "bodega_id": 1,
    "afectar_inventario": true,
    "es_cotizacion": false,
    "proveedor": {
      "nombre": "Cliente Test",
      "identificacion": "123456789",
      "tipodocumento_id": 1,
      "vinculocomercial_id": 3,
      ...
    },
    "detalles": [
      {
        "codigointerno": "PROD001",
        "insumo_id": 100,
        "cantidad": 5,
        "valorunidad": 10000,
        "valortotal": 50000,
        "tipoproducto_id": 2
      }
    ],
    "metodos_pago": [...],
    ...
  }'
```

### Prueba 3: Consultar Saldo de Producto

```bash
curl -X GET "http://localhost:8000/api/v1/kardex/stock/100?bodega_id=1" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

### Prueba 4: Consultar Movimientos

```bash
curl -X GET "http://localhost:8000/api/v1/kardex/movements/100?bodega_id=1&limit=50" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## Paso 6: Manejo de Errores

### Errores Comunes

1. **Stock Insuficiente**
```json
{
  "error": "INSUFFICIENT_STOCK",
  "message": "Stock insuficiente para PROD001 - Producto Test. Requerido: 100, Disponible: 50",
  "details": {
    "insumo_id": 100,
    "codigo": "PROD001",
    "nombre": "Producto Test",
    "requerido": 100.0,
    "disponible": 50.0
  }
}
```

2. **Bodega No Especificada**
```json
{
  "error": "VALIDATION_ERROR",
  "message": "bodega_id is required when afectar_inventario=True",
  "code": "BODEGA_REQUIRED"
}
```

3. **Componente de Combo Sin Stock**
```json
{
  "error": "INSUFFICIENT_STOCK",
  "message": "Stock insuficiente para COMP001 - Componente A. Requerido: 20, Disponible: 10",
  ...
}
```

## Consideraciones de Performance

1. **Validación de Stock:**
   - La validación ANTES de la transacción es más rápida pero puede haber race conditions
   - La validación DENTRO de la transacción es más segura pero más lenta

2. **Índices en la Base de Datos:**

```sql
-- Índices recomendados para la tabla kardexes
CREATE INDEX idx_kardex_insumo_bodega_saldo
  ON kardexes (insumo_id, bodega_id, insumosaldo)
  WHERE estado_id = 5 AND insumosaldo > 0;

CREATE INDEX idx_kardex_facturaventa
  ON kardexes (facturaventa_id)
  WHERE facturaventa_id IS NOT NULL;
```

3. **Cacheo (Opcional):**
   - Considerar cachear saldos de productos más consultados
   - Usar Redis para stock en tiempo real

## Rollback de Inventario

Si necesitas revertir una factura y devolver el inventario:

```python
async def anular_factura_y_restaurar_inventario(
    self,
    factura_id: int,
    usuario_id: int,
    motivo: str
) -> None:
    """
    Cancel an invoice and restore inventory

    This would require:
    1. Mark invoice as cancelled
    2. Create reverse kardex movements (devolucion_venta)
    3. Update insumosaldo in original kardex records
    """
    # TODO: Implement when needed
    pass
```

## Resumen de Cambios

### Archivos Creados:
1. ✅ `/app/models/kardex.py` - Modelos Pydantic
2. ✅ `/app/services/kardex_service.py` - Lógica de inventario
3. ✅ `/app/api/routes/kardex.py` - Endpoints REST
4. ✅ `/KARDEX_INVENTORY_SYSTEM.md` - Documentación
5. ✅ `/KARDEX_INTEGRATION_GUIDE.md` - Esta guía

### Archivos a Modificar:
1. `/app/models/invoices.py` - Agregar campos de inventario
2. `/app/services/invoice_service.py` - Integrar KardexService
3. `/app/api/routes/invoices.py` - Manejar errores de stock
4. `/main.py` - Registrar router de Kardex

## Siguientes Pasos

1. Implementar la integración siguiendo esta guía
2. Ejecutar pruebas unitarias
3. Ejecutar pruebas de integración
4. Desplegar a ambiente de testing
5. Validar con datos reales
6. Documentar casos de uso específicos del cliente
7. Considerar implementar reportes de inventario

---

**Autor:** Sistema ESuite GetData API
**Fecha:** 2025-12-31
**Versión:** 1.0