# Ejemplos de Integración - ESuite GetData API

**Fecha:** 17 de septiembre de 2025
**Propósito:** Ejemplos prácticos para integración con puntos de venta

## Ejemplos de Peticiones HTTP

### 1. Validar Factura (Sin Guardar)

```http
POST /api/v1/invoices/validate
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "invoice": {
    "consecutivo": "FV001-12345",
    "fecha_emision": "2025-09-17",
    "hora_emision": "14:30:00",
    "fecha_vencimiento": "2025-10-17",
    "cliente_id": 123,
    "valorinicial": 100000.00,
    "valordescuento": 5000.00,
    "valoriva": 18050.00,
    "valorfinal": 113050.00,
    "totalbruto": 95000.00,
    "formapago_id": 1,
    "modalidadpago_id": 2,
    "tipoventa_id": 1,
    "trm": 1.00,
    "clienteserialfacturas_id": 1,
    "dianenviado": true,
    "diancufe": "abc123def456789012345678901234567890abcdef",
    "diantrackid": "TRACK-123-456-789",
    "diandataqr": "NumFac=FV001-12345|FecFac=20250917|HorFac=14:30:00|NitFac=900123456|DocAdq=123456789|ValFac=113050.00|ValIva=18050.00|ValOtroIm=0.00|ValTolFac=113050.00|CUFE=abc123def456...",
    "detalles": [
      {
        "insumo_id": 456,
        "cantidad": 2,
        "valorunidad": 50000.00,
        "valortotal": 100000.00,
        "tasadescuento": 5.00,
        "valordescuento": 5000.00,
        "tasaimpuesto": 19.00,
        "valorimpuesto": 18050.00,
        "subcuenta_venta": "41359501",
        "impuestos": [
          {
            "impuesto_id": 1,
            "codigo_dian": "01",
            "base_impuesto": 95000.00,
            "tasa_impuesto": 19.00,
            "valor_impuesto": 18050.00
          }
        ]
      }
    ],
    "metodos_pago": [
      {
        "metodopago_id": 1,
        "valor": 113050.00,
        "moneda_id": 1,
        "trm": 1.00,
        "referencia": "EFECTIVO-001"
      }
    ],
    "retenciones": [
      {
        "tiporetencion_id": 1,
        "baseretencion": 95000.00,
        "tasa_retencion": 3.00,
        "valorretencion": 2850.00,
        "subcuenta": "23651501",
        "codigo_dian": "06"
      }
    ],
    "observaciones": "Factura generada desde POS externo"
  },
  "validate_client": true,
  "validate_products": true,
  "validate_serials": true,
  "validate_calculations": true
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
    "invoice_id": "FV001-12345"
  },
  "timestamp": "2025-09-17T14:30:00.000Z"
}
```

**Respuesta con Errores:**
```json
{
  "success": false,
  "message": "Validation failed with 2 errors",
  "data": {
    "valid": false,
    "errors": [
      {
        "field": "cliente_id",
        "message": "Client 999 not found",
        "code": "CLIENT_NOT_FOUND"
      },
      {
        "field": "detalles.insumo_id",
        "message": "Product 456 not found",
        "code": "PRODUCT_NOT_FOUND"
      }
    ],
    "invoice_id": "FV001-12345"
  },
  "timestamp": "2025-09-17T14:30:00.000Z"
}
```

### 2. Procesar Factura Individual

```http
POST /api/v1/invoices/single
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "consecutivo": "FV001-12346",
  "fecha_emision": "2025-09-17",
  "cliente_id": 123,
  "valorinicial": 50000.00,
  "valordescuento": 0.00,
  "valoriva": 9500.00,
  "valorfinal": 59500.00,
  "formapago_id": 2,
  "modalidadpago_id": 1,
  "dianenviado": true,
  "diancufe": "def789abc123456789012345678901234567890def",
  "detalles": [
    {
      "insumo_id": 789,
      "cantidad": 1,
      "valorunidad": 50000.00,
      "valortotal": 50000.00,
      "tasaimpuesto": 19.00,
      "valorimpuesto": 9500.00
    }
  ],
  "metodos_pago": [
    {
      "metodopago_id": 2,
      "valor": 59500.00,
      "referencia": "TARJETA-VISA-1234"
    }
  ]
}
```

**Respuesta Exitosa:**
```json
{
  "success": true,
  "message": "Invoice processed successfully",
  "data": {
    "external_id": "FV001-12346",
    "success": true,
    "esuite_invoice_id": 98765,
    "errors": null,
    "warnings": null,
    "processing_time_ms": 250
  },
  "timestamp": "2025-09-17T14:35:00.000Z"
}
```

### 3. Procesar Lote de Facturas

```http
POST /api/v1/invoices/batch
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "batch_id": "BATCH_20250917_001",
  "client_reference": "CIERRE_DIARIO_POS_001",
  "validate_only": false,
  "continue_on_error": true,
  "invoices": [
    {
      "consecutivo": "FV001-12347",
      "fecha_emision": "2025-09-17",
      "cliente_id": 123,
      "valorinicial": 25000.00,
      "valoriva": 4750.00,
      "valorfinal": 29750.00,
      "formapago_id": 1,
      "modalidadpago_id": 2,
      "dianenviado": true,
      "detalles": [
        {
          "insumo_id": 101,
          "cantidad": 1,
          "valorunidad": 25000.00,
          "valortotal": 25000.00,
          "tasaimpuesto": 19.00,
          "valorimpuesto": 4750.00
        }
      ],
      "metodos_pago": [
        {
          "metodopago_id": 1,
          "valor": 29750.00
        }
      ]
    },
    {
      "consecutivo": "FV001-12348",
      "fecha_emision": "2025-09-17",
      "cliente_id": 124,
      "valorinicial": 75000.00,
      "valoriva": 14250.00,
      "valorfinal": 89250.00,
      "formapago_id": 2,
      "modalidadpago_id": 1,
      "dianenviado": false,
      "detalles": [
        {
          "insumo_id": 102,
          "cantidad": 3,
          "valorunidad": 25000.00,
          "valortotal": 75000.00,
          "tasaimpuesto": 19.00,
          "valorimpuesto": 14250.00
        }
      ],
      "metodos_pago": [
        {
          "metodopago_id": 2,
          "valor": 89250.00
        }
      ]
    }
  ]
}
```

**Respuesta Lote:**
```json
{
  "success": true,
  "message": "Batch processed: 2 successful, 0 failed",
  "data": {
    "batch_id": "BATCH_20250917_001",
    "total_invoices": 2,
    "successful_invoices": 2,
    "failed_invoices": 0,
    "processing_time_ms": 450,
    "invoice_results": [
      {
        "external_id": "FV001-12347",
        "success": true,
        "esuite_invoice_id": 98766,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 180
      },
      {
        "external_id": "FV001-12348",
        "success": true,
        "esuite_invoice_id": 98767,
        "errors": null,
        "warnings": ["Invoice not submitted to DIAN - requires manual submission"],
        "processing_time_ms": 220
      }
    ],
    "warnings": null
  },
  "timestamp": "2025-09-17T14:40:00.000Z"
}
```

### 4. Consultar Estado DIAN

```http
GET /api/v1/invoices/check-dian-status/FV001-12346
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Invoice found in DIAN",
  "data": {
    "consecutivo": "FV001-12346",
    "dian_sent": true,
    "track_id": "TRACK-123-456-789",
    "cufe": "def789abc123456789012345678901234567890def",
    "qr_data": "NumFac=FV001-12346|FecFac=20250917|...",
    "created_at": "2025-09-17T14:35:00.000Z",
    "needs_dian_submission": false
  },
  "timestamp": "2025-09-17T14:45:00.000Z"
}
```

### 5. Validar Factura con Datos Base64

```http
POST /api/v1/invoices/validate-base64
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "data": "eyJpbnZvaWNlIjogeyJjb25zZWN1dGl2byI6ICJGVjAwMS0xMjM0NSIsICJmZWNoYV9lbWlzaW9uIjogIjIwMjUtMDktMTciLCAiY2xpZW50ZV9pZCI6IDEyMywgInZhbG9yaW5pY2lhbCI6IDEwMDAwMC4wLCAidmFsb3JpdmEiOiAxOTAwMC4wLCAidmFsb3JmaW5hbCI6IDExOTAwMC4wLCAiZm9ybWFwYWdvX2lkIjogMSwgIm1vZGFsaWRhZHBhZ29faWQiOiAyLCAiZGlhbmVudmlhZG8iOiB0cnVlLCAiZGV0YWxsZXMiOiBbeyJpbnN1bW9faWQiOiA0NTYsICJjYW50aWRhZCI6IDEsICJ2YWxvcnVuaWRhZCI6IDEwMDAwMC4wLCAidmFsb3J0b3RhbCI6IDEwMDAwMC4wLCAidGFzYWltcHVlc3RvIjogMTkuMCwgInZhbG9yaW1wdWVzdG8iOiAxOTAwMC4wfV0sICJtZXRvZG9zX3BhZ28iOiBbeyJtZXRvZG9wYWdvX2lkIjogMSwgInZhbG9yIjogMTE5MDAwLjB9XX0sICJ2YWxpZGF0ZV9jbGllbnQiOiB0cnVlLCAidmFsaWRhdGVfcHJvZHVjdHMiOiB0cnVlLCAidmFsaWRhdGVfc2VyaWFscyI6IHRydWUsICJ2YWxpZGF0ZV9jYWxjdWxhdGlvbnMiOiB0cnVlfQ==",
  "encoding": "utf-8"
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "invoice_id": "FV001-12345",
    "data_format": "base64"
  },
  "timestamp": "2025-09-21T14:30:00.000Z"
}
```

### 6. Procesar Factura Individual con Base64

```http
POST /api/v1/invoices/single-base64
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "data": "eyJjb25zZWN1dGl2byI6ICJGVjAwMS0xMjM0NiIsICJmZWNoYV9lbWlzaW9uIjogIjIwMjUtMDktMTciLCAiY2xpZW50ZV9pZCI6IDEyMywgInZhbG9yaW5pY2lhbCI6IDUwMDAwLjAwLCAidmFsb3JpdmEiOiA5NTAwLjAwLCAidmFsb3JmaW5hbCI6IDU5NTAwLjAwLCAiZm9ybWFwYWdvX2lkIjogMiwgIm1vZGFsaWRhZHBhZ29faWQiOiAxLCAiZGlhbmVudmlhZG8iOiB0cnVlLCAiZGV0YWxsZXMiOiBbeyJpbnN1bW9faWQiOiA3ODksICJjYW50aWRhZCI6IDEsICJ2YWxvcnVuaWRhZCI6IDUwMDAwLjAwLCAidmFsb3J0b3RhbCI6IDUwMDAwLjAwLCAidGFzYWltcHVlc3RvIjogMTkuMDAsICJ2YWxvcmltcHVlc3RvIjogOTUwMC4wMH1dLCAibWV0b2Rvc19wYWdvIjogW3sibWV0b2RvcGFnb19pZCI6IDIsICJ2YWxvciI6IDU5NTAwLjAwfV19",
  "encoding": "utf-8"
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Invoice processed successfully",
  "data": {
    "external_id": "FV001-12346",
    "success": true,
    "esuite_invoice_id": 98765,
    "errors": null,
    "warnings": null,
    "processing_time_ms": 250,
    "data_format": "base64"
  },
  "timestamp": "2025-09-21T14:35:00.000Z"
}
```

### 7. Procesar Lote con Base64

```http
POST /api/v1/invoices/batch-base64
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "data": "eyJiYXRjaF9pZCI6ICJCQVRDSF8yMDI1MDkxN19CQVNFNjQiLCAiY2xpZW50X3JlZmVyZW5jZSI6ICJDSUVSUkVfRElBUklPX1BPU19CQVM2NCIsICJ2YWxpZGF0ZV9vbmx5IjogZmFsc2UsICJjb250aW51ZV9vbl9lcnJvciI6IHRydWUsICJpbnZvaWNlcyI6IFt7ImNvbnNlY3V0aXZvIjogIkZWMDAxLTEyMzQ3IiwgImZlY2hhX2VtaXNpb24iOiAiMjAyNS0wOS0xNyIsICJjbGllbnRlX2lkIjogMTIzLCAidmFsb3JpbmljaWFsIjogMjUwMDAuMDAsICJ2YWxvcml2YSI6IDQ3NTAuMDAsICJ2YWxvcmZpbmFsIjogMjk3NTAuMDAsICJmb3JtYXBhZ29faWQiOiAxLCAibW9kYWxpZGFkcGFnb19pZCI6IDIsICJkaWFuZW52aWFkbyI6IHRydWUsICJkZXRhbGxlcyI6IFt7Imluc3Vtb19pZCI6IDEwMSwgImNhbnRpZGFkIjogMSwgInZhbG9ydW5pZGFkIjogMjUwMDAuMDAsICJ2YWxvcnRvdGFsIjogMjUwMDAuMDAsICJ0YXNhaW1wdWVzdG8iOiAxOS4wLCAidmFsb3JpbXB1ZXN0byI6IDQ3NTAuMDB9XSwgIm1ldG9kb3NfcGFnbyI6IFt7Im1ldG9kb3BhZ29faWQiOiAxLCAidmFsb3IiOiAyOTc1MC4wMH1dfSwgeyJjb25zZWN1dGl2byI6ICJGVjAwMS0xMjM0OCIsICJmZWNoYV9lbWlzaW9uIjogIjIwMjUtMDktMTciLCAiY2xpZW50ZV9pZCI6IDEyNCwgInZhbG9yaW5pY2lhbCI6IDc1MDAwLjAwLCAidmFsb3JpdmEiOiAxNDI1MC4wMCwgInZhbG9yZmluYWwiOiA4OTI1MC4wMCwgImZvcm1hcGFnb19pZCI6IDIsICJtb2RhbGlkYWRwYWdvX2lkIjogMSwgImRpYW5lbnZpYWRvIjogZmFsc2UsICJkZXRhbGxlcyI6IFt7Imluc3Vtb19pZCI6IDEwMiwgImNhbnRpZGFkIjogMywgInZhbG9ydW5pZGFkIjogMjUwMDAuMDAsICJ2YWxvcnRvdGFsIjogNzUwMDAuMDAsICJ0YXNhaW1wdWVzdG8iOiAxOS4wLCAidmFsb3JpbXB1ZXN0byI6IDE0MjUwLjAwfV0sICJtZXRvZG9zX3BhZ28iOiBbeyJtZXRvZG9wYWdvX2lkIjogMiwgInZhbG9yIjogODkyNTAuMDB9XX1dfQ==",
  "encoding": "utf-8"
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Batch processed: 2 successful, 0 failed",
  "data": {
    "batch_id": "BATCH_20250917_BASE64",
    "total_invoices": 2,
    "successful_invoices": 2,
    "failed_invoices": 0,
    "processing_time_ms": 450,
    "data_format": "base64",
    "invoice_results": [
      {
        "external_id": "FV001-12347",
        "success": true,
        "esuite_invoice_id": 98766,
        "errors": null,
        "warnings": null,
        "processing_time_ms": 180
      },
      {
        "external_id": "FV001-12348",
        "success": true,
        "esuite_invoice_id": 98767,
        "errors": null,
        "warnings": ["Invoice not submitted to DIAN - requires manual submission"],
        "processing_time_ms": 220
      }
    ],
    "warnings": null
  },
  "timestamp": "2025-09-21T14:40:00.000Z"
}
```

### 8. Ejemplo Endpoint Flexible (Auto-detección)

```http
POST /api/v1/invoices/validate
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
Content-Type: application/json

{
  "encoded_data": {
    "data": "eyJpbnZvaWNlIjogeyJjb25zZWN1dGl2byI6ICJGVjAwMS1GTEVYSU...",
    "encoding": "utf-8"
  }
}
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "invoice_id": "FV001-FLEXIBLE",
    "data_format": "base64"
  },
  "timestamp": "2025-09-21T14:45:00.000Z"
}
```

### 9. Listar Lotes Procesados

```http
GET /api/v1/batches/?limit=10&offset=0&status_filter=completed
Authorization: Bearer sk_cliente001_a1b2c3d4e5f6g7h8
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Found 3 batches",
  "data": {
    "batches": [
      {
        "batch_id": "BATCH_20250917_001",
        "status": "completed",
        "total_invoices": 2,
        "processed_invoices": 2,
        "successful_invoices": 2,
        "failed_invoices": 0,
        "started_at": "2025-09-17T14:40:00.000Z",
        "completed_at": "2025-09-17T14:40:30.000Z",
        "error_details": null
      }
    ],
    "pagination": {
      "total": 3,
      "limit": 10,
      "offset": 0,
      "has_more": false
    }
  },
  "timestamp": "2025-09-17T14:50:00.000Z"
}
```

## Ejemplos de Código Cliente

### Cliente Python

```python
import requests
import json
from datetime import datetime, date
from decimal import Decimal

class ESuiteAPIClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }

    def validate_invoice(self, invoice_data: dict, use_base64: bool = False) -> dict:
        """Validar factura sin guardarla"""
        if use_base64:
            url = f"{self.base_url}/api/v1/invoices/validate-base64"
            encoded_data = self._encode_to_base64({"invoice": invoice_data})
            payload = {"data": encoded_data, "encoding": "utf-8"}
        else:
            url = f"{self.base_url}/api/v1/invoices/validate"
            payload = {"invoice": invoice_data}

        response = requests.post(url, headers=self.headers, json=payload)
        return response.json()

    def process_invoice(self, invoice_data: dict, use_base64: bool = False) -> dict:
        """Procesar factura individual"""
        if use_base64:
            url = f"{self.base_url}/api/v1/invoices/single-base64"
            encoded_data = self._encode_to_base64(invoice_data)
            payload = {"data": encoded_data, "encoding": "utf-8"}
        else:
            url = f"{self.base_url}/api/v1/invoices/single"
            payload = invoice_data

        response = requests.post(url, headers=self.headers, json=payload)
        return response.json()

    def process_batch(self, batch_id: str, invoices: list, use_base64: bool = False) -> dict:
        """Procesar lote de facturas"""
        batch_data = {
            "batch_id": batch_id,
            "invoices": invoices,
            "continue_on_error": True
        }

        if use_base64:
            url = f"{self.base_url}/api/v1/invoices/batch-base64"
            encoded_data = self._encode_to_base64(batch_data)
            payload = {"data": encoded_data, "encoding": "utf-8"}
        else:
            url = f"{self.base_url}/api/v1/invoices/batch"
            payload = batch_data

        response = requests.post(url, headers=self.headers, json=payload)
        return response.json()

    def check_dian_status(self, consecutivo: str) -> dict:
        """Consultar estado DIAN de factura"""
        url = f"{self.base_url}/api/v1/invoices/check-dian-status/{consecutivo}"

        response = requests.get(url, headers=self.headers)
        return response.json()

    def _encode_to_base64(self, data_dict: dict, encoding: str = "utf-8") -> str:
        """Codificar datos a base64"""
        import base64
        json_str = json.dumps(data_dict, default=str)
        encoded_bytes = json_str.encode(encoding)
        return base64.b64encode(encoded_bytes).decode('ascii')

# Ejemplo de uso
if __name__ == "__main__":
    client = ESuiteAPIClient(
        base_url="http://localhost:8000",
        api_key="sk_cliente001_a1b2c3d4e5f6g7h8"
    )

    # Datos de factura de ejemplo
    invoice = {
        "consecutivo": "FV001-TEST",
        "fecha_emision": "2025-09-17",
        "cliente_id": 123,
        "valorinicial": 100000.00,
        "valoriva": 19000.00,
        "valorfinal": 119000.00,
        "formapago_id": 1,
        "modalidadpago_id": 2,
        "dianenviado": True,
        "detalles": [
            {
                "insumo_id": 456,
                "cantidad": 1,
                "valorunidad": 100000.00,
                "valortotal": 100000.00,
                "tasaimpuesto": 19.00,
                "valorimpuesto": 19000.00
            }
        ],
        "metodos_pago": [
            {
                "metodopago_id": 1,
                "valor": 119000.00
            }
        ]
    }

    # 1. Validar primero (formato tradicional)
    validation_result = client.validate_invoice(invoice)
    print(f"Validation (JSON): {validation_result}")

    # 2. Validar usando base64
    validation_b64 = client.validate_invoice(invoice, use_base64=True)
    print(f"Validation (Base64): {validation_b64}")

    if validation_result.get("success"):
        # 3. Procesar si la validación es exitosa (usando base64)
        processing_result = client.process_invoice(invoice, use_base64=True)
        print(f"Processing (Base64): {processing_result}")

        if processing_result.get("success"):
            # 4. Consultar estado DIAN
            dian_status = client.check_dian_status(invoice["consecutivo"])
            print(f"DIAN Status: {dian_status}")

    # 5. Ejemplo de lote con base64
    batch_invoices = [invoice.copy()]
    batch_invoices[0]["consecutivo"] = "FV001-BATCH-TEST"

    batch_result = client.process_batch("BATCH_EXAMPLE_001", batch_invoices, use_base64=True)
    print(f"Batch Processing (Base64): {batch_result}")
```

### Cliente JavaScript/Node.js

```javascript
const axios = require('axios');

class ESuiteAPIClient {
    constructor(baseUrl, apiKey) {
        this.baseUrl = baseUrl.replace(/\/$/, '');
        this.apiKey = apiKey;
        this.headers = {
            'Authorization': `Bearer ${apiKey}`,
            'Content-Type': 'application/json'
        };
    }

    async validateInvoice(invoiceData) {
        const url = `${this.baseUrl}/api/v1/invoices/validate`;
        const payload = { invoice: invoiceData };

        try {
            const response = await axios.post(url, payload, { headers: this.headers });
            return response.data;
        } catch (error) {
            return { success: false, error: error.message };
        }
    }

    async processInvoice(invoiceData) {
        const url = `${this.baseUrl}/api/v1/invoices/single`;

        try {
            const response = await axios.post(url, invoiceData, { headers: this.headers });
            return response.data;
        } catch (error) {
            return { success: false, error: error.message };
        }
    }

    async processBatch(batchId, invoices) {
        const url = `${this.baseUrl}/api/v1/invoices/batch`;
        const payload = {
            batch_id: batchId,
            invoices: invoices,
            continue_on_error: true
        };

        try {
            const response = await axios.post(url, payload, { headers: this.headers });
            return response.data;
        } catch (error) {
            return { success: false, error: error.message };
        }
    }

    async checkDianStatus(consecutivo) {
        const url = `${this.baseUrl}/api/v1/invoices/check-dian-status/${consecutivo}`;

        try {
            const response = await axios.get(url, { headers: this.headers });
            return response.data;
        } catch (error) {
            return { success: false, error: error.message };
        }
    }
}

// Ejemplo de uso
async function main() {
    const client = new ESuiteAPIClient(
        'http://localhost:8000',
        'sk_cliente001_a1b2c3d4e5f6g7h8'
    );

    const invoice = {
        consecutivo: "FV001-JS-TEST",
        fecha_emision: "2025-09-17",
        cliente_id: 123,
        valorinicial: 100000.00,
        valoriva: 19000.00,
        valorfinal: 119000.00,
        formapago_id: 1,
        modalidadpago_id: 2,
        dianenviado: true,
        detalles: [{
            insumo_id: 456,
            cantidad: 1,
            valorunidad: 100000.00,
            valortotal: 100000.00,
            tasaimpuesto: 19.00,
            valorimpuesto: 19000.00
        }],
        metodos_pago: [{
            metodopago_id: 1,
            valor: 119000.00
        }]
    };

    try {
        // Validar
        const validation = await client.validateInvoice(invoice);
        console.log('Validation:', validation);

        if (validation.success) {
            // Procesar
            const processing = await client.processInvoice(invoice);
            console.log('Processing:', processing);
        }
    } catch (error) {
        console.error('Error:', error);
    }
}

main();
```

### Cliente C# (.NET)

```csharp
using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

public class ESuiteAPIClient
{
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;

    public ESuiteAPIClient(string baseUrl, string apiKey)
    {
        _baseUrl = baseUrl.TrimEnd('/');
        _httpClient = new HttpClient();
        _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiKey}");
    }

    public async Task<string> ValidateInvoiceAsync(object invoiceData)
    {
        var url = $"{_baseUrl}/api/v1/invoices/validate";
        var payload = new { invoice = invoiceData };
        var json = JsonSerializer.Serialize(payload);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(url, content);
        return await response.Content.ReadAsStringAsync();
    }

    public async Task<string> ProcessInvoiceAsync(object invoiceData)
    {
        var url = $"{_baseUrl}/api/v1/invoices/single";
        var json = JsonSerializer.Serialize(invoiceData);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(url, content);
        return await response.Content.ReadAsStringAsync();
    }

    public async Task<string> CheckDianStatusAsync(string consecutivo)
    {
        var url = $"{_baseUrl}/api/v1/invoices/check-dian-status/{consecutivo}";
        var response = await _httpClient.GetAsync(url);
        return await response.Content.ReadAsStringAsync();
    }
}
```

## Manejo de Errores Comunes

### 1. Error de Autenticación
```http
HTTP/1.1 401 Unauthorized

{
  "detail": "Invalid API key"
}
```

**Solución:** Verificar que el API key sea correcto y esté en el header Authorization.

### 2. Rate Limit Excedido
```http
HTTP/1.1 429 Too Many Requests

{
  "success": false,
  "message": "Rate limit exceeded. Maximum 100 requests per minute.",
  "retry_after": 60,
  "limit": 100,
  "window": 60
}
```

**Solución:** Implementar retry con backoff exponencial.

### 3. Error de Validación
```json
{
  "success": false,
  "message": "Validation failed with 1 errors",
  "data": {
    "valid": false,
    "errors": [
      {
        "field": "cliente_id",
        "message": "Client 999 not found",
        "code": "CLIENT_NOT_FOUND"
      }
    ]
  }
}
```

**Solución:** Corregir los datos según los errores reportados y reenviar.

## Mejores Prácticas

### 1. Validación Previa
Siempre validar facturas antes de procesarlas para evitar errores.

### 2. Manejo de Lotes
Para múltiples facturas, usar el endpoint de lotes para mejor rendimiento.

### 3. Retry Logic
Implementar reintentos con backoff exponencial para errores temporales.

### 4. Logging
Guardar logs detallados de todas las transacciones para auditoría.

### 5. Monitoreo
Monitorear el estado de lotes y facturas procesadas regularmente.