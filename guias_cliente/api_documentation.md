# ESuite GetData API - Documentación Completa

**Versión**: 1.0.0
**Base URL**: `http://54.161.196.205:8000`
**Documentación Swagger**: `/api/docs`
**OpenAPI Schema**: `/openapi.json`

---

## Tabla de Contenidos

1. [Autenticación](#autenticación)
2. [Respuestas Estándar](#respuestas-estándar)
3. [Rate Limiting](#rate-limiting)
4. [Endpoints](#endpoints)
   - [Health Check](#1-health-check)
   - [Autenticación](#2-autenticación-endpoints)
   - [Facturas](#3-facturas-invoices)
   - [Lotes (Batches)](#4-gestión-de-lotes)
   - [Órdenes de Venta](#5-órdenes-de-venta)
   - [Comprobantes Contables](#6-comprobantes-contables)
   - [Kardex (Inventario)](#7-kardex-inventario)
   - [Gestión de Clientes API](#8-gestión-de-clientes-api-admin)
   - [Gestión de Usuarios Admin](#9-gestión-de-usuarios-admin)
5. [Esquemas de Datos](#esquemas-de-datos)
6. [Códigos de Error](#códigos-de-error)
7. [Ejemplos de Uso](#ejemplos-de-uso)

---

## Autenticación

La API utiliza dos métodos de autenticación:

### JWT Bearer Token
Para operaciones administrativas y autenticación inicial.

```http
Authorization: Bearer <token>
```

### API Key
Para operaciones de datos del cliente (facturas, lotes, etc.).

```http
X-API-Key: <api_key>
```

### Obtener Token JWT

```bash
curl -X POST "http://54.161.196.205:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=yourpassword"
```

**Respuesta:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600,
  "username": "user@example.com"
}
```

---

## Respuestas Estándar

Todas las respuestas siguen el formato:

```json
{
  "success": true,
  "message": "Descripción del resultado",
  "data": { ... }
}
```

### Respuesta de Error

```json
{
  "success": false,
  "message": "Descripción del error",
  "data": {
    "errors": [
      {
        "field": "campo_afectado",
        "message": "Descripción del error",
        "code": "ERROR_CODE"
      }
    ]
  }
}
```

---

## Rate Limiting

- **Límite**: Configurable por cliente (default en base de datos)
- **Header de respuesta**: `Retry-After` (segundos de espera)
- **Código HTTP**: `429 Too Many Requests`

---

## Endpoints

### 1. Health Check

#### `GET /api/v1/health/`
Verificación básica del servicio.

| Campo | Valor |
|-------|-------|
| **Autenticación** | No requerida |
| **Rate Limit** | No aplica |

**Respuesta:**
```json
{
  "success": true,
  "message": "Service is healthy",
  "data": {
    "status": "healthy",
    "version": "1.0.0",
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

---

#### `GET /api/v1/health/detailed`
Verificación detallada con estado de base de datos.

**Respuesta:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2024-01-15T10:30:00Z",
  "database_status": "connected",
  "active_clients": 5
}
```

---

#### `GET /api/v1/health/database`
Estado de todas las conexiones de base de datos.

**Respuesta:**
```json
{
  "success": true,
  "message": "Database status retrieved",
  "data": {
    "master": {
      "status": "connected",
      "version": "PostgreSQL 15.4"
    },
    "clients": {
      "client_001": "connected",
      "client_002": "connected"
    }
  }
}
```

---

### 2. Autenticación (Endpoints)

#### `POST /api/v1/auth/login`
Obtener token JWT.

| Campo | Valor |
|-------|-------|
| **Autenticación** | No requerida |
| **Content-Type** | `application/x-www-form-urlencoded` |

**Body:**
```
username=user@example.com&password=yourpassword
```

**Respuesta:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 3600,
  "username": "user@example.com"
}
```

---

#### `GET /api/v1/auth/validate`
Validar token JWT actual.

| Campo | Valor |
|-------|-------|
| **Autenticación** | Bearer Token |

**Respuesta:**
```json
{
  "valid": true,
  "username": "user@example.com",
  "expires_at": "2024-01-15T11:30:00Z",
  "error": null
}
```

---

### 3. Facturas (Invoices)

#### `POST /api/v1/invoices/validate`
Validar datos de factura sin guardar.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |
| **Content-Type** | `application/json` |

**Body:**
```json
{
  "invoice": {
    "consecutivo": 12345,
    "fecha_emision": "2024-01-15",
    "cliente_id": 100,
    "proveedor": {
      "nombre": "Cliente Ejemplo",
      "identificacion": "900123456",
      "tipodocumento_id": 6,
      "vinculocomercial_id": 1,
      "telefonocelular": "3001234567",
      "contactoemail": "cliente@ejemplo.com",
      "pais_id": 1
    },
    "creadopor_id": 1,
    "valorinicial": 100000,
    "valorfinal": 119000,
    "formapago_id": 1,
    "afectar_inventario": true,
    "bodega_id": 1,
    "detalles": [
      {
        "codigointerno": "PROD001",
        "cantidad": 2,
        "valorunidad": 50000,
        "valortotal": 100000
      }
    ]
  }
}
```

**Respuesta Exitosa:**
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "invoice_id": 12345,
    "data_format": "raw"
  }
}
```

**Respuesta con Errores:**
```json
{
  "success": true,
  "message": "Validation completed with errors",
  "data": {
    "valid": false,
    "errors": [
      {
        "field": "detalles[0].codigointerno",
        "message": "Product not found in database",
        "code": "PRODUCT_NOT_FOUND"
      }
    ]
  }
}
```

---

#### `POST /api/v1/invoices/single`
Procesar una factura individual.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |
| **Content-Type** | `application/json` |

**Body:** Mismo esquema que `/validate`

**Respuesta:**
```json
{
  "success": true,
  "message": "Invoice processed successfully",
  "data": {
    "external_id": 12345,
    "success": true,
    "esuite_invoice_id": 98765,
    "errors": [],
    "warnings": [],
    "processing_time_ms": 150,
    "data_format": "raw"
  }
}
```

---

#### `POST /api/v1/invoices/batch`
Procesar lote de facturas.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |
| **Content-Type** | `application/json` |

**Body:**
```json
{
  "batch_id": "BATCH-2024-001",
  "invoices": [
    { /* invoice object */ },
    { /* invoice object */ }
  ],
  "validate_only": false,
  "continue_on_error": true
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch processed",
  "data": {
    "batch_id": "BATCH-2024-001",
    "total_invoices": 10,
    "successful_invoices": 9,
    "failed_invoices": 1,
    "processing_time_ms": 1500,
    "invoice_results": [
      {
        "external_id": 1,
        "success": true,
        "esuite_invoice_id": 98765,
        "errors": [],
        "processing_time_ms": 120
      }
    ],
    "warnings": [],
    "data_format": "raw"
  }
}
```

---

#### `GET /api/v1/invoices/check-dian-status/{consecutive}`
Verificar estado DIAN de una factura.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |
| **Parámetro** | `consecutive` (int) - Número de factura |

**Respuesta:**
```json
{
  "success": true,
  "message": "DIAN status retrieved",
  "data": {
    "consecutivo": 12345,
    "dian_sent": true,
    "track_id": "abc123...",
    "cufe": "xyz789...",
    "qr_data": "https://...",
    "created_at": "2024-01-15T10:00:00Z",
    "needs_dian_submission": false
  }
}
```

---

#### Endpoints Base64

Para enviar datos codificados en Base64:

- `POST /api/v1/invoices/validate-base64`
- `POST /api/v1/invoices/single-base64`
- `POST /api/v1/invoices/batch-base64`

**Body:**
```json
{
  "encoded_data": "eyJpbnZvaWNlIjp7Li4ufX0="
}
```

---

### 4. Gestión de Lotes

#### `GET /api/v1/batches/`
Listar lotes del cliente.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |

**Query Parameters:**
| Parámetro | Tipo | Default | Descripción |
|-----------|------|---------|-------------|
| `limit` | int | 50 | Máximo 200 |
| `offset` | int | 0 | Paginación |
| `status_filter` | string | null | Filtro por estado |
| `date_from` | datetime | null | Fecha inicio |
| `date_to` | datetime | null | Fecha fin |

**Respuesta:**
```json
{
  "success": true,
  "message": "Batches retrieved",
  "data": {
    "batches": [
      {
        "batch_id": "BATCH-2024-001",
        "status": "completed",
        "total_invoices": 10,
        "processed_invoices": 10,
        "successful_invoices": 9,
        "failed_invoices": 1,
        "started_at": "2024-01-15T10:00:00Z",
        "completed_at": "2024-01-15T10:01:00Z",
        "error_details": null
      }
    ],
    "pagination": {
      "total": 50,
      "limit": 50,
      "offset": 0,
      "has_more": false
    }
  }
}
```

---

#### `GET /api/v1/batches/{batch_id}`
Detalles de un lote específico.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |
| **Parámetro** | `batch_id` (string) |

**Query Parameters:**
| Parámetro | Tipo | Default | Descripción |
|-----------|------|---------|-------------|
| `include_invoices` | bool | false | Incluir detalles de facturas |

---

#### `GET /api/v1/batches/{batch_id}/summary`
Resumen estadístico de un lote.

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch summary retrieved",
  "data": {
    "batch_id": "BATCH-2024-001",
    "status": "completed",
    "started_at": "2024-01-15T10:00:00Z",
    "completed_at": "2024-01-15T10:01:00Z",
    "duration_ms": 60000,
    "totals": {
      "expected_invoices": 10,
      "processed_invoices": 10,
      "successful_invoices": 9,
      "failed_invoices": 1,
      "success_rate": 90.0
    },
    "performance": {
      "avg_processing_time_ms": 150,
      "min_processing_time_ms": 100,
      "max_processing_time_ms": 300,
      "throughput_per_second": 0.17
    }
  }
}
```

---

#### `DELETE /api/v1/batches/{batch_id}`
Eliminar registros de un lote.

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch deleted",
  "data": {
    "batch_id": "BATCH-2024-001",
    "deleted_invoice_logs": 10
  }
}
```

---

### 5. Órdenes de Venta

#### `POST /api/v1/sales-orders/validate`
Validar orden de venta sin crear.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |

---

#### `POST /api/v1/sales-orders/single`
Crear una orden de venta.

**Body:**
```json
{
  "numerodocumento": "OV-2024-001",
  "fechaemision": "2024-01-15",
  "cliente_id": 100,
  "proveedor": {
    "nombre": "Cliente Ejemplo",
    "identificacion": "900123456",
    "tipodocumento_id": 6,
    "vinculocomercial_id": 1,
    "pais_id": 1
  },
  "detalles": [
    {
      "codigointerno": "PROD001",
      "cantidad": 5,
      "valorunidad": 10000,
      "valortotal": 50000
    }
  ],
  "creadopor": 1
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Sales order created",
  "data": {
    "success": true,
    "esuite_invoice_id": 12345,
    "errors": [],
    "processing_time_ms": 200
  }
}
```

---

#### `POST /api/v1/sales-orders/batch`
Procesar lote de órdenes de venta.

**Body:**
```json
{
  "batch_id": "BATCH-OV-001",
  "orders": [
    { /* sales order object */ }
  ],
  "validate_only": false,
  "continue_on_error": true
}
```

---

### 6. Comprobantes Contables

#### `POST /api/v1/accounting-vouchers/validate`
Validar comprobante contable.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |

---

#### `POST /api/v1/accounting-vouchers/single`
Crear un comprobante contable.

**Body:**
```json
{
  "fechacreaciondocumento": "2024-01-15",
  "creado_por_id": 1,
  "referencia": "COMP-2024-001",
  "descripcion": "Comprobante de egreso",
  "conceptos": [
    {
      "subcuenta_id": 1101,
      "descripcion": "Pago proveedor",
      "valordebitos": 1000000,
      "valorcreditos": 0,
      "proveedor": {
        "nombre": "Proveedor XYZ",
        "identificacion": "800123456",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 2,
        "pais_id": 1
      },
      "cencosto_id": 1
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Banco",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "cencosto_id": 1
    }
  ]
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Voucher created successfully",
  "data": {
    "voucher_id": 5678,
    "referencia": "COMP-2024-001",
    "fechacreaciondocumento": "2024-01-15",
    "conceptos_count": 2,
    "processing_time_ms": 180,
    "errors": []
  }
}
```

---

#### `POST /api/v1/accounting-vouchers/batch`
Crear múltiples comprobantes en lote.

**Body:**
```json
{
  "vouchers": [
    { /* accounting voucher object */ }
  ]
}
```

---

### 7. Kardex (Inventario)

#### `POST /api/v1/kardex/validate-stock`
Validar disponibilidad de stock.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT + API Key |

**Body:**
```json
{
  "bodega_id": 1,
  "items": [
    {
      "codigointerno": "PROD001",
      "cantidad": 10
    },
    {
      "codigointerno": "PROD002",
      "cantidad": 5
    }
  ]
}
```

**Respuesta:**
```json
{
  "valido": true,
  "bodega_id": 1,
  "items_validados": [
    {
      "codigointerno": "PROD001",
      "cantidad_requerida": 10,
      "cantidad_disponible": 50,
      "disponible": true,
      "lotes": [
        {
          "lote_id": 1,
          "cantidad": 30,
          "fecha_vencimiento": "2025-06-30"
        },
        {
          "lote_id": 2,
          "cantidad": 20,
          "fecha_vencimiento": "2025-12-31"
        }
      ]
    }
  ],
  "mensaje": "Stock disponible para todos los items"
}
```

---

### 8. Gestión de Clientes API (Admin)

> **Nota:** Estos endpoints requieren rol de superusuario.

#### `GET /api/v1/api-clients/`
Listar todos los clientes API.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT (Superuser) |

**Query Parameters:**
| Parámetro | Tipo | Default | Descripción |
|-----------|------|---------|-------------|
| `active_only` | bool | false | Solo clientes activos |

---

#### `GET /api/v1/api-clients/{client_code}`
Obtener detalles de un cliente.

**Respuesta:**
```json
{
  "success": true,
  "message": "Client retrieved",
  "data": {
    "id": 1,
    "client_code": "CLIENT001",
    "client_name": "Mi Cliente",
    "api_key": "sk-xxx...",
    "active": true,
    "rate_limit": 100,
    "allowed_ips": ["192.168.1.1"],
    "database_config": {
      "host": "db.example.com",
      "port": 5432,
      "database": "client_db",
      "user": "client_user"
    },
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T00:00:00Z"
  }
}
```

---

#### `POST /api/v1/api-clients/`
Crear un nuevo cliente API.

**Body:**
```json
{
  "client_code": "CLIENT002",
  "client_name": "Nuevo Cliente",
  "active": true,
  "rate_limit": 100,
  "allowed_ips": ["10.0.0.1"],
  "database_config": {
    "host": "db.example.com",
    "port": 5432,
    "database": "new_client_db",
    "user": "new_client_user",
    "password": "secure_password"
  }
}
```

---

#### `PUT /api/v1/api-clients/{client_code}`
Actualizar cliente API.

---

#### `DELETE /api/v1/api-clients/{client_code}`
Desactivar cliente API.

---

#### `POST /api/v1/api-clients/{client_code}/rotate-key`
Rotar API Key de un cliente.

**Respuesta:**
```json
{
  "success": true,
  "message": "API key rotated successfully",
  "data": {
    "client_code": "CLIENT001",
    "new_api_key": "sk-new-xxx...",
    "rotated_at": "2024-01-15T10:30:00Z"
  }
}
```

---

### 9. Gestión de Usuarios Admin

#### `GET /api/v1/admin-users/`
Listar usuarios administradores.

| Campo | Valor |
|-------|-------|
| **Autenticación** | JWT (Superuser) |

---

#### `POST /api/v1/admin-users/`
Crear nuevo usuario admin.

**Body:**
```json
{
  "username": "nuevo_admin",
  "email": "admin@ejemplo.com",
  "password": "SecurePassword123!",
  "full_name": "Nuevo Administrador",
  "is_superuser": false
}
```

---

#### `PUT /api/v1/admin-users/{user_id}`
Actualizar usuario admin.

---

#### `DELETE /api/v1/admin-users/{user_id}`
Desactivar usuario admin.

---

#### `PUT /api/v1/admin-users/{user_id}/password`
Cambiar contraseña.

**Body:**
```json
{
  "current_password": "OldPassword123!",
  "new_password": "NewPassword456!"
}
```

---

## Esquemas de Datos

### ProveedorRequest
Esquema para información de proveedor/cliente en facturas:

```json
{
  "nombre": "string (requerido)",
  "identificacion": "string (requerido)",
  "tipodocumento_id": "integer (requerido)",
  "vinculocomercial_id": "integer (requerido)",
  "telefonocelular": "string (opcional)",
  "contactoemail": "string (opcional)",
  "pais_id": "integer (requerido)"
}
```

### Tipos de Documento (`tipodocumento_id`)
| ID | Descripción |
|----|-------------|
| 1 | Cédula de Ciudadanía |
| 2 | Cédula de Extranjería |
| 3 | Tarjeta de Identidad |
| 4 | Pasaporte |
| 5 | NIT |
| 6 | NIT Persona Natural |

### Detalle de Factura
```json
{
  "codigointerno": "string - Código del producto",
  "cantidad": "number - Cantidad",
  "valorunidad": "number - Precio unitario",
  "valortotal": "number - Total de la línea"
}
```

---

## Códigos de Error

| Código HTTP | Descripción |
|-------------|-------------|
| 200 | Operación exitosa |
| 201 | Recurso creado |
| 207 | Multi-Status (lotes parciales) |
| 400 | Bad Request - Datos inválidos |
| 401 | Unauthorized - Sin autenticación |
| 403 | Forbidden - Sin permisos |
| 404 | Not Found - Recurso no encontrado |
| 409 | Conflict - Recurso ya existe |
| 429 | Too Many Requests - Rate limit excedido |
| 500 | Internal Server Error |

### Códigos de Error de Validación

| Código | Descripción |
|--------|-------------|
| `PRODUCT_NOT_FOUND` | Producto no existe en la base de datos |
| `INVALID_CLIENT` | Cliente no válido |
| `CONSECUTIVE_DUPLICATE` | Consecutivo duplicado |
| `INVALID_TAX` | Impuesto inválido |
| `INSUFFICIENT_STOCK` | Stock insuficiente |
| `INVALID_PAYMENT_METHOD` | Método de pago inválido |

---

## Ejemplos de Uso

### Ejemplo 1: Flujo Completo de Facturación

```bash
# 1. Obtener token
TOKEN=$(curl -s -X POST "http://54.161.196.205:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=password" | jq -r '.access_token')

# 2. Validar factura
curl -X POST "http://54.161.196.205:8000/api/v1/invoices/validate" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "invoice": {
      "consecutivo": 12345,
      "fecha_emision": "2024-01-15",
      "cliente_id": 100,
      "proveedor": {
        "nombre": "Cliente Ejemplo",
        "identificacion": "900123456",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 1,
        "pais_id": 1
      },
      "creadopor_id": 1,
      "valorinicial": 100000,
      "valorfinal": 119000,
      "formapago_id": 1,
      "afectar_inventario": true,
      "bodega_id": 1,
      "detalles": [
        {
          "codigointerno": "PROD001",
          "cantidad": 2,
          "valorunidad": 50000,
          "valortotal": 100000
        }
      ]
    }
  }'

# 3. Si la validación es exitosa, procesar la factura
curl -X POST "http://54.161.196.205:8000/api/v1/invoices/single" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{ ... mismo body ... }'

# 4. Verificar estado DIAN
curl -X GET "http://54.161.196.205:8000/api/v1/invoices/check-dian-status/12345" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key"
```

### Ejemplo 2: Procesamiento por Lotes

```bash
curl -X POST "http://54.161.196.205:8000/api/v1/invoices/batch" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "batch_id": "BATCH-2024-001",
    "invoices": [
      { /* invoice 1 */ },
      { /* invoice 2 */ },
      { /* invoice 3 */ }
    ],
    "validate_only": false,
    "continue_on_error": true
  }'

# Consultar estado del lote
curl -X GET "http://54.161.196.205:8000/api/v1/batches/BATCH-2024-001/summary" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key"
```

### Ejemplo 3: Validar Stock antes de Facturar

```bash
curl -X POST "http://54.161.196.205:8000/api/v1/kardex/validate-stock" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "bodega_id": 1,
    "items": [
      {"codigointerno": "PROD001", "cantidad": 10},
      {"codigointerno": "PROD002", "cantidad": 5}
    ]
  }'
```

---

## Notas Adicionales

### Formato de Fechas
Todas las fechas deben enviarse en formato ISO8601:
- Fecha: `YYYY-MM-DD`
- Fecha y hora: `YYYY-MM-DDTHH:MM:SSZ`

### Valores Decimales
Los campos monetarios aceptan decimales con hasta 2 posiciones.

### Codificación Base64
Para endpoints que soportan Base64, el payload debe ser un JSON codificado:
```javascript
const payload = { invoice: { ... } };
const encoded = btoa(JSON.stringify(payload));
// Enviar: { "encoded_data": encoded }
```

### Límites de Lotes
- Máximo de facturas por lote: Configurable por cliente
- Timeout por factura: 30 segundos
- Timeout total de lote: 10 minutos

---

**Última actualización**: Febrero 2024
**Versión de documentación**: 1.0.0