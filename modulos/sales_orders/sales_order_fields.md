# Campos de Sales Order (Orden de Pedido)

## ⚠️ IMPORTANTE
**Sales Order = Orden de Pedido = Documento de VENTA**
- `proveedor_id` = Cliente COMPRADOR (quien nos compra)
- `cliente_id` = Nuestra empresa VENDEDORA

## 📋 Campos del Encabezado (SalesOrderRequest)

### Campos Obligatorios

| Campo | Tipo | Descripción | Ejemplo |
|-------|------|-------------|---------|
| `cliente_id` | int | ID de nuestra empresa (vendedor) | `1005` |
| `proveedor_id` | int | ID del cliente comprador en tabla `proveedors` | `1` |
| `tipo` | int | Tipo de orden: **1=directa**, 2=cotización, 3=comanda | `1` |
| `tipodocumento_id` | int | Tipo de documento (catálogo 197) | `1` |
| `vencefecha` | date | Fecha de vigencia/vencimiento | `"2025-12-31"` |
| `moneda_id` | int | Moneda: 1=COP, 2=USD, etc | `1` |
| `tipoventa_id` | int | Tipo: 0=Nacional, 1=Extranjera | `0` |
| `detalles` | array | Array de productos (mínimo 1) | `[...]` |

### Campos Opcionales

| Campo | Tipo | Descripción | Ejemplo |
|-------|------|-------------|---------|
| `sede_id` | int | Centro de operaciones/sucursal | `1` |
| `formapago_id` | int | Forma de pago (catálogo) | `10` |
| `plazodias` | int | Días de plazo para pago | `30` |
| `modalidadpago_id` | int | Modalidad: contado/crédito | `1` |
| `metodopago_id` | int | Método: efectivo/tarjeta/etc | `1` |
| `trm` | decimal | Tasa de cambio (si moneda extranjera) | `4000.00` |
| `nota` | string | Observaciones generales | `"Orden urgente"` |
| `referenciatransaccion` | string | Referencia de OC del cliente | `"OC-2025-001"` |
| `fechareferenciatransaccion` | date | Fecha de OC del cliente | `"2025-12-01"` |
| `crmcontacto_id` | int | Contacto del CRM | `5` |
| `external_reference` | string | Referencia externa del sistema | `"API-001"` |

### Campos Calculados Automáticamente

Estos campos se calculan automáticamente, **NO** es necesario enviarlos:

- `valorinicial` - Suma de valores iniciales
- `valordescuento` - Suma de descuentos
- `valoriva` - Suma de IVA
- `valorfinal` - Total de la orden
- `valorporpagar` - Saldo pendiente (= valorfinal)

---

## 📦 Campos de Detalle (SalesOrderDetail)

### Campos Obligatorios

| Campo | Tipo | Descripción | Ejemplo |
|-------|------|-------------|---------|
| `insumo_id` | int | ID del producto en tabla `insumos` | `1` |
| `cantidad` | int | Cantidad a vender | `10` |
| `indice` | int | Orden del item en la lista | `1` |

### Campos Opcionales

| Campo | Tipo | Descripción | Default |
|-------|------|-------------|---------|
| `valorunidad` | decimal | Precio unitario | Se toma del producto |
| `tasadescuento` | decimal | % de descuento (0-100) | `0` |
| `tasaimpuesto` | decimal | % de IVA | Se toma del producto |
| `nota` | string | Observaciones del item | - |
| `fechaentrega` | date | Fecha de entrega específica | - |
| `diasentrega` | int | Días estimados de entrega | `0` |
| `crmcontacto_id` | int | Destinatario del item | - |

### Campos Calculados Automáticamente

Estos se calculan con base en los datos del producto:

- `valoriva` - Valor del IVA
- `valordescuento` - Valor del descuento
- `valortotal` - Total del item
- `descuentounidad` - Descuento por unidad
- `impuestounidad` - IVA por unidad

---

## 🔢 Fórmulas de Cálculo

### Por Detalle:
```
valorbruto = cantidad * valorunidad
valordescuento = valorbruto * (tasadescuento / 100)
valorsubtotal = valorbruto - valordescuento
valoriva = valorsubtotal * (tasaimpuesto / 100)
valortotal = valorsubtotal + valoriva
```

### Totales de Orden:
```
valorinicial = SUM(valorbruto de cada detalle)
valordescuento = SUM(valordescuento de cada detalle)
valoriva = SUM(valoriva de cada detalle)
valorfinal = SUM(valortotal de cada detalle)
```

---

## 📊 Datos Obtenidos de la Base de Datos

Basado en la consulta real al cliente ID 3:

### Información del Cliente
- **Nombre:** Esuite Local dev
- **Código:** esuite_desarrollo_local
- **Base de datos:** esuite_desarrollo

### Ejemplo Real Encontrado
- **Orden ID:** 21
- **Cliente Comprador:** BRAYAN GIRALDO
- **Producto:** MOCHILA WAYU 1 HEBRA DISENO
- **Precio unitario:** $114,117.65
- **IVA:** 19%

### Datos Mínimos Necesarios
```json
{
  "cliente_id": 1005,        // Empresa vendedora
  "proveedor_id": 1,         // Cliente comprador
  "tipo": 1,                 // Orden directa
  "tipodocumento_id": 1,     // Tipo de documento
  "vencefecha": "2025-12-31",// Fecha de vigencia
  "moneda_id": 1,            // COP
  "tipoventa_id": 0,         // Nacional
  "detalles": [
    {
      "insumo_id": 1,        // ID del producto
      "cantidad": 1,         // Cantidad a vender
      "indice": 1            // Orden del item
    }
  ]
}
```

---

## 🧪 Endpoints Disponibles

### 1. POST `/api/v1/sales-orders/validate`
Valida la orden sin guardarla.

```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/validate \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_MINIMAL_EXAMPLE.json
```

### 2. POST `/api/v1/sales-orders/single`
Crea y guarda una orden individual.

```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/single \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_EXAMPLE.json
```

### 3. POST `/api/v1/sales-orders/batch`
Procesa un lote de órdenes.

```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/batch \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_BATCH_EXAMPLE.json
```

---

## ✅ Validaciones Realizadas

1. ✓ Cliente vendedor (`cliente_id`) existe
2. ✓ Cliente comprador (`proveedor_id`) existe y está activo
3. ✓ Sede existe y está activa (si se proporciona)
4. ✓ Todos los productos existen y están activos
5. ✓ Forma de pago válida (si se proporciona)
6. ✓ Modalidad de pago válida (si se proporciona)
7. ✓ Tipo de orden es válido (1, 2 o 3)
8. ✓ Al menos un detalle en la orden
9. ✓ Fecha de vencimiento no es en el pasado

---

## 🔐 Autenticación

Todos los endpoints requieren:
- **JWT Token** en header `Authorization: Bearer {token}`
- **API Key** en header `X-API-Key: {key}`

Para obtener el JWT:
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin@example.com","password":"admin123"}'
```