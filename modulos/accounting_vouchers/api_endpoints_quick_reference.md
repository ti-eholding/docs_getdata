# Accounting Vouchers API - Endpoint Reference

## API Base Path
```
/api/v1/accounting-vouchers
```

## Endpoints Summary

| Method | Path | Function | Purpose |
|--------|------|----------|---------|
| POST | `/validate` | `validate_accounting_voucher()` | Validate without saving |
| POST | `/single` | `process_single_accounting_voucher()` | Create single voucher |
| POST | `/batch` | `process_batch_accounting_vouchers()` | Create multiple vouchers |

---

## Endpoint 1: Validate

### Request
```
POST /api/v1/accounting-vouchers/validate
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request Body
```json
{
  "fechacreaciondocumento": "2024-12-25",
  "creado_por_id": 1,
  "referencia": "ADJ-2024-001",
  "descripcion": "Optional description",
  "proveedor": {
    "nombre": "Acme Corp",
    "identificacion": "900123456",
    "tipodocumento_id": 6,
    "vinculocomercial_id": 1,
    "telefonocelular": "3001234567",
    "contactoemail": "contact@acme.com",
    "pais_id": 46
  },
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Accounts payable",
      "valordebitos": 1000000,
      "valorcreditos": 0,
      "sede_id": 1,
      "cencosto_id": 5
    }
  ]
}
```
      }
    ]
  }
}
```

### Response (Valid)
```json
{
  "success": true,
  "message": "Validation completed",
  "data": {
    "valid": true,
    "errors": [],
    "referencia": "ADJ-2024-001",
    "conceptos_count": 1
  }
}
```

### Response (Invalid)
```json
{
  "success": false,
  "message": "Validation failed with 2 errors",
  "data": {
    "valid": false,
    "errors": [
      {
        "field": "conceptos",
        "message": "Cannot have both total debits (500000) and total credits (1000000). Either all debits or all credits.",
        "code": "MIXED_DEBIT_CREDIT"
      },
      {
        "field": "conceptos[0].subcuenta_id",
        "message": "Sub-account 9999 not found or inactive",
        "code": "SUBCUENTA_NOT_FOUND"
      }
    ],
    "referencia": "ADJ-2024-001",
    "conceptos_count": 2
  }
}
```

---

## Endpoint 2: Single (Create)

### Request
```
POST /api/v1/accounting-vouchers/single
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request Body
```json
{
  "fechacreaciondocumento": "2024-12-25",
  "creado_por_id": 1,
  "referencia": "ADJ-2024-001",
  "descripcion": "Optional description",
  "proveedor": {
    "nombre": "Acme Corp",
    "identificacion": "900123456",
    "tipodocumento_id": 6,
    "vinculocomercial_id": 1,
    "telefonocelular": "3001234567",
    "contactoemail": "contact@acme.com",
    "pais_id": 46
  },
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Accounts payable adjustment",
      "valordebitos": 1000000,
      "valorcreditos": 0,
      "sede_id": 1,
      "cencosto_id": 5
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Bank account credit",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "sede_id": 1,
      "cencosto_id": 5
    }
  ]
}
```

### Response (Success - HTTP 200)
```json
{
  "success": true,
  "message": "Accounting voucher created successfully",
  "data": {
    "success": true,
    "message": "Accounting voucher created successfully",
    "voucher_id": 456,
    "referencia": "ADJ-2024-001",
    "fechacreaciondocumento": "2024-12-25",
    "conceptos_count": 2,
    "processing_time_ms": 245
  }
}
```

### Response (Validation Error - HTTP 400)
```json
{
  "success": false,
  "message": "Validation failed with 1 error",
  "data": {
    "success": false,
    "message": "Validation failed with 1 error",
    "errors": [
      {
        "field": "conceptos",
        "message": "Cannot have both total debits (500000) and total credits (1000000). Either all debits or all credits.",
        "code": "MIXED_DEBIT_CREDIT"
      }
    ],
    "processing_time_ms": 125
  }
}
```

### Response (Server Error - HTTP 500)
```json
{
  "detail": "Error creating accounting voucher"
}
```

---

## Endpoint 3: Batch (Create Multiple)

### Request
```
POST /api/v1/accounting-vouchers/batch
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request Body
```json
{
  "vouchers": [
    {
      "fechacreaciondocumento": "2024-12-25",
      "creado_por_id": 1,
      "referencia": "ADJ-001",
      "conceptos": [
        {
          "subcuenta_id": 2105,
          "descripcion": "Accounts payable",
          "valordebitos": 1000000,
          "valorcreditos": 0,
          "proveedor": {...},
          "cencosto_id": 5
        },
        {
          "subcuenta_id": 1105,
          "descripcion": "Bank",
          "valordebitos": 0,
          "valorcreditos": 1000000,
          "proveedor": {...},
          "cencosto_id": 5
        }
      ]
    },
    {
      "fechacreaciondocumento": "2024-12-25",
      "creado_por_id": 1,
      "referencia": "ADJ-002",
      "conceptos": [...]
    }
  ]
}
```

### Response (HTTP 200)
```json
{
  "success": true,
  "message": "Batch processed: 9 successful, 1 failed",
  "data": {
    "successful_vouchers": 9,
    "failed_vouchers": 1,
    "total_processing_time_ms": 3456,
    "results": [
      {
        "referencia": "ADJ-001",
        "success": true,
        "voucher_id": 100,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-002",
        "success": true,
        "voucher_id": 101,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-003",
        "success": false,
        "message": "Validation failed: Cannot have both total debits (500000) and total credits (1000000). Either all debits or all credits."
      },
      {
        "referencia": "ADJ-004",
        "success": true,
        "voucher_id": 102,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-005",
        "success": true,
        "voucher_id": 103,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-006",
        "success": true,
        "voucher_id": 104,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-007",
        "success": true,
        "voucher_id": 105,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-008",
        "success": true,
        "voucher_id": 106,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-009",
        "success": true,
        "voucher_id": 107,
        "message": "Accounting voucher created successfully"
      },
      {
        "referencia": "ADJ-010",
        "success": true,
        "voucher_id": 108,
        "message": "Accounting voucher created successfully"
      }
    ]
  }
}
```

---

## HTTP Status Codes

| Code | Scenario |
|------|----------|
| 200 | Success (validation passed, creation succeeded, or batch processed) |
| 400 | Validation error in request (bad data, missing fields) |
| 401 | Unauthorized (missing or invalid JWT token) |
| 429 | Rate limit exceeded |
| 500 | Server error during processing |

---

## Request Headers

```
Authorization: Bearer <JWT_TOKEN>    # Required - JWT token
Content-Type: application/json        # Required - JSON request body
X-API-Key: <API_KEY>                 # Optional - For additional auth
```

---

## Authentication

All endpoints require:
- **JWT Token**: Provided via `Authorization: Bearer <token>` header
- **API Key**: Verified internally via registered client configuration
- **Client Context**: Automatically extracted from token and validated

---

## Rate Limiting

- Applied to all three endpoints
- Limit: Per client configuration
- Response: HTTP 429 if exceeded
- Reset: Per client rate window

---

## Validation Rules

Every voucher is validated against 7 rules:

1. **Debit/Credit Mutual Exclusivity**
   - Each concept must have debit OR credit, not both
   - Error: "Concept must have either debit or credit"

2. **Voucher Balance**
   - Total debits must equal total credits
   - Error: "Total debits (X) must equal total credits (Y)"

3. **Sub-account Existence**
   - All subcuenta_id must exist in contablesubcuentas
   - Error: "Sub-account XXXX not found or inactive"

4. **Cost Center Existence**
   - All cencosto_id must exist in cencostos table
   - Error: "Cost center XXXX not found"

5. **Cost Center Status**
   - All cost centers must be active
   - Error: "Cost center XXXX is not active"

6. **Provider Data**
   - Must comply with ProveedorRequest schema
   - Error: "Invalid provider data: [field error details]"

7. **Required Fields**
   - All mandatory fields must be present
   - Error: "Missing required field: [field_name]"

---

## Field Specifications

### VoucherConcept (concept object)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| subcuenta_id | integer | Yes | Reference to contablesubcuentas |
| descripcion | string | Yes | Concept description |
| valordebitos | number | Yes | Debit amount (≥ 0) |
| valorcreditos | number | Yes | Credit amount (≥ 0) |
| proveedor | object | Yes | ProveedorRequest schema |
| sede_id | integer | Optional | Branch/location ID |
| cencosto_id | integer | Optional | Cost center ID |

### ProveedorRequest (provider object)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | integer | Yes | Provider ID |
| nombre | string | Yes | Provider name |
| identificacion | string | Yes | Tax ID/identification |
| tipodocumento_id | integer | Yes | Document type ID |
| vinculocomercial_id | integer | Yes | Commercial relationship ID |
| telefonocelular | string | Optional | Mobile phone |
| contactoemail | string | Optional | Contact email |
| pais_id | integer | Yes | Country ID |

---

## Example cURL Commands

### Validate
```bash
curl -X POST http://localhost:8000/api/v1/accounting-vouchers/validate \
  -H "Authorization: Bearer your_jwt_token_here" \
  -H "Content-Type: application/json" \
  -d '{
    "voucher": {
      "fechacreaciondocumento": "2024-12-25",
      "creado_por_id": 1,
      "referencia": "ADJ-001",
      "conceptos": [...]
    }
  }'
```

### Create Single
```bash
curl -X POST http://localhost:8000/api/v1/accounting-vouchers/single \
  -H "Authorization: Bearer your_jwt_token_here" \
  -H "Content-Type: application/json" \
  -d '{
    "fechacreaciondocumento": "2024-12-25",
    "creado_por_id": 1,
    "referencia": "ADJ-001",
    "conceptos": [...]
  }'
```

### Create Batch
```bash
curl -X POST http://localhost:8000/api/v1/accounting-vouchers/batch \
  -H "Authorization: Bearer your_jwt_token_here" \
  -H "Content-Type: application/json" \
  -d '{
    "vouchers": [
      {"fechacreaciondocumento": "2024-12-25", "creado_por_id": 1, "referencia": "ADJ-001", "conceptos": [...]},
      {"fechacreaciondocumento": "2024-12-25", "creado_por_id": 1, "referencia": "ADJ-002", "conceptos": [...]}
    ]
  }'
```

---

## Performance Notes

- **Validate endpoint**: ~50-150ms (no database writes)
- **Single endpoint**: ~200-500ms (includes DB transaction)
- **Batch endpoint**: ~300-1000ms per 10 vouchers (depending on validation complexity)

---

## Additional Resources

- [Full Module Documentation](ACCOUNTING_VOUCHERS_MODULE.md)
- [Architecture Design](ARCHITECTURE_COMPROBANTES.md)
- [FAQ & Troubleshooting](FAQ_COMPROBANTES_CONTABLES.md)
- [Implementation Details](IMPLEMENTATION_COMPLETE.md)
- [Example Payload](ACCOUNTING_VOUCHER_EXAMPLE.json)
