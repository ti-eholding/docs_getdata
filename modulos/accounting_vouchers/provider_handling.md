# Provider Handling in Accounting Vouchers API

## Overview

The Accounting Vouchers API provides flexible provider (proveedor) management at both the request level and concept level. This allows you to:

1. **Specify a default provider** for the entire voucher
2. **Override with concept-specific providers** when needed
3. **Mix both approaches** in a single voucher

---

## Provider Resolution Logic

### Rule 1: Concept-Level Priority
When processing concepts, the API uses this priority:

```
1. Provider specified IN the concept (concept.proveedor)
   ↓ (if not provided)
2. Provider specified at root level (voucher.proveedor)
   ↓ (if neither provided)
3. ERROR: At least one provider must be specified
```

### Rule 2: Provider Application
- Once a provider is determined (from concept or root), `proveedors_id` is created/retrieved
- The `proveedors_id` is stored in the `contablecomprobantecontableconceptos.proveedors_id` column
- **All concepts in a voucher must have a provider** (either via concept or root)

---

## Use Cases

### Use Case 1: Single Provider for All Concepts

**Scenario**: All movements in the voucher are for the same third party (e.g., "Acme Corp")

**Request Structure**:
```json
{
  "referencia": "ADJ-2024-001",
  "creado_por_id": 1,
  "proveedor": {
    "nombre": "ACME CORP",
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
      "cencosto_id": 5
      // NO proveedor here - uses root proveedor
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Bank",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "cencosto_id": 5
      // NO proveedor here - uses root proveedor
    }
  ]
}
```

**Benefit**: Cleaner request structure, avoids repetition

---

### Use Case 2: Multiple Providers

**Scenario**: Voucher includes movements from different third parties

**Request Structure**:
```json
{
  "referencia": "ADJ-2024-002",
  "creado_por_id": 1,
  "proveedor": {
    "nombre": "DEFAULT PROVIDER",
    "identificacion": "800111222",
    "tipodocumento_id": 6,
    "vinculocomercial_id": 1,
    "telefonocelular": "3009999999",
    "contactoemail": "default@provider.com",
    "pais_id": 46
  },
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Payable - ACME",
      "valordebitos": 500000,
      "valorcreditos": 0,
      "cencosto_id": 5,
      "proveedor": {
        "nombre": "ACME CORP",
        "identificacion": "900123456",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 1,
        "telefonocelular": "3001234567",
        "contactoemail": "contact@acme.com",
        "pais_id": 46
      }
      // Uses ACME CORP (concept proveedor)
    },
    {
      "subcuenta_id": 2105,
      "descripcion": "Payable - Other",
      "valordebitos": 500000,
      "valorcreditos": 0,
      "cencosto_id": 5
      // NO proveedor - uses root DEFAULT PROVIDER
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Bank",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "cencosto_id": 5
      // NO proveedor - uses root DEFAULT PROVIDER
    }
  ]
}
```

**Benefit**: Mix providers without duplication for repeated providers

---

### Use Case 3: No Root Provider (All Concepts Have Own Providers)

**Scenario**: Each concept has a unique provider, no common default

**Request Structure**:
```json
{
  "referencia": "ADJ-2024-003",
  "creado_por_id": 1,
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Payable - Provider A",
      "valordebitos": 500000,
      "valorcreditos": 0,
      "cencosto_id": 5,
      "proveedor": { "nombre": "PROVIDER A", ... }
    },
    {
      "subcuenta_id": 2105,
      "descripcion": "Payable - Provider B",
      "valordebitos": 500000,
      "valorcreditos": 0,
      "cencosto_id": 5,
      "proveedor": { "nombre": "PROVIDER B", ... }
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Bank",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "cencosto_id": 5,
      "proveedor": { "nombre": "BANK", ... }
    }
  ]
}
```

**Benefit**: Explicit control when no common provider exists

---

## Provider Data Structure

### ProveedorRequest Fields

#### Required Fields
- `nombre`: Company/person name (max 255)
- `identificacion`: Tax ID, CC, or Passport (max 16)
- `tipodocumento_id`: ID type (FK to tipodocumento)
  - 6 = NIT (Tax ID)
  - 1 = CC (Cédula Ciudadanía)
  - 2 = CE (Cédula Extranjería)
  - Others available
- `vinculocomercial_id`: Relationship type (FK to catalogodetalle)
  - 1 = Proveedor (Supplier)
  - 3 = Cliente (Customer)
  - 5 = Ambos (Both)
- `telefonocelular`: Mobile phone (max 20)
- `contactoemail`: Email (max 100)
- `pais_id`: Country ID (FK to paises)

#### Optional Fields
- `digitoverificacion`: NIT verification digit
- `naturaleza_id`: Natural/Legal person (catalogodetalle 118)
- `sectorempresa_id`: Business sector (catalogodetalle 117)
- `regimenempresa_id`: Tax regime (catalogodetalle 119)
- `ciudad_id`: City (FK to ciudads)
- `direccion`: Address (max 120)
- `telefonofijo`: Landline (max 20)
- `representantenombre`: Legal representative name (max 80)
- `representanteid`: Representative ID (max 16)
- `representanteciudad_id`: Representative city
- `representantecelular`: Representative mobile
- `contactonombre`: Commercial contact name (max 80)
- `contactofijo`: Commercial contact phone

---

## Validation Rules

### 1. Provider Must Be Specified
```
Every concept must have a provider:
- Via concept.proveedor, OR
- Via root voucher.proveedor

ERROR if NEITHER:
{
  "field": "conceptos[0].proveedor",
  "message": "Provider must be specified in concept or at root level",
  "code": "PROVIDER_REQUIRED"
}
```

### 2. Provider Fields Are Validated
```
If a provider is specified, these are required:
✓ nombre (not empty)
✓ identificacion (format validated)
✓ tipodocumento_id (must exist)
✓ vinculocomercial_id (must exist)
✓ telefonocelular (format: 7-20 digits)
✓ contactoemail (valid email format)
✓ pais_id (must exist in paises table)

ERROR on missing required:
{
  "field": "conceptos[0].proveedor.nombre",
  "message": "Provider name is required",
  "code": "PROVIDER_FIELD_REQUIRED"
}
```

### 3. Provider Identification
```
The identificacion (ID number) is unique per:
- tipodocumento_id + identificacion combo

This allows the system to determine if provider already exists:
- If exists: Uses existing proveedors_id
- If new: Creates new provider record
```

---

## Database Impact

### Table: `proveedors`

When a provider is specified in the request:

1. **Provider Lookup**: Query by `identificacion` + `tipodocumento_id`
2. **If Found**: Use existing `proveedors.id`
3. **If Not Found**: Create new record with all provided fields
4. **Returned**: `proveedors_id` value

### Table: `contablecomprobantecontableconceptos`

The determined `proveedors_id` is inserted:

```sql
INSERT INTO contablecomprobantecontableconceptos (
  ...,
  proveedors_id,  -- The ID from step above
  ...
)
```

---

## Performance Considerations

### Single Provider (All Concepts)
- **Advantage**: Minimal database lookups
- **Lookups**: 1 (find/create one provider)
- **Use Case**: Typical adjustments with single third party

### Multiple Providers
- **Advantage**: Fine-grained control
- **Lookups**: N (one per unique provider)
- **Tip**: Group concepts by provider if possible to reduce lookups

### Deduplication
The system automatically deduplicates:
```
Concept 1: Provider "Acme" (NIT 900123456)
Concept 2: Provider "Acme" (NIT 900123456)
Concept 3: Provider "Acme" (NIT 900123456)

Result: 1 database lookup (found once, reused 3 times)
```

---

## Error Scenarios

### Scenario 1: Missing Root Provider, No Concept Providers
```json
{
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "No provider specified anywhere"
    }
  ]
}
```

**Response**:
```json
{
  "success": false,
  "message": "Validation failed with 1 error",
  "errors": [{
    "field": "conceptos[0].proveedor",
    "message": "At least one provider must be specified at root level or within concept",
    "code": "PROVIDER_REQUIRED"
  }]
}
```

---

### Scenario 2: Invalid Provider Data in Concept
```json
{
  "conceptos": [
    {
      "proveedor": {
        "nombre": "Test Corp",
        "identificacion": "123",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 1,
        "telefonocelular": "invalid-phone",
        "contactoemail": "not-an-email",
        "pais_id": 46
      }
    }
  ]
}
```

**Response**:
```json
{
  "success": false,
  "message": "Validation failed with 2 errors",
  "errors": [
    {
      "field": "conceptos[0].proveedor.telefonocelular",
      "message": "Invalid phone format",
      "code": "INVALID_PHONE"
    },
    {
      "field": "conceptos[0].proveedor.contactoemail",
      "message": "Invalid email format",
      "code": "INVALID_EMAIL"
    }
  ]
}
```

---

## Best Practices

### ✓ DO

1. **Use Root Provider for Common Case**
   ```json
   {
     "proveedor": { ... },
     "conceptos": [
       { ... },
       { ... }
     ]
   }
   ```

2. **Override Only When Needed**
   ```json
   {
     "proveedor": { ... },
     "conceptos": [
       { ... },
       { "proveedor": { ... }, ... }  // Only override
     ]
   }
   ```

3. **Validate Before Sending**
   - Check phone format (7-20 digits)
   - Check email format
   - Verify ID type matches identification format
   - Verify country code is valid

4. **Cache Provider IDs**
   - If repeatedly using same provider, cache the `proveedors_id`
   - Use in future vouchers if possible

### ✗ DON'T

1. **Don't Duplicate Root Provider in Concepts**
   ```json
   {
     "proveedor": { ... },
     "conceptos": [
       { "proveedor": { ... }, ... }  // Same as root
     ]
   }
   // Instead: Just omit from concept
   ```

2. **Don't Use Invalid Formats**
   - Phone: Must be numeric, 7-20 chars
   - Email: Must match email format
   - ID: Must match declared type

3. **Don't Mix Provider Sources Unnecessarily**
   ```json
   {
     // Root provider specified
     // Some concepts have proveedor
     // Some don't
     // Some have different proveedor
   }
   // This works but is harder to maintain
   ```

---

## Examples

See the following files for complete examples:
- [ACCOUNTING_VOUCHER_EXAMPLE.json](./ACCOUNTING_VOUCHER_EXAMPLE.json) - Single provider for all concepts
- [ACCOUNTING_VOUCHER_EXAMPLE_WITH_CONCEPT_PROVIDERS.json](./ACCOUNTING_VOUCHER_EXAMPLE_WITH_CONCEPT_PROVIDERS.json) - Mixed providers
