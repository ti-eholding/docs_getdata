# ESuite GetData API - Endpoints Documentation

This document provides comprehensive documentation for all Invoice and Batch endpoints in the ESuite GetData API.

## Table of Contents

1. [Authentication](#authentication)
2. [Invoice Endpoints](#invoice-endpoints)
3. [Batch Management Endpoints](#batch-management-endpoints)
4. [Data Models](#data-models)
5. [Response Format](#response-format)
6. [Error Handling](#error-handling)
7. [Rate Limiting](#rate-limiting)
8. [Examples](#examples)

## Authentication

All endpoints require API Key authentication via the `X-API-Key` header:

```bash
curl -H "X-API-Key: your-api-key-here" \
     -H "Content-Type: application/json" \
     https://api.example.com/api/v1/invoices/single
```

## Invoice Endpoints

### 1. Invoice Validation

**POST** `/api/v1/invoices/validate`

Validates invoice data without saving it to the database.

#### Request Headers
```
Content-Type: application/json
X-API-Key: {your-api-key}
```

#### Request Body (Raw JSON)
```json
{
  "invoice": {
    "consecutivo": 1,
    "fecha_emision": "2024-01-15",
    "hora_emision": "10:30:00",
    "fecha_vencimiento": "2024-02-15",
    "cliente_id": 123,
    "valorinicial": 1000000,
    "valordescuento": 50000,
    "valoriva": 152000,
    "valorfinal": 1102000,
    "formapago_id": 1,
    "modalidadpago_id": 1,
    "tipoventa_id": 1,
    "trm": 1,
    "dianenviado": true,
    "diantrackid": "abc123456789",
    "diancufe": "cufe123456789",
    "detalles": [
      {
        "insumo_id": 456,
        "cantidad": 2,
        "valorunidad": 500000,
        "valortotal": 1000000,
        "tasadescuento": 5,
        "valordescuento": 50000,
        "tasaimpuesto": 19,
        "valorimpuesto": 152000,
        "subcuenta_venta": "4135001"
      }
    ],
    "metodos_pago": [
      {
        "metodopago_id": 1,
        "valor": 1102000,
        "moneda_id": 1,
        "trm": 1,
        "referencia": "PAY123456"
      }
    ],
    "retenciones": [
      {
        "tiporetencion_id": 1,
        "baseretencion": 1000000,
        "tasa_retencion": 2.5,
        "valorretencion": 25000,
        "subcuenta": "2365001",
        "codigo_dian": "01"
      }
    ]
  },
  "validate_client": true,
  "validate_products": true,
  "validate_serials": true,
  "validate_calculations": true
}
```

#### Request Body (Base64 Encoded)
```json
{
  "encoded_data": {
    "data": "eyJpbnZvaWNlIjp7ImNvbnNlY3V0aXZvIjoiRjAwMS0wMDAwMDAwMSIsImZlY2hhX2VtaXNpb24iOiIyMDI0LTAxLTE1IiwiaG9yYV9lbWlzaW9uIjoiMTA6MzA6MDAiLCJmZWNoYV92ZW5jaW1pZW50byI6IjIwMjQtMDItMTUiLCJjbGllbnRlX2lkIjoxMjMsInZhbG9yaW5pY2lhbCI6MTAwMDAwMCwidmFsb3JkZXNjdWVudG8iOjUwMDAwLCJ2YWxvcml2YSI6MTUyMDAwLCJ2YWxvcmZpbmFsIjoxMTAyMDAwLCJmb3JtYXBhZ29faWQiOjEsIm1vZGFsaWRhZHBhZ29faWQiOjEsInRpcG92ZW50YV9pZCI6MSwidHJtIjoxLCJkaWFuZW52aWFkbyI6dHJ1ZX19",
    "encoding": "utf-8"
  }
}
```

#### Response
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "invoice_id": "F001-00000001",
    "data_format": "raw"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 2. Process Single Invoice

**POST** `/api/v1/invoices/single`

Processes and saves a single invoice to the database.

#### Request Body (Raw JSON)
```json
{
  "consecutivo": 1,
  "fecha_emision": "2024-01-15",
  "hora_emision": "10:30:00",
  "fecha_vencimiento": "2024-02-15",
  "cliente_id": 123,
  "valorinicial": 1000000,
  "valordescuento": 50000,
  "valoriva": 152000,
  "valorfinal": 1102000,
  "formapago_id": 1,
  "modalidadpago_id": 1,
  "tipoventa_id": 1,
  "trm": 1,
  "dianenviado": true,
  "diantrackid": "abc123456789",
  "diancufe": "cufe123456789",
  "detalles": [
    {
      "insumo_id": 456,
      "cantidad": 2,
      "valorunidad": 500000,
      "valortotal": 1000000,
      "tasadescuento": 5,
      "valordescuento": 50000,
      "tasaimpuesto": 19,
      "valorimpuesto": 152000,
      "subcuenta_venta": "4135001"
    }
  ],
  "metodos_pago": [
    {
      "metodopago_id": 1,
      "valor": 1102000,
      "moneda_id": 1,
      "trm": 1,
      "referencia": "PAY123456"
    }
  ],
  "observaciones": "Factura de prueba",
  "external_reference": "POS-12345",
  "pos_terminal_id": "TERM-001"
}
```

#### Response
```json
{
  "success": true,
  "message": "Invoice processed successfully",
  "data": {
    "external_id": "F001-00000001",
    "success": true,
    "esuite_invoice_id": 987654,
    "errors": null,
    "warnings": null,
    "processing_time_ms": 150,
    "data_format": "raw"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 3. Process Invoice Batch

**POST** `/api/v1/invoices/batch`

Processes multiple invoices in a single batch.

#### Request Body
```json
{
  "batch_id": "BATCH-2024-0001",
  "client_reference": "POS-BATCH-001",
  "validate_only": false,
  "continue_on_error": true,
  "invoices": [
    {
      "consecutivo": 1,
      "fecha_emision": "2024-01-15",
      "cliente_id": 123,
      "valorinicial": 1000000,
      "valordescuento": 0,
      "valoriva": 190000,
      "valorfinal": 1190000,
      "formapago_id": 1,
      "modalidadpago_id": 1,
      "dianenviado": true,
      "detalles": [
        {
          "insumo_id": 456,
          "cantidad": 1,
          "valorunidad": 1000000,
          "valortotal": 1000000,
          "tasaimpuesto": 19,
          "valorimpuesto": 190000
        }
      ],
      "metodos_pago": [
        {
          "metodopago_id": 1,
          "valor": 1190000
        }
      ]
    },
    {
      "consecutivo": 2,
      "fecha_emision": "2024-01-15",
      "cliente_id": 124,
      "valorinicial": 500000,
      "valordescuento": 0,
      "valoriva": 95000,
      "valorfinal": 595000,
      "formapago_id": 1,
      "modalidadpago_id": 1,
      "dianenviado": true,
      "detalles": [
        {
          "insumo_id": 457,
          "cantidad": 1,
          "valorunidad": 500000,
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
    }
  ]
}
```

#### Response
```json
{
  "success": true,
  "message": "Batch processed: 2 successful, 0 failed",
  "data": {
    "batch_id": "BATCH-2024-0001",
    "total_invoices": 2,
    "successful_invoices": 2,
    "failed_invoices": 0,
    "processing_time_ms": 350,
    "invoice_results": [
      {
        "external_id": "F001-00000001",
        "success": true,
        "esuite_invoice_id": 987654,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 150
      },
      {
        "external_id": "F001-00000002",
        "success": true,
        "esuite_invoice_id": 987655,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 140
      }
    ],
    "warnings": null,
    "data_format": "raw"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 4. Check DIAN Status

**GET** `/api/v1/invoices/check-dian-status/{consecutive}`

Checks the DIAN submission status for a specific invoice.

#### Parameters
- `consecutive` (path parameter): Invoice consecutive number

#### Response
```json
{
  "success": true,
  "message": "Invoice found in DIAN",
  "data": {
    "consecutivo": 1,
    "dian_sent": true,
    "track_id": "abc123456789",
    "cufe": "cufe123456789",
    "qr_data": "https://catalogo-vpfe.dian.gov.co/document/...",
    "created_at": "2024-01-15T10:30:00Z",
    "needs_dian_submission": false
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 5. Base64 Specific Endpoints

These endpoints are dedicated to handling base64 encoded data:

- **POST** `/api/v1/invoices/validate-base64` - Validate base64 encoded invoice
- **POST** `/api/v1/invoices/single-base64` - Process single base64 encoded invoice
- **POST** `/api/v1/invoices/batch-base64` - Process base64 encoded batch

All endpoints accept the same request format with base64 encoded data and return identical responses to their non-base64 counterparts.

## Batch Management Endpoints

### 1. List Batches

**GET** `/api/v1/batches/`

Lists all invoice batches for the authenticated client.

#### Query Parameters
- `limit` (optional, default: 50): Number of batches to return (1-200)
- `offset` (optional, default: 0): Number of batches to skip
- `status_filter` (optional): Filter by batch status (`processing`, `completed`, `failed`)
- `date_from` (optional): Filter batches from this date (ISO 8601 format)
- `date_to` (optional): Filter batches to this date (ISO 8601 format)

#### Example Request
```bash
GET /api/v1/batches/?limit=10&offset=0&status_filter=completed&date_from=2024-01-01T00:00:00Z
```

#### Response
```json
{
  "success": true,
  "message": "Found 10 batches",
  "data": {
    "batches": [
      {
        "batch_id": "BATCH-2024-0001",
        "status": "completed",
        "total_invoices": 50,
        "processed_invoices": 50,
        "successful_invoices": 48,
        "failed_invoices": 2,
        "started_at": "2024-01-15T09:00:00Z",
        "completed_at": "2024-01-15T09:05:00Z",
        "error_details": null
      }
    ],
    "pagination": {
      "total": 25,
      "limit": 10,
      "offset": 0,
      "has_more": true
    }
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 2. Get Batch Details

**GET** `/api/v1/batches/{batch_id}`

Gets detailed information about a specific batch.

#### Query Parameters
- `include_invoices` (optional, default: false): Include individual invoice details

#### Example Request
```bash
GET /api/v1/batches/BATCH-2024-0001?include_invoices=true
```

#### Response
```json
{
  "success": true,
  "message": "Batch details retrieved",
  "data": {
    "batch_id": "BATCH-2024-0001",
    "status": "completed",
    "total_invoices": 2,
    "processed_invoices": 2,
    "successful_invoices": 2,
    "failed_invoices": 0,
    "started_at": "2024-01-15T09:00:00Z",
    "completed_at": "2024-01-15T09:01:30Z",
    "error_details": null,
    "invoice_details": [
      {
        "external_id": "F001-00000001",
        "esuite_id": 987654,
        "status": "success",
        "error_message": null,
        "processing_time_ms": 150,
        "processed_at": "2024-01-15T09:00:30Z"
      },
      {
        "external_id": "F001-00000002",
        "esuite_id": 987655,
        "status": "success",
        "error_message": null,
        "processing_time_ms": 140,
        "processed_at": "2024-01-15T09:01:00Z"
      }
    ]
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 3. Get Batch Summary

**GET** `/api/v1/batches/{batch_id}/summary`

Gets summary statistics for a specific batch.

#### Response
```json
{
  "success": true,
  "message": "Batch summary retrieved",
  "data": {
    "batch_id": "BATCH-2024-0001",
    "status": "completed",
    "started_at": "2024-01-15T09:00:00Z",
    "completed_at": "2024-01-15T09:01:30Z",
    "duration_ms": 90000,
    "totals": {
      "expected_invoices": 2,
      "processed_invoices": 2,
      "successful_invoices": 2,
      "failed_invoices": 0,
      "success_rate": 100.0
    },
    "performance": {
      "avg_processing_time_ms": 145.0,
      "min_processing_time_ms": 140,
      "max_processing_time_ms": 150,
      "throughput_per_second": 0.02
    }
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 4. Delete Batch

**DELETE** `/api/v1/batches/{batch_id}`

Deletes batch records for cleanup purposes.

#### Response
```json
{
  "success": true,
  "message": "Batch BATCH-2024-0001 deleted successfully",
  "data": {
    "batch_id": "BATCH-2024-0001",
    "deleted_invoice_logs": 2
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Data Models

### Invoice Detail
```json
{
  "insumo_id": 456,
  "cantidad": 2.0,
  "valorunidad": 500000.0,
  "valortotal": 1000000.0,
  "tasadescuento": 5.0,
  "valordescuento": 50000.0,
  "tasaimpuesto": 19.0,
  "valorimpuesto": 152000.0,
  "impuestos": [
    {
      "tipo": "IVA",
      "base": 950000,
      "tasa": 19.0,
      "valor": 152000
    }
  ],
  "subcuenta_venta": "4135001"
}
```

### Payment Method
```json
{
  "metodopago_id": 1,
  "valor": 1102000.0,
  "moneda_id": 1,
  "trm": 1.0,
  "referencia": "PAY123456",
  "banco_id": 10,
  "numero_cheque": "CHK001"
}
```

### Tax Retention
```json
{
  "tiporetencion_id": 1,
  "baseretencion": 1000000.0,
  "tasa_retencion": 2.5,
  "valorretencion": 25000.0,
  "subcuenta": "2365001",
  "codigo_dian": "01"
}
```

### Base64 Data Format
```json
{
  "data": "eyJjb25zZWN1dGl2byI6IkYwMDEtMDAwMDAwMDEiLCJmZWNoYV9lbWlzaW9uIjoiMjAyNC0wMS0xNSJ9",
  "encoding": "utf-8"
}
```

## Response Format

All API responses follow this standard format:

### Success Response
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": { /* response data */ },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Error Response
```json
{
  "success": false,
  "message": "Error description",
  "errors": ["Detailed error message 1", "Detailed error message 2"],
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Validation Error Response
```json
{
  "success": false,
  "message": "Validation failed with 2 errors",
  "data": {
    "valid": false,
    "errors": [
      {
        "field": "cliente_id",
        "message": "Client does not exist",
        "code": "CLIENT_NOT_FOUND"
      },
      {
        "field": "detalles[0].insumo_id",
        "message": "Product not found",
        "code": "PRODUCT_NOT_FOUND"
      }
    ],
    "invoice_id": "F001-00000001"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Error Handling

### Common HTTP Status Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Success |
| 400 | Bad Request - Invalid data format or validation errors |
| 401 | Unauthorized - Invalid or missing API key |
| 404 | Not Found - Resource doesn't exist |
| 429 | Too Many Requests - Rate limit exceeded |
| 500 | Internal Server Error - Server-side error |

### Common Error Codes

| Error Code | Description |
|------------|-------------|
| `VALIDATION_ERROR` | Data validation failed |
| `CLIENT_NOT_FOUND` | Client ID doesn't exist |
| `PRODUCT_NOT_FOUND` | Product/Insumo ID doesn't exist |
| `DUPLICATE_CONSECUTIVE` | Invoice consecutive already exists |
| `CALCULATION_ERROR` | Mathematical calculation doesn't match |
| `DIAN_ERROR` | DIAN submission error |
| `DATABASE_ERROR` | Database operation failed |
| `RATE_LIMIT_EXCEEDED` | API rate limit exceeded |

## Rate Limiting

API calls are subject to rate limiting based on your client configuration:

### Rate Limit Headers
```
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1609459200
```

### Rate Limit Exceeded Response
```json
{
  "success": false,
  "message": "Rate limit exceeded",
  "retry_after": 60,
  "limit": 1000,
  "window": 3600,
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Examples

### Complete cURL Examples

#### 1. Validate Invoice
```bash
curl -X POST "https://api.example.com/api/v1/invoices/validate" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key-here" \
  -d '{
    "invoice": {
      "consecutivo": 1,
      "fecha_emision": "2024-01-15",
      "cliente_id": 123,
      "valorinicial": 1000000,
      "valordescuento": 0,
      "valoriva": 190000,
      "valorfinal": 1190000,
      "formapago_id": 1,
      "modalidadpago_id": 1,
      "dianenviado": true,
      "detalles": [{
        "insumo_id": 456,
        "cantidad": 1,
        "valorunidad": 1000000,
        "valortotal": 1000000,
        "tasaimpuesto": 19,
        "valorimpuesto": 190000
      }],
      "metodos_pago": [{
        "metodopago_id": 1,
        "valor": 1190000
      }]
    }
  }'
```

#### 2. Process Single Invoice
```bash
curl -X POST "https://api.example.com/api/v1/invoices/single" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key-here" \
  -d '{
    "consecutivo": 1,
    "fecha_emision": "2024-01-15",
    "cliente_id": 123,
    "valorinicial": 1000000,
    "valordescuento": 0,
    "valoriva": 190000,
    "valorfinal": 1190000,
    "formapago_id": 1,
    "modalidadpago_id": 1,
    "dianenviado": true,
    "detalles": [{
      "insumo_id": 456,
      "cantidad": 1,
      "valorunidad": 1000000,
      "valortotal": 1000000,
      "tasaimpuesto": 19,
      "valorimpuesto": 190000
    }],
    "metodos_pago": [{
      "metodopago_id": 1,
      "valor": 1190000
    }]
  }'
```

#### 3. Process Batch
```bash
curl -X POST "https://api.example.com/api/v1/invoices/batch" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key-here" \
  -d '{
    "batch_id": "BATCH-2024-0001",
    "validate_only": false,
    "continue_on_error": true,
    "invoices": [{
      "consecutivo": 1,
      "fecha_emision": "2024-01-15",
      "cliente_id": 123,
      "valorinicial": 1000000,
      "valordescuento": 0,
      "valoriva": 190000,
      "valorfinal": 1190000,
      "formapago_id": 1,
      "modalidadpago_id": 1,
      "dianenviado": true,
      "detalles": [{
        "insumo_id": 456,
        "cantidad": 1,
        "valorunidad": 1000000,
        "valortotal": 1000000,
        "tasaimpuesto": 19,
        "valorimpuesto": 190000
      }],
      "metodos_pago": [{
        "metodopago_id": 1,
        "valor": 1190000
      }]
    }]
  }'
```

#### 4. List Batches
```bash
curl -X GET "https://api.example.com/api/v1/batches/?limit=10&status_filter=completed" \
  -H "X-API-Key: your-api-key-here"
```

#### 5. Get Batch Details
```bash
curl -X GET "https://api.example.com/api/v1/batches/BATCH-2024-0001?include_invoices=true" \
  -H "X-API-Key: your-api-key-here"
```

#### 6. Check DIAN Status
```bash
curl -X GET "https://api.example.com/api/v1/invoices/check-dian-status/F001-00000001" \
  -H "X-API-Key: your-api-key-here"
```

### Python Examples

#### Using requests library
```python
import requests
import json

# Configuration
API_BASE_URL = "https://api.example.com/api/v1"
API_KEY = "your-api-key-here"

headers = {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY
}

# Example: Process single invoice
invoice_data = {
    "consecutivo": 1,
    "fecha_emision": "2024-01-15",
    "cliente_id": 123,
    "valorinicial": 1000000,
    "valordescuento": 0,
    "valoriva": 190000,
    "valorfinal": 1190000,
    "formapago_id": 1,
    "modalidadpago_id": 1,
    "dianenviado": True,
    "detalles": [{
        "insumo_id": 456,
        "cantidad": 1,
        "valorunidad": 1000000,
        "valortotal": 1000000,
        "tasaimpuesto": 19,
        "valorimpuesto": 190000
    }],
    "metodos_pago": [{
        "metodopago_id": 1,
        "valor": 1190000
    }]
}

response = requests.post(
    f"{API_BASE_URL}/invoices/single",
    headers=headers,
    json=invoice_data
)

if response.status_code == 200:
    result = response.json()
    print(f"Success: {result['success']}")
    print(f"Message: {result['message']}")
    if result['success']:
        print(f"ESuite Invoice ID: {result['data']['esuite_invoice_id']}")
else:
    print(f"Error: {response.status_code} - {response.text}")
```

### JavaScript/Node.js Examples

```javascript
const axios = require('axios');

const API_BASE_URL = 'https://api.example.com/api/v1';
const API_KEY = 'your-api-key-here';

const headers = {
    'Content-Type': 'application/json',
    'X-API-Key': API_KEY
};

// Example: Process batch of invoices
const batchData = {
    batch_id: 'BATCH-2024-0001',
    validate_only: false,
    continue_on_error: true,
    invoices: [
        {
            consecutivo: 'F001-00000001',
            fecha_emision: '2024-01-15',
            cliente_id: 123,
            valorinicial: 1000000,
            valordescuento: 0,
            valoriva: 190000,
            valorfinal: 1190000,
            formapago_id: 1,
            modalidadpago_id: 1,
            dianenviado: true,
            detalles: [{
                insumo_id: 456,
                cantidad: 1,
                valorunidad: 1000000,
                valortotal: 1000000,
                tasaimpuesto: 19,
                valorimpuesto: 190000
            }],
            metodos_pago: [{
                metodopago_id: 1,
                valor: 1190000
            }]
        }
    ]
};

async function processBatch() {
    try {
        const response = await axios.post(
            `${API_BASE_URL}/invoices/batch`,
            batchData,
            { headers }
        );

        console.log('Success:', response.data.success);
        console.log('Message:', response.data.message);
        console.log('Processed invoices:', response.data.data.successful_invoices);
        console.log('Failed invoices:', response.data.data.failed_invoices);

    } catch (error) {
        console.error('Error:', error.response?.status, error.response?.data);
    }
}

processBatch();
```

## Notes

- All datetime values should be in ISO 8601 format
- Decimal values for monetary amounts should have up to 2 decimal places
- The API supports both raw JSON data and base64 encoded data for enhanced security
- Batch processing supports up to 100 invoices per batch
- All endpoints implement proper error handling and return structured error messages
- Rate limiting is applied per client and can be configured per API key