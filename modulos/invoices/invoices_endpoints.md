# Documentación de Endpoints - Módulo Invoices

## Índice
- [Endpoints Disponibles](#endpoints-disponibles)
- [Estructura de Datos](#estructura-de-datos)
- [Campos y Validaciones](#campos-y-validaciones)
- [Ejemplos Completos](#ejemplos-completos)

---

## Endpoints Disponibles

### 1. `/api/v1/invoices/validate`
**Método:** `POST`
**Descripción:** Valida los datos de una factura sin guardarla en la base de datos.
**Autenticación:** Requiere JWT Token + API Key

**Respuesta:**
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "invoice_id": 1001,
    "data_format": "raw"
  }
}
```

---

### 2. `/api/v1/invoices/single`
**Método:** `POST`
**Descripción:** Procesa y guarda una factura individual en la base de datos ESuite.
**Autenticación:** Requiere JWT Token + API Key

**Respuesta:**
```json
{
  "success": true,
  "message": "Invoice processed successfully",
  "data": {
    "external_id": 1001,
    "success": true,
    "esuite_invoice_id": 12345,
    "errors": null,
    "warnings": null,
    "processing_time_ms": 150,
    "data_format": "raw"
  }
}
```

---

### 3. `/api/v1/invoices/batch`
**Método:** `POST`
**Descripción:** Procesa múltiples facturas en un solo request (máximo 100 facturas).
**Autenticación:** Requiere JWT Token + API Key

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch processed: 3 successful, 0 failed",
  "data": {
    "batch_id": "BATCH-2025-001",
    "total_invoices": 3,
    "successful_invoices": 3,
    "failed_invoices": 0,
    "processing_time_ms": 450,
    "invoice_results": [...],
    "warnings": null,
    "data_format": "raw"
  }
}
```

---

## Estructura de Datos

### Endpoint: `/validate`

```json
{
  "validation_data": {
    "invoice": { ... },
    "validate_client": true,
    "validate_products": true,
    "validate_serials": true,
    "validate_calculations": true
  }
}
```

**Wrapper:** `validation_data`

**Campos de configuración de validación:**
| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `invoice` | `object` | ✅ Sí | - | Objeto de factura a validar |
| `validate_client` | `boolean` | ❌ No | `true` | Validar que el cliente existe en ESuite |
| `validate_products` | `boolean` | ❌ No | `true` | Validar que los productos existen |
| `validate_serials` | `boolean` | ❌ No | `true` | Validar configuraciones de series |
| `validate_calculations` | `boolean` | ❌ No | `true` | Validar cálculos de montos |

---

### Endpoint: `/single`

```json
{
  "invoice_data": { ... }
}
```

**Wrapper:** `invoice_data`

El contenido de `invoice_data` es un objeto de factura completo (ver estructura detallada abajo).

---

### Endpoint: `/batch`

```json
{
  "batch_data": {
    "batch_id": "BATCH-2025-001",
    "client_reference": "REF-EXTERNA-001",
    "invoices": [ ... ],
    "validate_only": false,
    "continue_on_error": true
  }
}
```

**Wrapper:** `batch_data`

**Campos del batch:**
| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `batch_id` | `string` | ✅ Sí | - | Identificador único del lote |
| `client_reference` | `string` | ❌ No | `null` | Referencia del cliente para el lote |
| `invoices` | `array` | ✅ Sí | - | Array de facturas (mín: 1, máx: 100) |
| `validate_only` | `boolean` | ❌ No | `false` | Si es `true`, solo valida sin guardar |
| `continue_on_error` | `boolean` | ❌ No | `true` | Continuar procesando si una factura falla |

---

## Campos y Validaciones

### Objeto de Factura (dentro de `invoice_data`)

#### 1. Información Básica de la Factura

| Campo | Tipo | Obligatorio | Default | Formato | Validaciones |
|-------|------|-------------|---------|---------|--------------|
| `consecutivo` | `integer` | ✅ Sí | - | Número entero positivo | Debe ser único por cliente |
| `fecha_emision` | `date` | ✅ Sí | - | `YYYY-MM-DD` | - |
| `hora_emision` | `time` | ❌ No | `null` | `HH:MM:SS` | - |
| `fecha_vencimiento` | `date` | ❌ No | `null` | `YYYY-MM-DD` | No puede ser menor que `fecha_emision` |

**Ejemplo:**
```json
{
  "consecutivo": 1001,
  "fecha_emision": "2025-10-25",
  "hora_emision": "14:30:00",
  "fecha_vencimiento": "2025-11-25"
}
```

---

#### 2. Información del Cliente

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `cliente_id` | `integer` | ✅ Sí | - | ID del cliente en ESuite (debe existir) |

**Ejemplo:**
```json
{
  "cliente_id": 1005
}
```

---

#### 3. Totales de la Factura

| Campo | Tipo | Obligatorio | Default | Descripción | Validaciones |
|-------|------|-------------|---------|-------------|--------------|
| `valorinicial` | `decimal` | ✅ Sí | - | Valor inicial antes de descuentos | >= 0 |
| `valordescuento` | `decimal` | ❌ No | `0` | Total de descuentos aplicados | >= 0 |
| `valoriva` | `decimal` | ❌ No | `0` | Total de IVA | >= 0 |
| `valorfinal` | `decimal` | ✅ Sí | - | Valor final de la factura | Debe cumplir: `valorinicial - valordescuento + valoriva` |
| `totalbruto` | `decimal` | ❌ No | `null` | Total bruto (informativo) | >= 0 |

**Validación automática:**
```
valorfinal = valorinicial - valordescuento + valoriva
```

**Ejemplo:**
```json
{
  "valorinicial": 1000000,
  "valordescuento": 50000,
  "valoriva": 180500,
  "valorfinal": 1130500
}
```

---

#### 4. Configuración de Pago y Venta

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `formapago_id` | `integer` | ✅ Sí | - | ID de forma de pago (ej: 12=Contado, 2=Crédito) |
| `modalidadpago_id` | `integer` | ✅ Sí | - | ID de modalidad de pago |
| `tipoventa_id` | `integer` | ❌ No | `1` | Tipo de venta (1=Nacional, 2=Exportación) |
| `trm` | `decimal` | ❌ No | `1` | Tasa de cambio para ventas en moneda extranjera |
| `cencosto_id` | `integer` | ❌ No | `null` | Centro de costo |

**Ejemplo:**
```json
{
  "formapago_id": 12,
  "modalidadpago_id": 1,
  "tipoventa_id": 1,
  "trm": 1,
  "cencosto_id": 1
}
```

---

#### 5. Configuración de Series (POS/Facturación Electrónica)

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `clienteserialfacturas_id` | `integer` | ❌ No | `null` | ID de serie de POS/facturación |
| `clienteseriafacturaelectronica_id` | `integer` | ❌ No | `null` | ID de serie de facturación electrónica |

**Ejemplo:**
```json
{
  "clienteserialfacturas_id": 1
}
```

---

#### 6. Información DIAN (Facturación Electrónica)

| Campo | Tipo | Obligatorio | Default | Formato | Validaciones |
|-------|------|-------------|---------|---------|--------------|
| `dianenviado` | `boolean` | ❌ No | `true` | `true`/`false` | - |
| `diantrackid` | `string` | ❌ No | `null` | Máx 32 caracteres | - |
| `diancufe` | `string` | ✅ Sí | - | Máx 128 caracteres | **No puede estar vacío** |
| `diandataqr` | `string` | ❌ No | `null` | Texto libre | Datos del código QR |

**⚠️ IMPORTANTE:** El campo `diancufe` es **obligatorio** y debe contener el CUFE (Código Único de Facturación Electrónica) válido.

**Ejemplo:**
```json
{
  "dianenviado": true,
  "diantrackid": "TRACK123456",
  "diancufe": "a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef",
  "diandataqr": "NumFac:1001\nFecFac:2025-10-25\nHorFac:14:30:00"
}
```

---

#### 7. Detalles de la Factura (Items/Productos)

**Campo:** `detalles` (Array de objetos)
**Obligatorio:** ✅ Sí
**Mínimo:** 1 item

##### Estructura de cada item:

| Campo | Tipo | Obligatorio | Default | Descripción | Validaciones |
|-------|------|-------------|---------|-------------|--------------|
| `insumo_id` | `integer` | ✅ Sí | - | ID del producto/servicio en ESuite | Debe existir |
| `cantidad` | `decimal` | ✅ Sí | - | Cantidad | > 0 |
| `valorunidad` | `decimal` | ✅ Sí | - | Precio unitario | >= 0 |
| `valortotal` | `decimal` | ✅ Sí | - | Total del item | Debe ser `cantidad * valorunidad` |
| `tasadescuento` | `decimal` | ❌ No | `0` | Porcentaje de descuento | 0-100 |
| `valordescuento` | `decimal` | ❌ No | `0` | Valor del descuento | >= 0 |
| `tasaimpuesto` | `decimal` | ❌ No | `0` | Porcentaje de impuesto (IVA) | 0-100 |
| `valorimpuesto` | `decimal` | ❌ No | `0` | Valor del impuesto | >= 0 |
| `subcuenta_venta` | `integer` | ❌ No | `null` | Código de subcuenta contable | Número entero (ej: 4135) |
| `impuestos` | `array` | ❌ No | `null` | Array de impuestos detallados | Ver estructura abajo |

**Validación automática:**
```
valortotal = cantidad * valorunidad
```

**Ejemplo simple (un producto):**
```json
{
  "detalles": [
    {
      "insumo_id": 9,
      "cantidad": 10,
      "valorunidad": 100000,
      "valortotal": 1000000,
      "tasadescuento": 5,
      "valordescuento": 50000,
      "tasaimpuesto": 19,
      "valorimpuesto": 180500,
      "subcuenta_venta": 4135
    }
  ]
}
```

##### Sub-estructura: Impuestos Detallados (`impuestos`)

Cada item puede tener múltiples impuestos. Esta estructura es **opcional** y se usa para escenarios con múltiples tipos de impuestos.

| Campo | Tipo | Obligatorio | Descripción |
|-------|------|-------------|-------------|
| `insumoimpuesto_id` | `integer` | ✅ Sí | ID del impuesto del producto |
| `tasaimpuesto` | `decimal` | ✅ Sí | Tasa del impuesto (%) |
| `valorimpuesto` | `decimal` | ✅ Sí | Valor calculado del impuesto |

**Compatibilidad de nombres:**
- `insumoimpuesto_id` o `impuesto_id`
- `tasaimpuesto` o `tasa_impuesto`
- `valorimpuesto` o `valor_impuesto`

**Ejemplo con múltiples impuestos:**
```json
{
  "insumo_id": 9,
  "cantidad": 5,
  "valorunidad": 50000,
  "valortotal": 250000,
  "tasadescuento": 0,
  "valordescuento": 0,
  "tasaimpuesto": 19,
  "valorimpuesto": 47500,
  "subcuenta_venta": 4135,
  "impuestos": [
    {
      "insumoimpuesto_id": 1,
      "tasaimpuesto": 19,
      "valorimpuesto": 47500
    },
    {
      "insumoimpuesto_id": 2,
      "tasaimpuesto": 8,
      "valorimpuesto": 20000
    }
  ]
}
```

---

#### 8. Métodos de Pago

**Campo:** `metodos_pago` (Array de objetos)
**Obligatorio:** ✅ Sí
**Mínimo:** 1 método de pago

##### Estructura de cada método de pago:

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `metodopago_id` | `integer` | ✅ Sí | - | ID del método de pago (1=Efectivo, 2=Transferencia, 3=Tarjeta) |
| `valor` | `decimal` | ✅ Sí | - | Monto del pago (> 0) |
| `moneda_id` | `integer` | ❌ No | `1` | ID de la moneda |
| `trm` | `decimal` | ❌ No | `1` | Tasa de cambio |
| `referencia` | `string` | ❌ No | `null` | Referencia de la transacción |
| `banco_id` | `integer` | ❌ No | `null` | ID del banco (si aplica) |
| `numero_cheque` | `string` | ❌ No | `null` | Número de cheque (si aplica) |

**Validación automática:**
```
suma(metodos_pago.valor) = valorfinal
```

**Ejemplo:**
```json
{
  "metodos_pago": [
    {
      "metodopago_id": 1,
      "valor": 1130500,
      "moneda_id": 1,
      "trm": 1,
      "referencia": "REF-PAYMENT-001"
    }
  ]
}
```

---

#### 9. Retenciones (Opcional)

**Campo:** `retenciones` (Array de objetos)
**Obligatorio:** ❌ No
**Default:** `null`

##### Estructura de cada retención:

| Campo | Tipo | Obligatorio | Default | Descripción | Validaciones |
|-------|------|-------------|---------|-------------|--------------|
| `tiporetencion_id` | `integer` | ✅ Sí | - | ID del tipo de retención | Se mapea a `contableretencion_id` en BD |
| `baseretencion` | `decimal` | ✅ Sí | - | Base de la retención | >= 0 |
| `tasa_retencion` | `decimal` | ✅ Sí | - | Tasa de retención (%) | 0-100 |
| `valorretencion` | `decimal` | ✅ Sí | - | Valor de la retención | >= 0 |
| `subcuenta` | `string` | ❌ No | `null` | Código de subcuenta contable | Máx 12 caracteres |
| `codigo_dian` | `string` | ❌ No | `null` | Código DIAN del impuesto | - |

**Ejemplo:**
```json
{
  "retenciones": [
    {
      "tiporetencion_id": 1,
      "baseretencion": 1000000,
      "tasa_retencion": 2.5,
      "valorretencion": 25000,
      "subcuenta": "236805",
      "codigo_dian": "01"
    }
  ]
}
```

---

#### 10. Metadatos Adicionales (Opcional)

| Campo | Tipo | Obligatorio | Default | Descripción |
|-------|------|-------------|---------|-------------|
| `observaciones` | `string` | ❌ No | `null` | Notas u observaciones de la factura |
| `external_reference` | `string` | ❌ No | `null` | Referencia externa del sistema origen |
| `pos_terminal_id` | `string` | ❌ No | `null` | Identificador del terminal POS |

**Ejemplo:**
```json
{
  "observaciones": "Factura de ejemplo con múltiples impuestos",
  "external_reference": "EXT-REF-001",
  "pos_terminal_id": "POS-001"
}
```

---

## Ejemplos Completos

### Ejemplo 1: Factura Simple (`/single`)

```json
{
  "invoice_data": {
    "consecutivo": 1001,
    "fecha_emision": "2025-10-25",
    "hora_emision": "14:30:00",
    "fecha_vencimiento": "2025-11-25",
    "cliente_id": 1005,

    "valorinicial": 1000000,
    "valordescuento": 50000,
    "valoriva": 180500,
    "valorfinal": 1130500,

    "formapago_id": 12,
    "modalidadpago_id": 1,
    "tipoventa_id": 1,
    "trm": 1,
    "cencosto_id": 1,
    "clienteserialfacturas_id": 1,

    "dianenviado": true,
    "diantrackid": "TRACK123456",
    "diancufe": "a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef",
    "diandataqr": "NumFac:1001\nFecFac:2025-10-25\nHorFac:14:30:00",

    "detalles": [
      {
        "insumo_id": 9,
        "cantidad": 10,
        "valorunidad": 100000,
        "valortotal": 1000000,
        "tasadescuento": 5,
        "valordescuento": 50000,
        "tasaimpuesto": 19,
        "valorimpuesto": 180500,
        "subcuenta_venta": 4135,
        "impuestos": [
          {
            "insumoimpuesto_id": 1,
            "tasaimpuesto": 19,
            "valorimpuesto": 180500
          }
        ]
      },
      {
        "insumo_id": 9,
        "cantidad": 5,
        "valorunidad": 50000,
        "valortotal": 250000,
        "tasadescuento": 0,
        "valordescuento": 0,
        "tasaimpuesto": 19,
        "valorimpuesto": 47500,
        "subcuenta_venta": 4135,
        "impuestos": [
          {
            "insumoimpuesto_id": 1,
            "tasaimpuesto": 19,
            "valorimpuesto": 47500
          },
          {
            "insumoimpuesto_id": 2,
            "tasaimpuesto": 8,
            "valorimpuesto": 20000
          }
        ]
      }
    ],

    "metodos_pago": [
      {
        "metodopago_id": 1,
        "valor": 1130500,
        "moneda_id": 1,
        "trm": 1,
        "referencia": "REF-PAYMENT-001"
      }
    ],

    "retenciones": [
      {
        "tiporetencion_id": 1,
        "baseretencion": 1000000,
        "tasa_retencion": 2.5,
        "valorretencion": 25000,
        "subcuenta": "236805",
        "codigo_dian": "01"
      }
    ],

    "observaciones": "Factura de ejemplo con múltiples impuestos",
    "external_reference": "EXT-REF-001",
    "pos_terminal_id": "POS-001"
  }
}
```

---

### Ejemplo 2: Validación de Factura (`/validate`)

```json
{
  "validation_data": {
    "invoice": {
      "consecutivo": 1002,
      "fecha_emision": "2025-10-25",
      "cliente_id": 1005,
      "valorinicial": 500000,
      "valordescuento": 0,
      "valoriva": 95000,
      "valorfinal": 595000,
      "formapago_id": 12,
      "modalidadpago_id": 1,
      "clienteserialfacturas_id": 1,
      "diancufe": "b2c3d4e5f67890a1bcdef234567890a1bcdef234567890a1bcdef234567890a1",
      "detalles": [
        {
          "insumo_id": 9,
          "cantidad": 5,
          "valorunidad": 100000,
          "valortotal": 500000,
          "tasaimpuesto": 19,
          "valorimpuesto": 95000
        }
      ],
      "metodos_pago": [
        {
          "metodopago_id": 1,
          "valor": 595000
        }
      ]
    },
    "validate_client": true,
    "validate_products": true,
    "validate_serials": true,
    "validate_calculations": true
  }
}
```

---

### Ejemplo 3: Lote de Facturas (`/batch`)

```json
{
  "batch_data": {
    "batch_id": "BATCH-2025-001",
    "client_reference": "LOTE-OCTUBRE-2025",
    "validate_only": false,
    "continue_on_error": true,
    "invoices": [
      {
        "consecutivo": 1001,
        "fecha_emision": "2025-10-25",
        "cliente_id": 1005,
        "valorinicial": 500000,
        "valordescuento": 0,
        "valoriva": 95000,
        "valorfinal": 595000,
        "formapago_id": 12,
        "modalidadpago_id": 1,
        "clienteserialfacturas_id": 1,
        "diancufe": "1a2b3c4d5e6f7890abcdef1234567890",
        "dianenviado": true,
        "detalles": [
          {
            "insumo_id": 9,
            "cantidad": 5,
            "valorunidad": 100000,
            "valortotal": 500000,
            "tasaimpuesto": 19,
            "valorimpuesto": 95000,
            "subcuenta_venta": 4135
          }
        ],
        "metodos_pago": [
          {
            "metodopago_id": 1,
            "valor": 595000
          }
        ]
      },
      {
        "consecutivo": 1002,
        "fecha_emision": "2025-10-25",
        "cliente_id": 1005,
        "valorinicial": 300000,
        "valordescuento": 0,
        "valoriva": 57000,
        "valorfinal": 357000,
        "formapago_id": 12,
        "modalidadpago_id": 1,
        "clienteserialfacturas_id": 1,
        "diancufe": "2b3c4d5e6f7890a1bcdef234567890a1",
        "dianenviado": true,
        "detalles": [
          {
            "insumo_id": 9,
            "cantidad": 3,
            "valorunidad": 100000,
            "valortotal": 300000,
            "tasaimpuesto": 19,
            "valorimpuesto": 57000,
            "subcuenta_venta": 4135
          }
        ],
        "metodos_pago": [
          {
            "metodopago_id": 1,
            "valor": 357000
          }
        ]
      }
    ]
  }
}
```

---

## Validaciones Automáticas

El sistema realiza las siguientes validaciones automáticamente:

### 1. Validaciones de Cálculo
- ✅ `valortotal` (detalle) = `cantidad` × `valorunidad`
- ✅ `valorfinal` = `valorinicial` - `valordescuento` + `valoriva`
- ✅ Suma de `metodos_pago.valor` = `valorfinal`

### 2. Validaciones de Fecha
- ✅ `fecha_vencimiento` >= `fecha_emision`

### 3. Validaciones de Contenido
- ✅ `diancufe` no puede estar vacío o ser solo espacios
- ✅ `detalles` debe tener al menos 1 item
- ✅ `metodos_pago` debe tener al menos 1 método
- ✅ `batch_id` no puede estar vacío

### 4. Validaciones de Referencias (si está habilitado)
- ✅ `cliente_id` debe existir en la base de datos
- ✅ `insumo_id` debe existir en la base de datos
- ✅ `clienteserialfacturas_id` debe existir (si se proporciona)

### 5. Validaciones de Rango
- ✅ Todos los valores monetarios >= 0
- ✅ `cantidad` > 0
- ✅ Porcentajes entre 0 y 100
- ✅ Máximo 100 facturas por lote

---

## Códigos de Error Comunes

| Código | Descripción | Solución |
|--------|-------------|----------|
| `INVALID_CALCULATION` | El cálculo del total no coincide | Verificar que `valorfinal = valorinicial - valordescuento + valoriva` |
| `INVALID_PAYMENT_TOTAL` | La suma de pagos no coincide con el total | Verificar que la suma de `metodos_pago.valor` = `valorfinal` |
| `INVALID_LINE_TOTAL` | El total del detalle no coincide | Verificar que `valortotal = cantidad * valorunidad` |
| `EMPTY_CUFE` | El CUFE está vacío | Proporcionar un CUFE válido en el campo `diancufe` |
| `DUPLICATE_CONSECUTIVE` | El consecutivo ya existe | Usar un número de consecutivo único |
| `INVALID_DATE_RANGE` | Fecha de vencimiento antes de emisión | Corregir las fechas |
| `CLIENT_NOT_FOUND` | Cliente no encontrado | Verificar que el `cliente_id` existe en ESuite |
| `PRODUCT_NOT_FOUND` | Producto no encontrado | Verificar que el `insumo_id` existe en ESuite |

---

## Formatos de Fecha y Hora

| Campo | Formato | Ejemplo |
|-------|---------|---------|
| `fecha_emision` | `YYYY-MM-DD` | `"2025-10-25"` |
| `fecha_vencimiento` | `YYYY-MM-DD` | `"2025-11-25"` |
| `hora_emision` | `HH:MM:SS` | `"14:30:00"` |

---

## Notas Importantes

1. **Wrappers Obligatorios:**
   - `/validate` requiere wrapper `validation_data`
   - `/single` requiere wrapper `invoice_data`
   - `/batch` requiere wrapper `batch_data`

2. **Autenticación:** Todos los endpoints requieren:
   - Header `Authorization: Bearer {JWT_TOKEN}`
   - Header `X-API-Key: {API_KEY}`

3. **Rate Limiting:** Los límites de tasa se configuran por cliente.

4. **Tamaño del Lote:** Máximo 100 facturas por request en `/batch`.

5. **CUFE Obligatorio:** El campo `diancufe` es obligatorio y no puede estar vacío.

6. **Validación de Totales:** El sistema valida automáticamente que todos los cálculos sean correctos.

7. **Consecutivos Únicos:** Cada `consecutivo` debe ser único por cliente.

---

**Última actualización:** 2025-10-25
**Versión de API:** v1
