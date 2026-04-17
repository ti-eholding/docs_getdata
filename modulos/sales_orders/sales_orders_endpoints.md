# Documentación de Endpoints - Módulo Sales Orders (Órdenes de Pedido)

## Índice
- [Endpoints Disponibles](#endpoints-disponibles)
- [Estructura de Datos](#estructura-de-datos)
- [Campos y Validaciones](#campos-y-validaciones)
- [Ejemplos Completos](#ejemplos-completos)
- [Autenticación](#autenticación)

---

## Endpoints Disponibles

### 1. `/api/v1/sales-orders/validate`
**Método:** `POST`
**Descripción:** Valida los datos de una orden de pedido sin guardarla en la base de datos.
**Autenticación:** Requiere JWT Token + API Key

**Respuesta:**
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": []
  }
}
```

---

### 2. `/api/v1/sales-orders/single`
**Método:** `POST`
**Descripción:** Procesa y guarda una orden de pedido individual en la base de datos ESuite.
**Autenticación:** Requiere JWT Token + API Key

**Características:**
- Valida y guarda la orden en la tabla `ordenpedidos`
- Crea automáticamente el proveedor/cliente si no existe
- Calcula automáticamente precios e impuestos desde el catálogo de productos
- Genera un identificador único (MD5) para la orden
- Registra auditoría completa del proceso

**Respuesta:**
```json
{
  "success": true,
  "message": "Sales order processed successfully",
  "data": {
    "external_id": 1001,
    "success": true,
    "esuite_invoice_id": 12345,
    "errors": null,
    "warnings": null,
    "processing_time_ms": 150
  }
}
```

---

### 3. `/api/v1/sales-orders/batch`
**Método:** `POST`
**Descripción:** Procesa múltiples órdenes de pedido en un solo request (máximo 50 órdenes).
**Autenticación:** Requiere JWT Token + API Key

**Características:**
- Procesamiento por lotes de hasta 50 órdenes
- Opción de solo validar sin guardar (`validate_only`)
- Opción de continuar procesando si hay errores (`continue_on_error`)
- Seguimiento de lote en base de datos maestra
- Reporte detallado de resultados individuales

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch processed: 2 successful, 0 failed",
  "data": {
    "batch_id": "BATCH-SALES-2025-001",
    "total_invoices": 2,
    "successful_invoices": 2,
    "failed_invoices": 0,
    "processing_time_ms": 300,
    "invoice_results": [
      {
        "external_id": 1001,
        "success": true,
        "esuite_invoice_id": 12345,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 150
      }
    ],
    "warnings": null
  }
}
```

---

## Estructura de Datos

### Endpoint: `/validate`

```json
{
  "order": { ... },
  "validate_customer": true,
  "validate_products": true,
  "validate_calculations": true
}
```

**Campos de configuración de validación:**
| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `order` | `object` | ✅ Sí | - | Objeto de orden a validar |
| `validate_customer` | `boolean` | ❌ No | `true` | Validar que el cliente existe en ESuite |
| `validate_products` | `boolean` | ❌ No | `true` | Validar que los productos existen |
| `validate_calculations` | `boolean` | ❌ No | `true` | Validar cálculos de montos |

---

### Endpoint: `/single`

```json
{
  "cliente_id": 1005,
  "proveedor": { ... },
  "tipo": 1,
  "vencefecha": "2025-12-31",
  "detalles": [ ... ]
}
```

El payload es directamente el objeto de orden completo (ver estructura detallada abajo).

---

### Endpoint: `/batch`

```json
{
  "batch_id": "BATCH-SALES-2025-001",
  "client_reference": "REF-EXTERNA-001",
  "orders": [ ... ],
  "validate_only": false,
  "continue_on_error": true
}
```

**Campos del batch:**
| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `batch_id` | `string` | ✅ Sí | - | Identificador único del lote |
| `client_reference` | `string` | ❌ No | `null` | Referencia del cliente para el lote |
| `orders` | `array` | ✅ Sí | - | Array de órdenes (mín: 1, máx: 50) |
| `validate_only` | `boolean` | ❌ No | `false` | Si es `true`, solo valida sin guardar |
| `continue_on_error` | `boolean` | ❌ No | `true` | Continuar procesando si una orden falla |

---

## Campos y Validaciones

### ⚠️ IMPORTANTE: Terminología de Sales Orders
**Sales Order = Orden de Pedido = Documento de VENTA**
- `proveedor` = Cliente COMPRADOR (quien nos compra) - Se registra en tabla `proveedors`
- `cliente_id` = Nuestra empresa VENDEDORA (nosotros)

---

### Objeto de Orden de Pedido (SalesOrderRequest)

#### 1. Información Básica de la Orden

| Campo | Tipo | Obligatorio | Default | Formato | Validaciones |
|-------|------|-------------|---------|---------|--------------|
| `cliente_id` | `integer` | ✅ Sí | - | Número entero | Debe existir en tabla `clientes` y estar activo |
| `sede_id` | `integer` | ✅ Sí | - | Número entero | Debe existir en tabla `sedes` y estar activa |
| `tipo` | `integer` | ✅ Sí | `1` | `1`, `2` o `3` | **1=Venta directa**, 2=Desde cotización, 3=Desde comanda |
| `tipodocumento_id` | `integer` | ✅ Sí | `1` | Número entero | ID del tipo de documento (catálogo 197) |
| `vencefecha` | `date` | ✅ Sí | - | `YYYY-MM-DD` | No puede ser una fecha pasada |
| `moneda_id` | `integer` | ✅ Sí | `1` | Número entero | 1=COP, 2=USD, etc. |
| `tipoventa_id` | `integer` | ✅ Sí | `0` | `0` o `1` | **0=Nacional**, 1=Exportación |

**Ejemplo:**
```json
{
  "cliente_id": 1005,
  "sede_id": 1,
  "tipo": 1,
  "tipodocumento_id": 1,
  "vencefecha": "2025-12-31",
  "moneda_id": 1,
  "tipoventa_id": 0
}
```

---

#### 2. Información del Cliente Comprador (Proveedor)

**⚠️ IMPORTANTE:** El campo `proveedor` es **OBLIGATORIO** y debe ser un objeto completo con los datos del cliente comprador.

**Comportamiento:**
- Si el cliente **NO existe** en la base de datos (basado en `identificacion`), se **creará automáticamente**
- Si el cliente **YA existe** (mismo `identificacion`), se **utilizará el registro existente**

**Estructura requerida:**
```json
{
  "proveedor": {
    "nombre": "NOMBRE DEL CLIENTE",
    "identificacion": "123456789",
    "tipodocumento_id": 1,
    "vinculocomercial_id": 3,
    "telefonocelular": "3001234567",
    "contactoemail": "cliente@example.com",
    "pais_id": 1
  }
}
```

##### Campos del Proveedor (ProveedorRequest)

**Campos Obligatorios:**
| Campo | Tipo | Obligatorio | Descripción | Validaciones |
|-------|------|-------------|-------------|--------------|
| `nombre` | `string` | ✅ Sí | Nombre o razón social | Se convierte a MAYÚSCULAS automáticamente |
| `identificacion` | `string` | ✅ Sí | NIT, CC, CE, Pasaporte | Máx 16 caracteres |
| `tipodocumento_id` | `integer` | ✅ Sí | Tipo de documento | 1=CC, 6=NIT, 2=CE, 4=Pasaporte |
| `vinculocomercial_id` | `integer` | ✅ Sí | Tipo de relación | **3=Cliente**, 1=Proveedor, 5=Ambos |
| `telefonocelular` | `string` | ✅ Sí | Teléfono móvil | - |
| `contactoemail` | `string` | ✅ Sí | Email de contacto | Formato válido de email |
| `pais_id` | `integer` | ✅ Sí | ID del país | Debe existir en tabla `paises` |

**Campos Opcionales:**
| Campo | Tipo | Descripción | Ejemplo |
|-------|------|-------------|---------|
| `id` | `integer` | ID en ESuite si ya existe | `1` |
| `digitoverificacion` | `integer` | Dígito de verificación del NIT | `5` |
| `naturaleza_id` | `integer` | Natural/Jurídica (catálogo 118) | `1` |
| `sectorempresa_id` | `integer` | Sector empresarial (catálogo 117) | `2` |
| `regimenempresa_id` | `integer` | Régimen fiscal (catálogo 119) | `1` |
| `ciudad_id` | `integer` | ID de la ciudad | `1` |
| `direccion` | `string` | Dirección física | Máx 120 caracteres |
| `telefonofijo` | `string` | Teléfono fijo | - |
| `representantenombre` | `string` | Nombre del representante legal | - |
| `representanteid` | `string` | Identificación del representante | - |
| `representantecelular` | `string` | Celular del representante | - |
| `contactonombre` | `string` | Nombre del contacto comercial | - |
| `contactofijo` | `string` | Teléfono del contacto | - |
| `contribuyente` | `integer` | 1=Gran contribuyente, 0=No | `0` |
| `autoretenedor` | `integer` | 1=Autoretenedor, 0=No | `0` |
| `responsableiva` | `integer` | 1=Responsable IVA, 0=No | `1` |
| `responsableica` | `integer` | 1=Responsable ICA, 0=No | `0` |
| `diascredito` | `integer` | Días de crédito por defecto | `30` |
| `descripcion` | `string` | Observaciones | - |

---

#### 3. Configuración de Pago y Venta (Opcional)

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `formapago_id` | `integer` | ❌ No | `null` | ID de forma de pago (catálogo 111) |
| `plazodias` | `integer` | ❌ No | `0` | Días de plazo para pago |
| `modalidadpago_id` | `integer` | ❌ No | `null` | ID de modalidad de pago (catálogo 161) |
| `metodopago_id` | `integer` | ❌ No | `null` | ID de método de pago |
| `trm` | `decimal` | ❌ No | `null` | Tasa de cambio (si moneda extranjera) |

**Ejemplo:**
```json
{
  "formapago_id": 10,
  "plazodias": 30,
  "modalidadpago_id": 1,
  "metodopago_id": 1,
  "trm": 4000.00
}
```

---

#### 4. Totales de la Orden (Calculados Automáticamente)

⚠️ **IMPORTANTE:** Estos campos se calculan automáticamente basándose en los detalles de la orden. **NO es necesario enviarlos** en el request, pero si se envían serán recalculados.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `valorinicial` | `decimal` | Valor inicial antes de descuentos |
| `valordescuento` | `decimal` | Total de descuentos aplicados |
| `valoriva` | `decimal` | Total de IVA/impuestos |
| `valorfinal` | `decimal` | Valor final de la orden |
| `valorporpagar` | `decimal` | Saldo pendiente (= valorfinal inicialmente) |
| `valorabonado` | `decimal` | Valor abonado (default: 0) |

**Fórmula automática:**
```
valorinicial = SUM(cantidad * valorunidad) de todos los detalles
valordescuento = SUM(valordescuento) de todos los detalles
valoriva = SUM(valorimpuesto) de todos los detalles
valorfinal = valorinicial - valordescuento + valoriva
valorporpagar = valorfinal
```

---

#### 5. Metadatos y Referencias (Opcional)

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `nota` | `string` | ❌ No | `null` | Observaciones generales de la orden |
| `referenciatransaccion` | `string` | ❌ No | `null` | Referencia de OC del cliente (máx 32 caracteres) |
| `fechareferenciatransaccion` | `date` | ❌ No | `null` | Fecha de la OC del cliente |
| `crmcontacto_id` | `integer` | ❌ No | `null` | ID del contacto en CRM |
| `clienteserialfactura_id` | `integer` | ❌ No | `null` | ID de serie de facturación |
| `consecutivo` | `integer` | ❌ No | `null` | Número consecutivo de la orden |
| `external_reference` | `string` | ❌ No | `null` | Referencia externa del sistema origen |

**Ejemplo:**
```json
{
  "nota": "Orden urgente - Cliente preferencial",
  "referenciatransaccion": "OC-CLIENTE-2025-001",
  "fechareferenciatransaccion": "2025-12-01",
  "crmcontacto_id": 5,
  "external_reference": "API-SALES-ORDER-001"
}
```

---

#### 6. Detalles de la Orden (Items/Productos)

**Campo:** `detalles` (Array de objetos)
**Obligatorio:** ✅ Sí
**Mínimo:** 1 item

##### Estructura de cada item (SalesOrderDetail):

**Campos Obligatorios:**
| Campo | Tipo | Obligatorio | Default | Descripción | Validaciones |
|-------|------|-------------|---------|-------------|--------------|
| `insumo_id` | `integer` | ✅ Sí | - | ID del producto/servicio en ESuite | Debe existir en tabla `insumos` |
| `cantidad` | `integer` | ✅ Sí | - | Cantidad a vender | Debe ser > 0 |
| `indice` | `integer` | ✅ Sí | `1` | Orden del item en la lista | >= 1 |

**Campos Opcionales (Auto-calculados desde el producto si no se proporcionan):**
| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `valorunidad` | `decimal` | ❌ No | Auto | Precio unitario (se toma del catálogo de productos) |
| `tasadescuento` | `decimal` | ❌ No | `0` | Porcentaje de descuento (0-100) |
| `tasaimpuesto` | `decimal` | ❌ No | Auto | Porcentaje de IVA (se toma del producto) |
| `nota` | `string` | ❌ No | `null` | Observaciones del item |
| `fechaentrega` | `date` | ❌ No | `null` | Fecha de entrega específica |
| `diasentrega` | `integer` | ❌ No | `0` | Días estimados de entrega |
| `crmcontacto_id` | `integer` | ❌ No | `null` | Destinatario específico del item |
| `ordencompraprov_id` | `integer` | ❌ No | `null` | Referencia a orden de compra a proveedor |
| `subcuenta_impuesto` | `string` | ❌ No | `null` | Subcuenta contable de impuesto (máx 10 caracteres) |

**Campos Calculados Automáticamente:**
Estos campos se calculan automáticamente por el sistema, **NO enviarlos** en el request:
- `valordescuento` - Valor del descuento
- `descuentounidad` - Descuento por unidad
- `valorimpuesto` - Valor del impuesto/IVA
- `impuestounidad` - IVA por unidad
- `valortotal` - Total del item

**Fórmulas de cálculo:**
```
descuentounidad = valorunidad * (tasadescuento / 100)
valordescuento = descuentounidad * cantidad
valor_despues_descuento = valorunidad - descuentounidad
total_antes_impuestos = valor_despues_descuento * cantidad
valorimpuesto = total_antes_impuestos * (tasaimpuesto / 100)
impuestounidad = valor_despues_descuento * (tasaimpuesto / 100)
valortotal = total_antes_impuestos + valorimpuesto
```

**Ejemplo mínimo (precios e impuestos se obtienen del producto):**
```json
{
  "detalles": [
    {
      "insumo_id": 1,
      "cantidad": 5,
      "indice": 1
    }
  ]
}
```

**Ejemplo completo (con precios personalizados y descuento):**
```json
{
  "detalles": [
    {
      "insumo_id": 1,
      "cantidad": 10,
      "valorunidad": 100000,
      "tasadescuento": 10,
      "tasaimpuesto": 19,
      "nota": "Producto con descuento especial",
      "fechaentrega": "2025-12-15",
      "diasentrega": 10,
      "indice": 1
    },
    {
      "insumo_id": 2,
      "cantidad": 5,
      "valorunidad": 50000,
      "tasadescuento": 0,
      "tasaimpuesto": 19,
      "indice": 2
    }
  ]
}
```

---

## Ejemplos Completos

### Ejemplo 1: Orden Mínima (`/single`)

**Descripción:** Orden con los campos mínimos requeridos. Los precios e impuestos se obtienen automáticamente del catálogo de productos.

```json
{
  "cliente_id": 1005,
  "proveedor": {
    "nombre": "COMERCIALIZADORA EJEMPLO S.A.S",
    "identificacion": "901234567",
    "digitoverificacion": 8,
    "tipodocumento_id": 6,
    "telefonocelular": "3001234567",
    "contactoemail": "ventas@ejemplo.com",
    "pais_id": 1,
    "ciudad_id": 76001,
    "direccion": "Calle 123 #45-67, Bogotá",
    "naturaleza_id": 2
  },
  "tipo": 1,
  "tipodocumento_id": 1,
  "vencefecha": "2025-12-31",
  "moneda_id": 1,
  "tipoventa_id": 0,
  "nota": "Orden mínima de prueba",
  "external_reference": "MIN-TEST-001",
  "detalles": [
    {
      "insumo_id": 1,
      "cantidad": 1,
      "indice": 1
    }
  ]
}
```

---

### Ejemplo 2: Orden Completa con Proveedor Nuevo (`/single`)

**Descripción:** Orden completa que incluye la creación automática de un nuevo cliente comprador.

```json
{
  "cliente_id": 1005,
  "proveedor": {
    "nombre": "COMERCIALIZADORA EJEMPLO S.A.S",
    "identificacion": "901234567",
    "digitoverificacion": 8,
    "tipodocumento_id": 6,
    "vinculocomercial_id": 3,
    "telefonocelular": "3001234567",
    "telefonofijo": "6012345678",
    "contactoemail": "ventas@ejemplo.com",
    "pais_id": 1,
    "ciudad_id": 76001,
    "direccion": "Calle 123 #45-67, Bogotá",
    "naturaleza_id": 2,
    "sectorempresa_id": 1,
    "regimenempresa_id": 2,
    "responsableiva": 1,
    "autoretenedor": 0,
    "contribuyente": 0,
    "diascredito": 30,
    "descripcion": "Cliente corporativo - Sector retail"
  },
  "sede_id": 1,
  "tipo": 1,
  "tipodocumento_id": 1,
  "vencefecha": "2026-01-31",
  "formapago_id": 10,
  "plazodias": 30,
  "modalidadpago_id": 2,
  "metodopago_id": 2,
  "moneda_id": 1,
  "trm": null,
  "tipoventa_id": 0,
  "nota": "Orden de pedido mensual - Diciembre 2025",
  "referenciatransaccion": "OC-CLIENTE-2025-12-001",
  "fechareferenciatransaccion": "2025-12-01",
  "crmcontacto_id": 5,
  "external_reference": "SALES-ORDER-API-DIC-001",
  "detalles": [
    {
      "insumo_id": 1,
      "cantidad": 20,
      "valorunidad": 114117.65,
      "tasadescuento": 10,
      "tasaimpuesto": 19,
      "nota": "Producto principal con descuento por volumen",
      "fechaentrega": "2025-12-20",
      "diasentrega": 15,
      "indice": 1
    },
    {
      "insumo_id": 2,
      "cantidad": 10,
      "valorunidad": 85000,
      "tasadescuento": 5,
      "tasaimpuesto": 19,
      "nota": "Producto complementario",
      "fechaentrega": "2025-12-20",
      "diasentrega": 15,
      "indice": 2
    }
  ]
}
```

---

### Ejemplo 3: Validación de Orden (`/validate`)

**Descripción:** Validar una orden antes de enviarla para procesamiento.

```json
{
  "order": {
    "cliente_id": 1005,
    "proveedor_id": 1,
    "tipo": 1,
    "tipodocumento_id": 1,
    "vencefecha": "2025-12-31",
    "moneda_id": 1,
    "tipoventa_id": 0,
    "detalles": [
      {
        "insumo_id": 1,
        "cantidad": 5,
        "indice": 1
      }
    ]
  },
  "validate_customer": true,
  "validate_products": true,
  "validate_calculations": true
}
```

---

### Ejemplo 4: Lote de Órdenes (`/batch`)

**Descripción:** Procesamiento por lotes de múltiples órdenes (máximo 50 por request).

```json
{
  "batch_id": "BATCH-SALES-2025-12-02-001",
  "client_reference": "Lote de órdenes mensuales diciembre",
  "validate_only": false,
  "continue_on_error": true,
  "orders": [
    {
      "cliente_id": 1005,
      "proveedor_id": 1,
      "sede_id": 1,
      "tipo": 1,
      "tipodocumento_id": 1,
      "vencefecha": "2025-12-31",
      "moneda_id": 1,
      "tipoventa_id": 0,
      "nota": "Primera orden del lote",
      "external_reference": "BATCH-ORDER-001",
      "detalles": [
        {
          "insumo_id": 1,
          "cantidad": 2,
          "tasadescuento": 0,
          "indice": 1
        }
      ]
    },
    {
      "cliente_id": 1005,
      "proveedor_id": 1,
      "sede_id": 1,
      "tipo": 1,
      "tipodocumento_id": 1,
      "vencefecha": "2025-12-31",
      "moneda_id": 1,
      "tipoventa_id": 0,
      "nota": "Segunda orden del lote",
      "external_reference": "BATCH-ORDER-002",
      "detalles": [
        {
          "insumo_id": 1,
          "cantidad": 1,
          "tasadescuento": 5,
          "indice": 1
        }
      ]
    },
    {
      "cliente_id": 1005,
      "proveedor_id": 2,
      "tipo": 1,
      "tipodocumento_id": 1,
      "vencefecha": "2026-01-15",
      "moneda_id": 1,
      "tipoventa_id": 0,
      "nota": "Tercera orden - cliente diferente",
      "external_reference": "BATCH-ORDER-003",
      "detalles": [
        {
          "insumo_id": 3,
          "cantidad": 15,
          "valorunidad": 75000,
          "tasadescuento": 8,
          "tasaimpuesto": 19,
          "indice": 1
        }
      ]
    }
  ]
}
```

**Respuesta del Batch:**
```json
{
  "success": true,
  "message": "Batch processed: 3 successful, 0 failed",
  "data": {
    "batch_id": "BATCH-SALES-2025-12-02-001",
    "total_invoices": 3,
    "successful_invoices": 3,
    "failed_invoices": 0,
    "processing_time_ms": 450,
    "invoice_results": [
      {
        "external_id": 1,
        "success": true,
        "esuite_invoice_id": 101,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 140
      },
      {
        "external_id": 2,
        "success": true,
        "esuite_invoice_id": 102,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 145
      },
      {
        "external_id": 3,
        "success": true,
        "esuite_invoice_id": 103,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 165
      }
    ],
    "warnings": null
  }
}
```

---

## Validaciones Automáticas

El sistema realiza las siguientes validaciones automáticamente:

### 1. Validaciones de Estructura
- ✅ `tipo` debe ser 1 (venta directa), 2 (desde cotización) o 3 (desde comanda)
- ✅ `detalles` debe tener al menos 1 item
- ✅ Cada detalle debe tener `insumo_id`, `cantidad` e `indice`
- ✅ `cantidad` debe ser mayor a 0

### 2. Validaciones de Fecha
- ✅ `vencefecha` no puede ser una fecha pasada

### 3. Validaciones de Referencias (si está habilitado)
- ✅ `cliente_id` (vendedor) debe existir en la base de datos y estar activo
- ✅ `sede_id` debe existir en la base de datos y estar activa
- ✅ `proveedor` objeto completo debe ser proporcionado (se crea automáticamente si no existe)
- ✅ Todos los `insumo_id` deben existir en la base de datos y estar activos
- ✅ `formapago_id` debe ser válido en catálogo 111 (si se proporciona)
- ✅ `modalidadpago_id` debe ser válido en catálogo 161 (si se proporciona)

### 4. Validaciones de Rango
- ✅ Todos los valores monetarios >= 0
- ✅ Porcentajes entre 0 y 100
- ✅ Máximo 50 órdenes por lote en `/batch`

### 5. Validaciones de Datos del Proveedor
- ✅ `nombre` no puede estar vacío
- ✅ `identificacion` no puede estar vacía (máx 16 caracteres)
- ✅ `contactoemail` debe tener formato válido de email
- ✅ `tipodocumento_id` debe ser válido (1=CC, 2=CE, 4=Pasaporte, 6=NIT)
- ✅ `vinculocomercial_id` debe ser 1 (Proveedor), 3 (Cliente) o 5 (Ambos)
- ✅ `pais_id` debe existir en la base de datos

---

## Códigos de Error Comunes

| Código | Descripción | Solución |
|--------|-------------|----------|
| `INVALID_ORDER_TYPE` | El tipo de orden no es válido | Usar `tipo: 1` (venta directa) |
| `SELLER_NOT_FOUND` | El cliente vendedor no existe | Verificar que el `cliente_id` existe en ESuite |
| `SEDE_NOT_FOUND` | La sede no existe | Verificar que el `sede_id` existe y está activa |
| `PRODUCT_NOT_FOUND` | Producto no encontrado | Verificar que el `insumo_id` existe en ESuite |
| `PAYMENT_FORM_NOT_FOUND` | Forma de pago inválida | Verificar el `formapago_id` en catálogo 111 |
| `PAYMENT_MODALITY_NOT_FOUND` | Modalidad de pago inválida | Verificar el `modalidadpago_id` en catálogo 161 |
| `PROVIDER_NOT_FOUND` | Cliente comprador no encontrado | Proporcionar `proveedor_id` válido o datos completos en `proveedor` |
| `EMPTY_DETAILS` | La orden no tiene items | Agregar al menos un item en `detalles` |
| `INVALID_DATE` | Fecha de vencimiento inválida | La fecha debe ser futura (no puede ser en el pasado) |
| `PROCESSING_ERROR` | Error de procesamiento | Revisar logs del sistema para más detalles |
| `VALIDATION_ERROR` | Error de validación | Revisar el campo específico mencionado en el error |

---

## Formatos de Fecha

| Campo | Formato | Ejemplo |
|-------|---------|---------|
| `vencefecha` | `YYYY-MM-DD` | `"2025-12-31"` |
| `fechareferenciatransaccion` | `YYYY-MM-DD` | `"2025-12-01"` |
| `fechaentrega` | `YYYY-MM-DD` | `"2025-12-20"` |

---

## Flujo de Procesamiento

### Flujo Completo de una Orden (`/single`)

1. **Validación Inicial**
   - Validar estructura del request
   - Validar campos obligatorios
   - Validar tipos de datos

2. **Validación de Referencias**
   - Verificar que el vendedor (`cliente_id`) existe
   - Verificar que la sede (`sede_id`) existe y está activa
   - Verificar que todos los productos existen

3. **Gestión del Cliente Comprador**
   - Si se proporciona `proveedor_id`: buscar en base de datos
   - Si se proporciona objeto `proveedor`: crear o actualizar
   - Generar clave MD5 única para el proveedor

4. **Cálculo de Precios e Impuestos**
   - Para cada detalle:
     - Obtener precio unitario del producto (si no se proporciona)
     - Obtener tasa de impuesto del producto (si no se proporciona)
     - Calcular descuento: `descuentounidad = valorunidad * (tasadescuento / 100)`
     - Calcular valor después de descuento
     - Calcular impuesto sobre el valor después de descuento
     - Calcular total del item

5. **Cálculo de Totales de la Orden**
   - Sumar `valorinicial` de todos los detalles
   - Sumar `valordescuento` de todos los detalles
   - Sumar `valorimpuesto` de todos los detalles
   - Calcular `valorfinal`
   - Establecer `valorporpagar = valorfinal`

6. **Inserción en Base de Datos** (Transacción)
   - Insertar en tabla `ordenpedidos` (encabezado)
   - Insertar en tabla `ordenpedidodetalles` (items)
   - Actualizar totales en encabezado
   - Confirmar transacción

7. **Auditoría y Registro**
   - Registrar recepción de la orden
   - Registrar procesamiento exitoso
   - Registrar uso de API
   - Generar respuesta

---

## Autenticación

### Headers Requeridos

Todos los endpoints requieren dos headers de autenticación:

```http
Authorization: Bearer {JWT_TOKEN}
X-API-Key: {API_KEY}
```

### Obtener Token JWT

**Endpoint:** `POST /api/v1/auth/login`

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin@example.com",
    "password": "admin123"
  }'
```

**Response:**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer"
  }
}
```

### Ejemplo Completo con Autenticación

```bash
# 1. Obtener token JWT
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin@example.com","password":"admin123"}' \
  | jq -r '.data.access_token')

# 2. Crear orden de pedido
curl -X POST http://localhost:8000/api/v1/sales-orders/single \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key-here" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_EXAMPLE.json
```

---

## Rate Limiting

- Los límites de tasa se configuran por cliente en la base de datos maestra
- Cada request consume 1 unidad del límite
- El sistema retorna error `429 Too Many Requests` si se excede el límite
- Los límites se resetean según la configuración del cliente

---

## Notas Importantes

1. **Creación Automática de Clientes:**
   - Si proporcionas el objeto `proveedor` completo, el sistema creará automáticamente el cliente comprador si no existe
   - Si el cliente ya existe (mismo `identificacion`), se usará el existente

2. **Cálculo Automático de Precios:**
   - Si no proporcionas `valorunidad` en los detalles, se tomará del catálogo de productos
   - Si no proporcionas `tasaimpuesto`, se tomará de la configuración de impuestos del producto

3. **Estados de la Orden:**
   - Al crear una orden, se establece automáticamente `estado_id = 3` (Pendiente)
   - El estado puede cambiar posteriormente según el flujo de negocio en ESuite

4. **Identificadores Únicos:**
   - Cada orden recibe un identificador único MD5 (`cotizacioneskey`)
   - Este identificador se genera automáticamente y es único en la base de datos

5. **Transacciones:**
   - Todo el proceso de creación de orden se ejecuta dentro de una transacción
   - Si ocurre algún error, toda la operación se revierte automáticamente

6. **Límites del Sistema:**
   - Máximo 50 órdenes por request en `/batch`
   - Límite de caracteres en campos de texto según especificado en cada campo
   - Rate limiting según configuración del cliente

7. **Tablas de Base de Datos:**
   - `ordenpedidos` - Encabezados de órdenes
   - `ordenpedidodetalles` - Items/líneas de las órdenes
   - `proveedors` - Clientes compradores
   - `clientes` - Empresas vendedoras
   - `insumos` - Catálogo de productos

---

## Referencias Adicionales

- **Archivo de Campos Detallados:** `/contexto/Modules/SALES_ORDER_FIELDS.md`
- **Ejemplo Mínimo:** `/contexto/Modules/SALES_ORDER_MINIMAL_EXAMPLE.json`
- **Ejemplo Completo:** `/contexto/Modules/SALES_ORDER_EXAMPLE.json`
- **Ejemplo de Batch:** `/contexto/Modules/SALES_ORDER_BATCH_EXAMPLE.json`

---

## Testing con cURL

### Validar Orden
```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/validate \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_MINIMAL_EXAMPLE.json
```

### Crear Orden Individual
```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/single \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_EXAMPLE.json
```

### Procesar Lote de Órdenes
```bash
curl -X POST http://localhost:8000/api/v1/sales-orders/batch \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "X-API-Key: {API_KEY}" \
  -H "Content-Type: application/json" \
  -d @SALES_ORDER_BATCH_EXAMPLE.json
```

---

**Última actualización:** 2025-12-04
**Versión de API:** v1
**Archivo de Ubicación:** `/contexto/Modules/SALES_ORDERS_ENDPOINTS_DOCUMENTATION.md`