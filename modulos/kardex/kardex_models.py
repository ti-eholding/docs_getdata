"""
Kardex (Inventory) models for ESuite GetData API

This module contains Pydantic models for inventory management using the Kardex system.
Kardex is a perpetual inventory tracking system that records all inventory movements.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime, date
from decimal import Decimal
from enum import IntEnum


class MovimientoTipo(IntEnum):
    """Inventory movement types"""
    COMPRA = 1  # Purchase
    DEVOLUCION_COMPRA = 2  # Purchase return
    PRODUCCION = 3  # Production
    AJUSTE_ENTRADA = 4  # Adjustment IN
    VENTA = 5  # Sale
    DEVOLUCION_VENTA = 6  # Sale return
    AJUSTE_SALIDA = 7  # Adjustment OUT
    TRASLADO_ENTRADA = 8  # Transfer IN
    TRASLADO_SALIDA = 9  # Transfer OUT


class TipoProducto(IntEnum):
    """Product types"""
    INSUMO = 1  # Raw material/Supply
    PRODUCTO_TERMINADO = 2  # Finished product
    SERVICIO = 3  # Service
    COMBO = 4  # Product combo/bundle


class KardexMovimientoRequest(BaseModel):
    """
    Request model for creating a Kardex inventory movement

    This model represents a single inventory movement (entrada/salida)
    """
    # Movement identification
    kardex_id: Optional[int] = Field(None, description="Parent kardex ID (for exits)")
    kardexkey: Optional[str] = Field(None, description="Unique movement key (auto-generated if not provided)")

    # Basic information
    cliente_id: int = Field(..., description="Client ID")
    bodega_id: int = Field(..., description="Warehouse ID")
    insumo_id: int = Field(..., description="Product/supply ID")

    # Movement details
    movimiento_id: int = Field(..., description="Movement type ID (1=Purchase, 5=Sale, etc.)")
    estado_id: int = Field(5, description="Status ID (5=Active)")

    # Quantities and values
    insumocantidad: Decimal = Field(..., gt=0, description="Quantity moved")
    insumovalor: Decimal = Field(..., ge=0, description="Unit cost/value")
    insumosaldo: Optional[Decimal] = Field(None, ge=0, description="Remaining balance (auto-calculated for exits)")

    # Lot tracking
    lote: Optional[str] = Field(None, max_length=50, description="Lot/batch number")
    fecha_vencimiento: Optional[date] = Field(None, description="Expiration date")

    # Document references
    facturaventa_id: Optional[int] = Field(None, description="Sales invoice ID")
    facturacompra_id: Optional[int] = Field(None, description="Purchase invoice ID")
    ordenproduccion_id: Optional[int] = Field(None, description="Production order ID")
    ajusteinventario_id: Optional[int] = Field(None, description="Inventory adjustment ID")

    # Audit fields
    creadopor: int = Field(..., description="User ID who created the movement")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")

    # Additional metadata
    notas: Optional[str] = Field(None, description="Additional notes")


class KardexLineaDetalle(BaseModel):
    """
    Detailed line for inventory deduction

    Used internally to track how inventory is deducted from multiple lots
    """
    kardex_origen_id: int = Field(..., description="Origin kardex record ID")
    cantidad_tomada: Decimal = Field(..., gt=0, description="Quantity taken from this lot")
    valor_unitario: Decimal = Field(..., ge=0, description="Unit cost from this lot")
    lote: Optional[str] = Field(None, description="Lot number")
    saldo_restante: Decimal = Field(..., ge=0, description="Remaining balance in origin lot")


class InventarioDisponible(BaseModel):
    """
    Available inventory information for a product
    """
    insumo_id: int = Field(..., description="Product ID")
    bodega_id: int = Field(..., description="Warehouse ID")
    cantidad_total: Decimal = Field(..., ge=0, description="Total available quantity")
    lotes: List[Dict[str, Any]] = Field(default_factory=list, description="Available lots with quantities")


class AfectacionInventarioRequest(BaseModel):
    """
    Request model for inventory affectation (deduction)

    Used when creating sales invoices to deduct inventory
    """
    factura_id: int = Field(..., description="Invoice ID to link movements")
    bodega_id: int = Field(..., description="Warehouse ID to deduct from")
    usuario_id: int = Field(..., description="User ID performing the operation")

    detalles: List['AfectacionInventarioDetalle'] = Field(
        ...,
        min_items=1,
        description="Products to deduct from inventory"
    )


class AfectacionInventarioDetalle(BaseModel):
    """
    Detail line for inventory affectation
    """
    insumo_id: int = Field(..., description="Product ID")
    cantidad: Decimal = Field(..., gt=0, description="Quantity to deduct")
    tipoproducto_id: int = Field(..., description="Product type (1=Insumo, 2=Producto, 4=Combo)")

    # For combos
    componentes: Optional[List['ComponenteCombo']] = Field(
        None,
        description="Combo components (only for tipoproducto_id=4)"
    )


class ComponenteCombo(BaseModel):
    """
    Component of a product combo
    """
    insumo_id: int = Field(..., description="Component product ID")
    cantidad: Decimal = Field(..., gt=0, description="Quantity per combo unit")
    tipoproducto_id: int = Field(..., description="Component product type")


class AfectacionInventarioResponse(BaseModel):
    """
    Response after inventory affectation
    """
    success: bool = Field(..., description="Whether the operation was successful")
    movimientos_creados: int = Field(0, description="Number of kardex movements created")
    detalles: List[KardexLineaDetalle] = Field(default_factory=list, description="Detailed deduction lines")
    errores: List[str] = Field(default_factory=list, description="Errors if any")


class ValidacionStockRequest(BaseModel):
    """
    Request to validate stock availability before creating invoice
    """
    bodega_id: int = Field(..., description="Warehouse ID")
    items: List['ItemValidacionStock'] = Field(..., min_items=1, description="Items to validate")


class ItemValidacionStock(BaseModel):
    """
    Item to validate stock availability
    """
    insumo_id: int = Field(..., description="Product ID")
    cantidad_requerida: Decimal = Field(..., gt=0, description="Required quantity")
    tipoproducto_id: int = Field(..., description="Product type")


class StockDisponibleResponse(BaseModel):
    """
    Response with stock availability information
    """
    insumo_id: int
    cantidad_disponible: Decimal
    cantidad_requerida: Decimal
    suficiente: bool
    lotes_disponibles: List[Dict[str, Any]] = Field(default_factory=list)


class ValidacionStockResponse(BaseModel):
    """
    Response after validating stock
    """
    valido: bool = Field(..., description="Whether all items have sufficient stock")
    items: List[StockDisponibleResponse] = Field(default_factory=list, description="Validation details per item")
    mensaje: Optional[str] = Field(None, description="Summary message")


# Update forward references
AfectacionInventarioRequest.model_rebuild()
AfectacionInventarioDetalle.model_rebuild()
ValidacionStockRequest.model_rebuild()