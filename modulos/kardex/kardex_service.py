"""
Kardex Service for ESuite GetData API

This service handles all inventory management operations using the Kardex system.
It provides methods to:
- Validate stock availability
- Deduct inventory (afectar inventario) for sales
- Create inventory movements
- Handle different product types (simple products, combos)
"""

import asyncio
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from decimal import Decimal
import structlog
import hashlib
import time
import random
import uuid
import json

from app.core.database import get_client_connection
from app.models.kardex import (
    KardexMovimientoRequest,
    AfectacionInventarioRequest,
    AfectacionInventarioDetalle,
    AfectacionInventarioResponse,
    KardexLineaDetalle,
    ValidacionStockRequest,
    ValidacionStockResponse,
    StockDisponibleResponse,
    InventarioDisponible,
    MovimientoTipo,
    TipoProducto,
    ComponenteCombo
)

logger = structlog.get_logger()


class KardexServiceError(Exception):
    """Exception for Kardex service errors"""
    pass


class InsufficientStockError(KardexServiceError):
    """Exception when there is insufficient stock"""
    def __init__(self, insumo_id: int, codigo: str, nombre: str, requerido: Decimal, disponible: Decimal):
        self.insumo_id = insumo_id
        self.codigo = codigo
        self.nombre = nombre
        self.requerido = requerido
        self.disponible = disponible
        super().__init__(
            f"Stock insuficiente para {codigo} - {nombre}. "
            f"Requerido: {requerido}, Disponible: {disponible}"
        )


class KardexService:
    """Service for managing inventory through Kardex system"""

    def __init__(self, client_code: str):
        self.client_code = client_code

    @staticmethod
    def _generate_kardex_key(insumo_id: int, additional_data: str = "") -> str:
        """
        Generate unique kardex key using MD5 hash

        Args:
            insumo_id: Product ID
            additional_data: Additional data to include in hash

        Returns:
            MD5 hash string
        """
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        microtime = str(time.time())
        random_num = str(random.randint(1000, 9999))
        unique_id = str(uuid.uuid4())

        hash_input = f"{timestamp}{insumo_id}{additional_data}{microtime}{random_num}{unique_id}"
        return hashlib.md5(hash_input.encode()).hexdigest()

    async def validar_stock_disponible(
        self,
        request: ValidacionStockRequest
    ) -> ValidacionStockResponse:
        """
        Validate that sufficient stock is available for all items

        Args:
            request: Validation request with items to check

        Returns:
            Validation response with availability details
        """
        async with get_client_connection(self.client_code) as conn:
            items_response = []
            todos_validos = True

            for item in request.items:
                # Get available stock
                disponible = await self._get_stock_disponible(
                    conn,
                    item.insumo_id,
                    request.bodega_id,
                    item.tipoproducto_id
                )

                suficiente = disponible.cantidad_total >= item.cantidad_requerida

                items_response.append(StockDisponibleResponse(
                    insumo_id=item.insumo_id,
                    cantidad_disponible=disponible.cantidad_total,
                    cantidad_requerida=item.cantidad_requerida,
                    suficiente=suficiente,
                    lotes_disponibles=disponible.lotes
                ))

                if not suficiente:
                    todos_validos = False

            mensaje = "Stock disponible para todos los items" if todos_validos else "Stock insuficiente para algunos items"

            return ValidacionStockResponse(
                valido=todos_validos,
                items=items_response,
                mensaje=mensaje
            )

    async def afectar_inventario_factura(
        self,
        factura_id: int,
        bodega_id: int,
        usuario_id: int,
        detalles: List[Dict[str, Any]],
        cliente_id: int,
        validar_stock: bool = True
    ) -> AfectacionInventarioResponse:
        """
        Deduct inventory for a sales invoice

        This method implements the same logic as FacturaventaController.php
        It handles:
        - Simple products (Insumos & Productos terminados)
        - Product combos
        - Lot tracking (FIFO by available stock DESC)

        Args:
            factura_id: Invoice ID
            bodega_id: Warehouse ID
            usuario_id: User ID
            detalles: Invoice details with product information
            cliente_id: Client ID
            validar_stock: Whether to validate stock before deduction

        Returns:
            Response with created movements

        Raises:
            InsufficientStockError: If stock is insufficient
        """
        movimientos_creados = 0
        detalles_lineas = []
        errores = []

        async with get_client_connection(self.client_code) as conn:
            async with conn.transaction():
                for detalle in detalles:
                    insumo_id = detalle['insumo_id']
                    cantidad = Decimal(str(detalle['cantidad']))
                    tipoproducto_id = detalle.get('tipoproducto_id')

                    # Get product type if not provided
                    if tipoproducto_id is None:
                        tipoproducto_id = await conn.fetchval(
                            "SELECT tipoproducto_id FROM insumos WHERE id = $1",
                            insumo_id
                        )

                    # Handle based on product type
                    if tipoproducto_id in [TipoProducto.INSUMO, TipoProducto.PRODUCTO_TERMINADO]:
                        # Simple product - deduct from kardex
                        lineas = await self._afectar_producto_simple(
                            conn=conn,
                            insumo_id=insumo_id,
                            cantidad=cantidad,
                            bodega_id=bodega_id,
                            cliente_id=cliente_id,
                            usuario_id=usuario_id,
                            factura_id=factura_id,
                            validar_stock=validar_stock
                        )
                        detalles_lineas.extend(lineas)
                        movimientos_creados += len(lineas)

                    elif tipoproducto_id == TipoProducto.COMBO:
                        # Combo product - deduct each component
                        lineas = await self._afectar_producto_combo(
                            conn=conn,
                            insumo_combo_id=insumo_id,
                            cantidad_combo=cantidad,
                            bodega_id=bodega_id,
                            cliente_id=cliente_id,
                            usuario_id=usuario_id,
                            factura_id=factura_id,
                            validar_stock=validar_stock
                        )
                        detalles_lineas.extend(lineas)
                        movimientos_creados += len(lineas)

                    elif tipoproducto_id == TipoProducto.SERVICIO:
                        # Services don't affect inventory
                        logger.info(
                            "service_item_skipped",
                            insumo_id=insumo_id,
                            factura_id=factura_id
                        )
                        continue

                    else:
                        errores.append(f"Tipo de producto desconocido: {tipoproducto_id} para insumo {insumo_id}")

        return AfectacionInventarioResponse(
            success=len(errores) == 0,
            movimientos_creados=movimientos_creados,
            detalles=detalles_lineas,
            errores=errores
        )

    async def _afectar_producto_simple(
        self,
        conn,
        insumo_id: int,
        cantidad: Decimal,
        bodega_id: int,
        cliente_id: int,
        usuario_id: int,
        factura_id: int,
        validar_stock: bool = True
    ) -> List[KardexLineaDetalle]:
        """
        Deduct inventory for a simple product (Insumo or Producto Terminado)

        Algorithm:
        1. Get available kardex records with insumosaldo > 0
        2. Order by insumosaldo DESC (take from lots with more stock first)
        3. Deduct quantity from each lot until complete

        Args:
            conn: Database connection
            insumo_id: Product ID
            cantidad: Quantity to deduct
            bodega_id: Warehouse ID
            cliente_id: Client ID
            usuario_id: User ID
            factura_id: Invoice ID
            validar_stock: Whether to validate sufficient stock

        Returns:
            List of deduction details
        """
        cantidad_restante = cantidad
        lineas_detalle = []

        # Get available inventory ordered by stock DESC
        inventario_query = """
            SELECT id, insumosaldo, insumovalor, lote, bodega_id, insumo_id
            FROM kardexes
            WHERE bodega_id = $1
              AND estado_id = 5
              AND insumo_id = $2
              AND insumosaldo > 0
            ORDER BY insumosaldo DESC
        """

        inventario_records = await conn.fetch(inventario_query, bodega_id, insumo_id)

        if not inventario_records:
            if validar_stock:
                # Get product info for error message
                producto = await conn.fetchrow(
                    "SELECT codigointerno, nombre FROM insumos WHERE id = $1",
                    insumo_id
                )

                if not producto:
                    raise InsufficientStockError(
                        insumo_id=insumo_id,
                        codigo=f"ID_{insumo_id}",
                        nombre="Producto no encontrado",
                        requerido=cantidad,
                        disponible=Decimal('0')
                    )

                raise InsufficientStockError(
                    insumo_id=insumo_id,
                    codigo=producto['codigointerno'],
                    nombre=producto['nombre'],
                    requerido=cantidad,
                    disponible=Decimal('0')
                )
            else:
                logger.warning(
                    "no_stock_available",
                    insumo_id=insumo_id,
                    cantidad_requerida=cantidad,
                    factura_id=factura_id
                )
                return []

        # Validate total available stock
        if validar_stock:
            total_disponible = sum(Decimal(str(r['insumosaldo'])) for r in inventario_records)
            if total_disponible < cantidad:
                producto = await conn.fetchrow(
                    "SELECT codigointerno, nombre FROM insumos WHERE id = $1",
                    insumo_id
                )

                if not producto:
                    raise InsufficientStockError(
                        insumo_id=insumo_id,
                        codigo=f"ID_{insumo_id}",
                        nombre="Producto no encontrado",
                        requerido=cantidad,
                        disponible=total_disponible
                    )

                raise InsufficientStockError(
                    insumo_id=insumo_id,
                    codigo=producto['codigointerno'],
                    nombre=producto['nombre'],
                    requerido=cantidad,
                    disponible=total_disponible
                )

        # Deduct from each lot until complete
        for record in inventario_records:
            if cantidad_restante <= 0:
                break

            kardex_origen_id = record['id']
            saldo_lote = Decimal(str(record['insumosaldo']))
            valor_unitario = Decimal(str(record['insumovalor']))
            lote = record['lote']

            # Determine how much to take from this lot
            if cantidad_restante >= saldo_lote:
                # Take all from this lot
                cantidad_tomar = saldo_lote
                cantidad_restante -= saldo_lote
            else:
                # Take only what's needed
                cantidad_tomar = cantidad_restante
                cantidad_restante = Decimal('0')

            # Create kardex movement (salida)
            kardex_key = self._generate_kardex_key(insumo_id, str(kardex_origen_id))

            insert_query = """
                INSERT INTO kardexes (
                    kardex_id, kardexkey, cliente_id, estado_id,
                    creadopor, movimiento_id, bodega_id, insumo_id,
                    insumovalor, insumocantidad, facturaventa_id, lote,
                    created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, NOW()
                )
                RETURNING id
            """

            await conn.fetchval(
                insert_query,
                kardex_origen_id,  # kardex_id (parent)
                kardex_key,
                cliente_id,
                5,  # estado_id = 5 (Active)
                usuario_id,
                MovimientoTipo.VENTA,  # movimiento_id = 5
                bodega_id,
                insumo_id,
                valor_unitario,
                cantidad_tomar,
                factura_id,
                lote
            )

            # Track deduction detail
            lineas_detalle.append(KardexLineaDetalle(
                kardex_origen_id=kardex_origen_id,
                cantidad_tomada=cantidad_tomar,
                valor_unitario=valor_unitario,
                lote=lote,
                saldo_restante=saldo_lote - cantidad_tomar
            ))

            logger.info(
                "kardex_movement_created",
                insumo_id=insumo_id,
                cantidad=cantidad_tomar,
                lote=lote,
                kardex_origen_id=kardex_origen_id,
                factura_id=factura_id
            )

        return lineas_detalle

    async def _afectar_producto_combo(
        self,
        conn,
        insumo_combo_id: int,
        cantidad_combo: Decimal,
        bodega_id: int,
        cliente_id: int,
        usuario_id: int,
        factura_id: int,
        validar_stock: bool = True
    ) -> List[KardexLineaDetalle]:
        """
        Deduct inventory for a product combo

        A combo consists of multiple component products.
        Each component must be deducted from inventory.

        Args:
            conn: Database connection
            insumo_combo_id: Combo product ID
            cantidad_combo: Quantity of combos sold
            bodega_id: Warehouse ID
            cliente_id: Client ID
            usuario_id: User ID
            factura_id: Invoice ID
            validar_stock: Whether to validate stock

        Returns:
            List of deduction details for all components
        """
        lineas_detalle = []

        # Get combo components
        componentes_query = """
            SELECT insumo_id, cantidad
            FROM insumocombos
            WHERE insumopadre_id = $1
              AND estadoactivo = true
              AND cantidad > 0
        """

        componentes = await conn.fetch(componentes_query, insumo_combo_id)

        if not componentes:
            logger.warning(
                "combo_without_components",
                insumo_combo_id=insumo_combo_id,
                factura_id=factura_id
            )
            return []

        # Deduct each component
        for componente in componentes:
            componente_id = componente['insumo_id']
            cantidad_por_combo = Decimal(str(componente['cantidad']))
            cantidad_total = cantidad_por_combo * cantidad_combo

            # Deduct component inventory
            lineas_componente = await self._afectar_producto_simple(
                conn=conn,
                insumo_id=componente_id,
                cantidad=cantidad_total,
                bodega_id=bodega_id,
                cliente_id=cliente_id,
                usuario_id=usuario_id,
                factura_id=factura_id,
                validar_stock=validar_stock
            )

            lineas_detalle.extend(lineas_componente)

        return lineas_detalle

    async def _get_stock_disponible(
        self,
        conn,
        insumo_id: int,
        bodega_id: int,
        tipoproducto_id: int
    ) -> InventarioDisponible:
        """
        Get available stock for a product

        Args:
            conn: Database connection
            insumo_id: Product ID
            bodega_id: Warehouse ID
            tipoproducto_id: Product type

        Returns:
            Available inventory information
        """
        if tipoproducto_id in [TipoProducto.INSUMO, TipoProducto.PRODUCTO_TERMINADO]:
            # Simple product - sum insumosaldo
            query = """
                SELECT
                    COALESCE(SUM(insumosaldo), 0) as cantidad_total,
                    json_agg(
                        json_build_object(
                            'kardex_id', id,
                            'saldo', insumosaldo,
                            'lote', lote,
                            'valor', insumovalor
                        ) ORDER BY insumosaldo DESC
                    ) FILTER (WHERE insumosaldo > 0) as lotes
                FROM kardexes
                WHERE bodega_id = $1
                  AND estado_id = 5
                  AND insumo_id = $2
                  AND insumosaldo > 0
            """

            result = await conn.fetchrow(query, bodega_id, insumo_id)

            # Handle case when no result is returned
            if not result:
                return InventarioDisponible(
                    insumo_id=insumo_id,
                    bodega_id=bodega_id,
                    cantidad_total=Decimal('0'),
                    lotes=[]
                )

            # Parse JSON string to list if lotes is not None
            lotes_list = []
            if result['lotes']:
                if isinstance(result['lotes'], str):
                    lotes_list = json.loads(result['lotes'])
                else:
                    lotes_list = result['lotes']

            return InventarioDisponible(
                insumo_id=insumo_id,
                bodega_id=bodega_id,
                cantidad_total=Decimal(str(result['cantidad_total'])),
                lotes=lotes_list
            )

        elif tipoproducto_id == TipoProducto.COMBO:
            # Combo - need to check all components
            # Return the limiting component's availability
            componentes_query = """
                SELECT insumo_id, cantidad
                FROM insumocombos
                WHERE insumopadre_id = $1
                  AND estadoactivo = true
                  AND cantidad > 0
            """

            componentes = await conn.fetch(componentes_query, insumo_id)

            if not componentes:
                return InventarioDisponible(
                    insumo_id=insumo_id,
                    bodega_id=bodega_id,
                    cantidad_total=Decimal('0'),
                    lotes=[]
                )

            # Calculate how many combos can be made
            cantidad_combos_posibles = None

            for comp in componentes:
                comp_id = comp['insumo_id']
                cantidad_por_combo = Decimal(str(comp['cantidad']))

                # Get component stock
                stock_query = """
                    SELECT COALESCE(SUM(insumosaldo), 0) as total
                    FROM kardexes
                    WHERE bodega_id = $1
                      AND estado_id = 5
                      AND insumo_id = $2
                      AND insumosaldo > 0
                """
                stock_componente = await conn.fetchval(stock_query, bodega_id, comp_id)
                stock_componente = Decimal(str(stock_componente))

                # Calculate how many combos this component allows
                combos_posibles = stock_componente / cantidad_por_combo if cantidad_por_combo > 0 else Decimal('0')

                # Take the minimum
                if cantidad_combos_posibles is None or combos_posibles < cantidad_combos_posibles:
                    cantidad_combos_posibles = combos_posibles

            return InventarioDisponible(
                insumo_id=insumo_id,
                bodega_id=bodega_id,
                cantidad_total=cantidad_combos_posibles or Decimal('0'),
                lotes=[]
            )

        else:
            # Service or unknown - no inventory
            return InventarioDisponible(
                insumo_id=insumo_id,
                bodega_id=bodega_id,
                cantidad_total=Decimal('0'),
                lotes=[]
            )

    async def crear_movimiento_entrada(
        self,
        movimiento: KardexMovimientoRequest
    ) -> int:
        """
        Create an inventory entry movement (compra, produccion, ajuste entrada, etc.)

        Args:
            movimiento: Movement request data

        Returns:
            Created kardex ID
        """
        async with get_client_connection(self.client_code) as conn:
            # Generate key if not provided
            if not movimiento.kardexkey:
                movimiento.kardexkey = self._generate_kardex_key(
                    movimiento.insumo_id,
                    str(movimiento.movimiento_id)
                )

            # For entry movements, insumosaldo = insumocantidad
            if movimiento.insumosaldo is None:
                movimiento.insumosaldo = movimiento.insumocantidad

            insert_query = """
                INSERT INTO kardexes (
                    kardexkey, cliente_id, bodega_id, insumo_id,
                    movimiento_id, estado_id, insumocantidad, insumovalor,
                    insumosaldo, lote, fecha_vencimiento, creadopor,
                    facturacompra_id, ordenproduccion_id, ajusteinventario_id,
                    notas, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, NOW()
                )
                RETURNING id
            """

            kardex_id = await conn.fetchval(
                insert_query,
                movimiento.kardexkey,
                movimiento.cliente_id,
                movimiento.bodega_id,
                movimiento.insumo_id,
                movimiento.movimiento_id,
                movimiento.estado_id,
                movimiento.insumocantidad,
                movimiento.insumovalor,
                movimiento.insumosaldo,
                movimiento.lote,
                movimiento.fecha_vencimiento,
                movimiento.creadopor,
                movimiento.facturacompra_id,
                movimiento.ordenproduccion_id,
                movimiento.ajusteinventario_id,
                movimiento.notas
            )

            logger.info(
                "kardex_entry_created",
                kardex_id=kardex_id,
                insumo_id=movimiento.insumo_id,
                cantidad=movimiento.insumocantidad,
                movimiento_id=movimiento.movimiento_id
            )

            return kardex_id

    async def obtener_saldo_producto(
        self,
        insumo_id: int,
        bodega_id: int
    ) -> Decimal:
        """
        Get current stock balance for a product in a warehouse

        Args:
            insumo_id: Product ID
            bodega_id: Warehouse ID

        Returns:
            Total available quantity
        """
        async with get_client_connection(self.client_code) as conn:
            query = """
                SELECT COALESCE(SUM(insumosaldo), 0) as saldo_total
                FROM kardexes
                WHERE bodega_id = $1
                  AND insumo_id = $2
                  AND estado_id = 5
                  AND insumosaldo > 0
            """

            saldo = await conn.fetchval(query, bodega_id, insumo_id)
            return Decimal(str(saldo))

    async def obtener_movimientos_producto(
        self,
        insumo_id: int,
        bodega_id: Optional[int] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get recent movements for a product

        Args:
            insumo_id: Product ID
            bodega_id: Optional warehouse filter
            limit: Maximum number of records

        Returns:
            List of movement records
        """
        async with get_client_connection(self.client_code) as conn:
            if bodega_id:
                query = """
                    SELECT
                        k.*,
                        i.codigointerno,
                        i.nombre as producto_nombre,
                        b.nombre as bodega_nombre,
                        m.nombre as movimiento_nombre,
                        u.name as usuario_nombre
                    FROM kardexes k
                    LEFT JOIN insumos i ON i.id = k.insumo_id
                    LEFT JOIN bodegas b ON b.id = k.bodega_id
                    LEFT JOIN movimientos m ON m.id = k.movimiento_id
                    LEFT JOIN users u ON u.id = k.creadopor
                    WHERE k.insumo_id = $1 AND k.bodega_id = $2
                    ORDER BY k.created_at DESC
                    LIMIT $3
                """
                records = await conn.fetch(query, insumo_id, bodega_id, limit)
            else:
                query = """
                    SELECT
                        k.*,
                        i.codigointerno,
                        i.nombre as producto_nombre,
                        b.nombre as bodega_nombre,
                        m.nombre as movimiento_nombre,
                        u.name as usuario_nombre
                    FROM kardexes k
                    LEFT JOIN insumos i ON i.id = k.insumo_id
                    LEFT JOIN bodegas b ON b.id = k.bodega_id
                    LEFT JOIN movimientos m ON m.id = k.movimiento_id
                    LEFT JOIN users u ON u.id = k.creadopor
                    WHERE k.insumo_id = $1
                    ORDER BY k.created_at DESC
                    LIMIT $2
                """
                records = await conn.fetch(query, insumo_id, limit)

            return [dict(r) for r in records]