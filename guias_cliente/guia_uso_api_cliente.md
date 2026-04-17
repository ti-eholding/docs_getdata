# ESuite GetData API - Guía de Uso para Clientes

**Versión**: 1.0.0
**Última actualización**: Febrero 2025

---

## Tabla de Contenidos

1. [Introducción](#1-introducción)
2. [Primeros Pasos](#2-primeros-pasos)
3. [Autenticación](#3-autenticación)
4. [Límites y Restricciones](#4-límites-y-restricciones)
5. [Endpoints Disponibles](#5-endpoints-disponibles)
6. [Modelos de Datos](#6-modelos-de-datos)
7. [Manejo de Errores](#7-manejo-de-errores)
8. [Ejemplos Prácticos](#8-ejemplos-prácticos)
9. [Mejores Prácticas](#9-mejores-prácticas)
10. [Preguntas Frecuentes](#10-preguntas-frecuentes)

---

## 1. Introducción

ESuite GetData API es una API REST multi-tenant diseñada para la recepción y procesamiento de documentos comerciales desde sistemas POS externos hacia ESuite.

### Capacidades de la API

| Módulo | Descripción |
|--------|-------------|
| **Facturas** | Creación y validación de facturas de venta |
| **Órdenes de Venta** | Gestión de pedidos de clientes |
| **Comprobantes Contables** | Registro de movimientos contables |
| **Kardex** | Validación de disponibilidad de inventario |

### URLs de Acceso

| Recurso | URL |
|---------|-----|
| **API Base** | `https://su-servidor:8000` |
| **Documentación Swagger** | `/api/docs` |
| **Documentación ReDoc** | `/api/redoc` |
| **OpenAPI Schema** | `/openapi.json` |

---

## 2. Primeros Pasos

### 2.1 Requisitos Previos

Antes de comenzar, necesitará:

1. **API Key**: Proporcionada por el administrador del sistema
2. **Credenciales de Usuario**: Email y contraseña para obtener token JWT
3. **Acceso de Red**: Su IP debe estar en la lista de IPs permitidas (si aplica)

### 2.2 Verificar Conectividad

```bash
# Verificar que la API está disponible
curl -X GET "https://su-servidor:8000/api/v1/health/"
```

**Respuesta esperada:**
```json
{
  "success": true,
  "message": "Service is healthy",
  "data": {
    "status": "healthy",
    "version": "1.0.0",
    "timestamp": "2025-02-04T10:30:00Z"
  }
}
```

---

## 3. Autenticación

La API utiliza **doble autenticación** para endpoints de datos:

| Método | Header | Propósito |
|--------|--------|-----------|
| **JWT Token** | `Authorization: Bearer {token}` | Identificación del usuario |
| **API Key** | `X-API-Key: {api_key}` | Identificación del cliente/POS |

### 3.1 Obtener Token JWT

```bash
curl -X POST "https://su-servidor:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=su_email@ejemplo.com&password=su_contraseña"
```

**Respuesta:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800,
  "username": "su_email@ejemplo.com"
}
```

### 3.2 Usar las Credenciales

```bash
# Ejemplo de solicitud autenticada
curl -X POST "https://su-servidor:8000/api/v1/invoices/validate" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..." \
  -H "X-API-Key: sk_micliente_abc123def456" \
  -H "Content-Type: application/json" \
  -d '{ ... }'
```

### 3.3 Vigencia del Token

| Parámetro | Valor |
|-----------|-------|
| **Duración** | 30 minutos |
| **Algoritmo** | HS256 |
| **Renovación** | Solicitar nuevo token antes de expirar |

---

## 4. Límites y Restricciones

### 4.1 Rate Limiting (Límite de Peticiones)

| Parámetro | Valor por Defecto | Descripción |
|-----------|-------------------|-------------|
| **Peticiones máximas** | 100 | Por ventana de tiempo |
| **Ventana de tiempo** | 60 segundos | Periodo de medición |
| **Límite personalizado** | Variable | Configurable por cliente |

**Comportamiento al exceder el límite:**
- **Código HTTP**: `429 Too Many Requests`
- **Mensaje**: "Rate limit exceeded. Maximum {X} requests per minute."
- **Acción recomendada**: Esperar y reintentar con backoff exponencial

### 4.2 Límites de Tamaño por Lote

| Tipo de Documento | Máximo por Lote |
|-------------------|-----------------|
| **Facturas** | Sin límite explícito* |
| **Órdenes de Venta** | Sin límite explícito* |
| **Comprobantes Contables** | Sin límite explícito* |

> *Recomendación: No enviar más de 50 documentos por lote para evitar timeouts.

### 4.3 Restricciones de IP

Si su cliente tiene configurada restricción de IP:
- Solo las IPs autorizadas pueden acceder
- Solicitar al administrador agregar nuevas IPs
- Error `403 Forbidden` si la IP no está permitida

### 4.4 Timeouts

| Operación | Timeout Recomendado |
|-----------|---------------------|
| Documento individual | 30 segundos |
| Lote pequeño (1-10) | 60 segundos |
| Lote mediano (11-30) | 120 segundos |
| Lote grande (31-50) | 180 segundos |

---

## 5. Endpoints Disponibles

### 5.1 Health Check (Sin autenticación)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/api/v1/health/` | Estado básico del servicio |
| GET | `/api/v1/health/detailed` | Estado con información de BD |
| GET | `/api/v1/health/database` | Estado de conexiones a BD |

### 5.2 Autenticación

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/auth/login` | Obtener token JWT |
| GET | `/api/v1/auth/validate` | Validar token actual |

### 5.3 Facturas (Requiere JWT + API Key)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/invoices/validate` | Validar factura sin guardar |
| POST | `/api/v1/invoices/single` | Procesar factura individual |
| POST | `/api/v1/invoices/batch` | Procesar lote de facturas |

### 5.4 Órdenes de Venta (Requiere JWT + API Key)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/sales-orders/validate` | Validar orden sin guardar |
| POST | `/api/v1/sales-orders/single` | Crear orden individual |
| POST | `/api/v1/sales-orders/batch` | Crear lote de órdenes |

### 5.5 Comprobantes Contables (Requiere JWT + API Key)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/accounting-vouchers/validate` | Validar comprobante |
| POST | `/api/v1/accounting-vouchers/single` | Crear comprobante individual |
| POST | `/api/v1/accounting-vouchers/batch` | Crear lote de comprobantes |

### 5.6 Kardex - Inventario (Requiere JWT + API Key)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/kardex/validate-stock` | Validar disponibilidad de stock |

---

## 6. Modelos de Datos

### 6.1 Estructura de Factura

```json
{
  "invoice": {
    "consecutivo": 12345,
    "fecha_emision": "2025-02-04",
    "cliente_id": 100,
    "proveedor": {
      "nombre": "Cliente Ejemplo S.A.S",
      "identificacion": "900123456",
      "tipodocumento_id": 6,
      "vinculocomercial_id": 1,
      "telefonocelular": "3001234567",
      "contactoemail": "cliente@ejemplo.com",
      "pais_id": 1
    },
    "creadopor_id": 1,
    "valorinicial": 100000.00,
    "valorfinal": 119000.00,
    "formapago_id": 1,
    "afectar_inventario": true,
    "bodega_id": 1,
    "detalles": [
      {
        "codigointerno": "PROD001",
        "cantidad": 2,
        "valorunidad": 50000.00,
        "valortotal": 100000.00,
        "tasaimpuesto": 19.00,
        "valorimpuesto": 19000.00
      }
    ],
    "retenciones": [],
    "pagos": [
      {
        "metodopago_id": 1,
        "valor": 119000.00
      }
    ]
  }
}
```

### 6.2 Campos de Factura

#### Campos Requeridos

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `consecutivo` | int | Número único de factura |
| `fecha_emision` | date | Fecha de emisión (YYYY-MM-DD) |
| `cliente_id` | int | ID del cliente en ESuite |
| `proveedor` | object | Datos del tercero (ver 6.3) |
| `creadopor_id` | int | ID del usuario creador |
| `valorinicial` | decimal | Monto antes de descuentos |
| `valorfinal` | decimal | Monto total final |
| `formapago_id` | int | ID de la forma de pago |
| `detalles` | array | Líneas de la factura |

#### Campos Opcionales

| Campo | Tipo | Default | Descripción |
|-------|------|---------|-------------|
| `hora_emision` | time | null | Hora de emisión |
| `fecha_vencimiento` | date | null | Fecha de vencimiento |
| `plazodias` | int | null | Días de plazo |
| `bodega_id` | int | null | Almacén para inventario |
| `afectar_inventario` | bool | true | Deducir del inventario |
| `es_cotizacion` | bool | false | Es cotización (no afecta inventario) |
| `valordescuento` | decimal | 0 | Valor de descuento |
| `valoriva` | decimal | 0 | Valor del IVA |
| `retenciones` | array | [] | Retenciones fiscales |
| `pagos` | array | [] | Métodos de pago |

### 6.3 Estructura de Proveedor/Tercero

```json
{
  "nombre": "Nombre del Cliente",
  "identificacion": "900123456",
  "tipodocumento_id": 6,
  "vinculocomercial_id": 1,
  "telefonocelular": "3001234567",
  "contactoemail": "email@ejemplo.com",
  "pais_id": 1
}
```

#### Tipos de Documento (`tipodocumento_id`)

| ID | Tipo |
|----|------|
| 1 | Cédula de Ciudadanía |
| 2 | Cédula de Extranjería |
| 3 | Tarjeta de Identidad |
| 4 | Pasaporte |
| 5 | NIT |
| 6 | NIT Persona Natural |

### 6.4 Detalle de Factura

```json
{
  "codigointerno": "PROD001",
  "cantidad": 2.00,
  "valorunidad": 50000.00,
  "valortotal": 100000.00,
  "tasaimpuesto": 19.00,
  "valorimpuesto": 19000.00,
  "tasadescuento": 0.00,
  "valordescuento": 0.00
}
```

| Campo | Tipo | Requerido | Descripción |
|-------|------|-----------|-------------|
| `codigointerno` | string | Sí | Código del producto |
| `cantidad` | decimal | Sí | Cantidad (> 0) |
| `valorunidad` | decimal | Sí | Precio unitario |
| `valortotal` | decimal | Sí | Total de la línea |
| `tasaimpuesto` | decimal | No | Tasa de impuesto (0-100) |
| `valorimpuesto` | decimal | No | Valor del impuesto |
| `tasadescuento` | decimal | No | Tasa de descuento (0-100) |
| `valordescuento` | decimal | No | Valor del descuento |

### 6.5 Método de Pago

```json
{
  "metodopago_id": 1,
  "valor": 119000.00,
  "moneda_id": 1,
  "trm": 1.00,
  "referencia": "REF123",
  "banco_id": null,
  "numero_cheque": null
}
```

### 6.6 Retención Fiscal

```json
{
  "tiporetencion_id": 1,
  "baseretencion": 100000.00,
  "tasa_retencion": 2.5,
  "valorretencion": 2500.00,
  "subcuenta": "236515"
}
```

### 6.7 Validación de Stock (Kardex)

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

---

## 7. Manejo de Errores

### 7.1 Formato de Respuesta Estándar

**Respuesta Exitosa:**
```json
{
  "success": true,
  "message": "Operación completada exitosamente",
  "data": { ... }
}
```

**Respuesta con Error:**
```json
{
  "success": false,
  "message": "Descripción del error",
  "data": {
    "errors": [
      {
        "field": "detalles[0].codigointerno",
        "message": "Producto no encontrado en la base de datos",
        "code": "PRODUCT_NOT_FOUND"
      }
    ]
  }
}
```

### 7.2 Códigos HTTP

| Código | Significado | Acción Recomendada |
|--------|-------------|-------------------|
| **200** | Éxito | Procesar respuesta |
| **201** | Creado | Recurso creado exitosamente |
| **400** | Bad Request | Revisar datos enviados |
| **401** | No Autorizado | Renovar token o verificar API Key |
| **403** | Prohibido | Verificar permisos o IP |
| **404** | No Encontrado | Verificar ID o recurso |
| **429** | Rate Limit | Esperar y reintentar |
| **500** | Error Servidor | Contactar soporte |

### 7.3 Códigos de Error de Validación

| Código | Descripción | Solución |
|--------|-------------|----------|
| `PRODUCT_NOT_FOUND` | Producto no existe | Verificar código interno |
| `INSUFFICIENT_STOCK` | Stock insuficiente | Verificar disponibilidad |
| `INVALID_CLIENT` | Cliente no válido | Verificar cliente_id |
| `CONSECUTIVE_DUPLICATE` | Consecutivo duplicado | Usar número único |
| `INVALID_TAX` | Impuesto inválido | Verificar configuración |
| `INVALID_PAYMENT_METHOD` | Método de pago inválido | Verificar metodopago_id |
| `VALIDATION_ERROR` | Error de validación | Revisar campos requeridos |
| `PROCESSING_ERROR` | Error de procesamiento | Revisar datos y reintentar |

### 7.4 Error de Stock Insuficiente

```json
{
  "error": "INSUFFICIENT_STOCK",
  "message": "Stock insuficiente para el producto PROD001",
  "details": {
    "insumo_id": 123,
    "codigo": "PROD001",
    "nombre": "Producto Ejemplo",
    "requerido": 10.0,
    "disponible": 5.0
  }
}
```

---

## 8. Ejemplos Prácticos

### 8.1 Flujo Completo de Facturación

```bash
#!/bin/bash
# Script de ejemplo para facturación

API_URL="https://su-servidor:8000"
API_KEY="sk_micliente_abc123def456"

# 1. Obtener token
TOKEN=$(curl -s -X POST "$API_URL/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=usuario@ejemplo.com&password=mipassword" \
  | jq -r '.access_token')

echo "Token obtenido: ${TOKEN:0:20}..."

# 2. Validar stock antes de facturar
echo "Validando stock..."
curl -s -X POST "$API_URL/api/v1/kardex/validate-stock" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "bodega_id": 1,
    "items": [
      {"codigointerno": "PROD001", "cantidad": 2}
    ]
  }'

# 3. Validar factura
echo "Validando factura..."
VALIDATION=$(curl -s -X POST "$API_URL/api/v1/invoices/validate" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "invoice": {
      "consecutivo": 12345,
      "fecha_emision": "2025-02-04",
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
  }')

# Verificar si la validación fue exitosa
VALID=$(echo $VALIDATION | jq -r '.data.valid')

if [ "$VALID" = "true" ]; then
  echo "Validación exitosa. Procesando factura..."

  # 4. Procesar factura
  curl -s -X POST "$API_URL/api/v1/invoices/single" \
    -H "Authorization: Bearer $TOKEN" \
    -H "X-API-Key: $API_KEY" \
    -H "Content-Type: application/json" \
    -d '{
      "invoice": { ... mismo contenido ... }
    }'
else
  echo "Errores de validación:"
  echo $VALIDATION | jq '.data.errors'
fi
```

### 8.2 Procesamiento por Lotes

```bash
curl -X POST "$API_URL/api/v1/invoices/batch" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "batch_id": "BATCH-2025-001",
    "invoices": [
      {
        "consecutivo": 12346,
        "fecha_emision": "2025-02-04",
        ... más campos ...
      },
      {
        "consecutivo": 12347,
        "fecha_emision": "2025-02-04",
        ... más campos ...
      }
    ],
    "validate_only": false,
    "continue_on_error": true
  }'
```

**Respuesta de Lote:**
```json
{
  "success": true,
  "message": "Batch processed: 9 successful, 1 failed",
  "data": {
    "batch_id": "BATCH-2025-001",
    "total_invoices": 10,
    "successful_invoices": 9,
    "failed_invoices": 1,
    "processing_time_ms": 1523,
    "invoice_results": [
      {
        "external_id": 12346,
        "success": true,
        "esuite_invoice_id": 98765,
        "errors": [],
        "processing_time_ms": 150
      },
      {
        "external_id": 12347,
        "success": false,
        "esuite_invoice_id": null,
        "errors": [
          {
            "field": "detalles[0].codigointerno",
            "message": "Producto no encontrado",
            "code": "PRODUCT_NOT_FOUND"
          }
        ],
        "processing_time_ms": 45
      }
    ]
  }
}
```

### 8.3 Ejemplo en Python

```python
import requests
from datetime import datetime

class ESuiteAPI:
    def __init__(self, base_url, api_key):
        self.base_url = base_url
        self.api_key = api_key
        self.token = None

    def login(self, username, password):
        """Obtener token JWT"""
        response = requests.post(
            f"{self.base_url}/api/v1/auth/login",
            data={"username": username, "password": password}
        )
        response.raise_for_status()
        self.token = response.json()["access_token"]
        return self.token

    def _headers(self):
        """Headers de autenticación"""
        return {
            "Authorization": f"Bearer {self.token}",
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }

    def validate_invoice(self, invoice_data):
        """Validar factura sin guardar"""
        response = requests.post(
            f"{self.base_url}/api/v1/invoices/validate",
            headers=self._headers(),
            json={"invoice": invoice_data}
        )
        return response.json()

    def create_invoice(self, invoice_data):
        """Crear factura"""
        response = requests.post(
            f"{self.base_url}/api/v1/invoices/single",
            headers=self._headers(),
            json={"invoice": invoice_data}
        )
        return response.json()

    def validate_stock(self, bodega_id, items):
        """Validar disponibilidad de stock"""
        response = requests.post(
            f"{self.base_url}/api/v1/kardex/validate-stock",
            headers=self._headers(),
            json={"bodega_id": bodega_id, "items": items}
        )
        return response.json()

# Uso
api = ESuiteAPI("https://su-servidor:8000", "sk_micliente_abc123")
api.login("usuario@ejemplo.com", "password")

# Validar stock
stock = api.validate_stock(1, [
    {"codigointerno": "PROD001", "cantidad": 5}
])

if stock.get("valido"):
    # Crear factura
    invoice = {
        "consecutivo": 12345,
        "fecha_emision": datetime.now().strftime("%Y-%m-%d"),
        "cliente_id": 100,
        "proveedor": {
            "nombre": "Cliente",
            "identificacion": "900123456",
            "tipodocumento_id": 6,
            "vinculocomercial_id": 1,
            "pais_id": 1
        },
        "creadopor_id": 1,
        "valorinicial": 50000,
        "valorfinal": 59500,
        "formapago_id": 1,
        "bodega_id": 1,
        "detalles": [
            {
                "codigointerno": "PROD001",
                "cantidad": 5,
                "valorunidad": 10000,
                "valortotal": 50000
            }
        ]
    }

    result = api.create_invoice(invoice)
    print(f"Factura creada: {result}")
```

---

## 9. Mejores Prácticas

### 9.1 Autenticación

- Renovar el token JWT antes de que expire (cada 25-28 minutos)
- Almacenar el API Key de forma segura (variables de entorno)
- No incluir credenciales en el código fuente

### 9.2 Rate Limiting

```python
import time
from functools import wraps

def rate_limit_handler(max_retries=3, base_delay=1):
    """Decorator para manejar rate limiting"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                response = func(*args, **kwargs)
                if response.status_code == 429:
                    delay = base_delay * (2 ** attempt)
                    print(f"Rate limit alcanzado. Esperando {delay}s...")
                    time.sleep(delay)
                else:
                    return response
            return response
        return wrapper
    return decorator
```

### 9.3 Validación Previa

1. **Siempre validar antes de procesar**: Use `/validate` antes de `/single` o `/batch`
2. **Validar stock**: Use `/kardex/validate-stock` antes de facturar con inventario
3. **Verificar consecutivos**: Asegurar que no existan duplicados

### 9.4 Procesamiento por Lotes

- **Tamaño recomendado**: 20-30 documentos por lote
- **Usar `continue_on_error: true`**: Para procesar todos aunque algunos fallen
- **Implementar reintentos**: Para documentos fallidos

### 9.5 Manejo de Errores

```python
def process_with_retry(api, invoice, max_retries=3):
    """Procesar factura con reintentos"""
    for attempt in range(max_retries):
        try:
            result = api.create_invoice(invoice)
            if result["success"]:
                return result

            # Analizar errores
            errors = result.get("data", {}).get("errors", [])
            recoverable = any(e["code"] in ["TIMEOUT", "SERVER_ERROR"] for e in errors)

            if not recoverable:
                return result  # Error no recuperable

            time.sleep(2 ** attempt)
        except requests.exceptions.RequestException as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)

    return {"success": False, "message": "Max retries exceeded"}
```

### 9.6 Logging y Auditoría

- Registrar todas las solicitudes y respuestas
- Guardar IDs de ESuite para referencia cruzada
- Implementar trazabilidad de lotes

---

## 10. Preguntas Frecuentes

### ¿Cómo obtengo mi API Key?
Contacte al administrador del sistema ESuite. El API Key tiene el formato: `sk_{codigo_cliente}_{hash}`

### ¿Puedo usar la misma API Key desde múltiples ubicaciones?
Depende de la configuración. Si tiene restricción de IP, solo las IPs autorizadas pueden acceder.

### ¿Qué pasa si excedo el rate limit?
Recibirá un error 429. Espere al menos 60 segundos antes de reintentar.

### ¿Puedo anular una factura ya procesada?
La API no tiene endpoint de anulación. Debe realizarse directamente en ESuite.

### ¿Los consecutivos deben ser únicos?
Sí, cada consecutivo debe ser único por cliente. Usar el mismo consecutivo resultará en error de duplicado.

### ¿Cómo manejo productos que no existen?
Debe crear el producto en ESuite primero. La API no crea productos automáticamente.

### ¿Puedo enviar facturas con fecha anterior?
Sí, pero asegúrese de que cumpla con las políticas contables de su empresa.

### ¿Qué timezone usa la API?
La API usa UTC. Convierta las fechas/horas según su zona horaria local.

---

## Soporte

Para asistencia técnica, contacte a su administrador de ESuite o al equipo de soporte.

**Información a proporcionar en caso de error:**
- Fecha y hora de la solicitud
- Endpoint utilizado
- Código de respuesta HTTP
- Mensaje de error completo
- ID de lote (si aplica)

---

**Versión del documento**: 1.0.0
**Fecha**: Febrero 2025