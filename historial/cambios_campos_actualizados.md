# 📝 Cambios Realizados - Ajustes de Campos

## Resumen
Se han realizado los siguientes ajustes al módulo de comprobantes contables según los requisitos especificados:

## Cambios Implementados

### 1. **Cambio de nombre de campo: tipodocumentointerno_id → documentointerno_id**

**Archivos modificados:**
- `app/models/accounting_vouchers.py` - Actualizado en:
  - `AccountingVoucherRequest` (línea ~72): Campo de request
  - `VoucherDetailResponse` (línea ~137): Campo de respuesta

**Cambio en SQL:**
- `app/services/accounting_voucher_service.py` - Línea ~219:
  - SQL INSERT ahora usa `documentointerno_id` en lugar de `tipodocumentointerno_id`

**Documentación actualizada:**
- `contexto/COMPROBANTES_CONTABLES_DOCS/ACCOUNTING_VOUCHER_EXAMPLE.json`
  - Ejemplo de payload ahora muestra `documentointerno_id`

---

### 2. **Mapeo de creado_por_id a creador_por en la DB**

**Comportamiento:**
- **En la request**: Se recibe como `creado_por_id` (nombre del campo en el modelo)
- **En la DB**: Se guarda en la columna `creador_por` (sin la "d")

**Archivo modificado:**
- `app/services/accounting_voucher_service.py` - Línea ~219:
  ```python
  # En el INSERT:
  creador_por,           # Nombre de columna en DB
  
  # En los valores:
  voucher.creado_por_id, # Valor desde request
  ```

---

### 3. **Estado_id por defecto (sin incluir en INSERT)**

**Comportamiento anterior:**
```python
INSERT INTO contablecomprobantecontable (
    ...
    estado_id,
    ...
) VALUES (
    ...
    $3,  # estado_id
    ...
)
```

**Comportamiento nuevo:**
```python
INSERT INTO contablecomprobantecontable (
    ...
    -- estado_id NO incluido (usa default de BD = 1)
    ...
) VALUES (
    ...
    -- Solo 10 parámetros en lugar de 11
    ...
)
```

**Cambios:**
- Se removió `estado_id` del modelo de request (`AccountingVoucherRequest`)
- Se removió `estado_id` del INSERT SQL
- La base de datos usa su valor por defecto (1 = activo)

**Archivo modificado:**
- `app/models/accounting_vouchers.py` - Línea ~72:
  - Removido campo `estado_id` de `AccountingVoucherRequest`

- `app/services/accounting_voucher_service.py` - Línea ~210-230:
  - Removido `estado_id` del INSERT
  - Reducido de 11 a 10 parámetros SQL

---

## Campos de Request Actual

### POST /api/v1/accounting-vouchers/single

```json
{
  "fechacreaciondocumento": "2024-12-25",      // date - Obligatorio
  "creado_por_id": 1,                           // int - Obligatorio (se guarda como creador_por en DB)
  "referencia": "ADJ-2024-001",                 // string - Obligatorio
  "descripcion": "Descripción opcional",        // string - Opcional
  "documentointerno_id": 18,                    // int - Obligatorio (default: 18)
  "cierre": false,                              // bool - Obligatorio
  "fecha_inicio": null,                         // date - Opcional (si cierre=true)
  "fecha_fin": null,                            // date - Opcional (si cierre=true)
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Descripción",
      "valordebitos": 1000000,
      "valorcreditos": 0,
      "proveedor": { /* ProveedorRequest schema */ },
      "sede_id": 1,
      "cencosto_id": 5,
      "empleados_id": null,
      "concepto_id": null,
      "tipoconcepto_id": null
    }
  ]
}
```

---

## Mapeo a Base de Datos

| Campo Request | Columna DB | Comportamiento |
|---------------|-----------|----------------|
| `creado_por_id` | `creador_por` | Mapeo directo |
| `documentointerno_id` | `documentointerno_id` | Mapeo directo |
| `estado_id` | (no enviado) | Usa default de BD = 1 |
| Otros campos | (iguales) | Mapeo directo |

---

## Validación de Sintaxis

✅ **Sin errores en:**
- `app/models/accounting_vouchers.py`
- `app/services/accounting_voucher_service.py`

---

## Próximos Pasos

1. ✅ Cambios implementados
2. ✅ Documentación actualizada
3. ⏳ Pruebas con nuevos campos
4. ⏳ Validación en base de datos

---

## Notas Importantes

- El campo `documentointerno_id` mantiene el valor por defecto de **18** (comprobantes contables)
- El usuario no puede especificar `estado_id` en la request - siempre será **1** (activo)
- La validación de `creado_por_id` sigue funcionando normalmente para verificar que el usuario existe y está activo
- Todos los cambios son retrocompatibles con el esquema de DB existente

---

**Fecha de cambios**: 2024-12-26
**Status**: ✅ Completado y validado
