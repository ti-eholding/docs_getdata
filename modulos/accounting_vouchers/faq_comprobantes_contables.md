# ❓ FAQ y Troubleshooting - Módulo de Comprobantes Contables

## Preguntas Frecuentes

### ¿Qué es un comprobante contable?

Un **comprobante contable** (o asiento contable) es un documento que registra movimientos contables manuales en el sistema. Son débitos y créditos que se crean directamente sin estar vinculados a documentos como facturas o ingresos.

**Ejemplo**: Ajuste de una deuda por descuento por pronto pago, corrección de errores, etc.

---

### ¿Cuál es la diferencia con otros documentos?

| Aspecto | Comprobante Contable | Factura | Orden de Venta |
|--------|---------------------|---------|-----------------|
| Origen | Manual | Sistema de ventas | Sistema de ventas |
| Vinculación | Directamente a subcuentas | Genera automáticamente asientos | Genera automáticamente asientos |
| Editabilidad | ❌ NO | ❌ NO | ❌ NO |
| Débito/Crédito | Siempre equilibrados | Generados automáticamente | Generados automáticamente |
| Proveedor | Opcional, se crea si no existe | Requerido | Requerido |

---

### ¿Por qué dice "débito y crédito" y no "entrada y salida"?

Porque este es un **sistema contable de partida doble**, donde:
- **Débito** = Aumento de activos/gastos o disminución de pasivos/ingresos
- **Crédito** = Disminución de activos/gastos o aumento de pasivos/ingresos

Todo movimiento tiene dos caras: lo que sube de un lado baja del otro. Por eso siempre deben equilibrarse.

---

### ¿Qué pasa si intento crear un comprobante desbalanceado?

**Respuesta 400 Bad Request**:
```json
{
  "success": false,
  "errors": [{
    "field": "conceptos",
    "message": "Total debits (500000) must equal total credits (1000000)",
    "code": "UNBALANCED_VOUCHER"
  }]
}
```

Debes ajustar los montos para que sean iguales.

---

### ¿Puedo editar un comprobante después de crearlo?

**NO**. Los comprobantes contables son **inmutables**. Una vez creados, no se pueden modificar.

Si hay un error, debes:
1. Crear un nuevo comprobante de **ajuste** o **reversa**
2. Este nuevo comprobante corrige el anterior

Ejemplo:
- Comprobante original: Débito CxP $1M, Crédito Banco $1M
- Comprobante de reversa: Crédito CxP $1M, Débito Banco $1M
- Resultado neto: Sin impacto (se anulan)

---

### ¿Qué es "tipo_documento = NULL"?

Significa que el comprobante contable **NO está vinculado a ningún documento externo** (no es una factura procesada, ni un ingreso, ni un egreso).

Es un **asiento contable directo**, que se crea únicamente con conceptos contables manuales.

---

### ¿Qué es "tipodocumentointerno_id = 18"?

Es un identificador de tipo de documento en el sistema. El valor `18` corresponde específicamente a **comprobantes contables**.

Este valor es:
- ✅ Fijo (siempre 18)
- ✅ Requerido (obligatorio)
- ✅ Pre-rellenado en el modelo (default value)

---

### ¿Qué campos son obligatorios?

**En el comprobante**:
- `fechacreaciondocumento` - Fecha
- `creado_por_id` - Usuario creador
- `referencia` - Identificador único (máx 100 caracteres)
- `conceptos` - Al menos 1 concepto

**En cada concepto**:
- `subcuenta_id` - Subcuenta contable
- `descripcion` - Descripción del movimiento
- `valordebitos` O `valorcreditos` - Al menos uno con valor > 0
- `proveedor` - Datos del tercero
- `cencosto_id` - Centro de costo

---

### ¿Qué campos son opcionales?

**En el comprobante**:
- `descripcion` - Notas/comentarios
- `cierre` - ¿Es comprobante de cierre?
- `fecha_inicio`, `fecha_fin` - Si es de cierre

**En cada concepto**:
- `sede_id` - Ubicación/sede
- `empleados_id` - Empleado asociado
- `concepto_id` - ID del concepto
- `tipoconcepto_id` - Tipo de concepto

---

### ¿El proveedor debe existir previamente?

**NO**. Si el proveedor no existe, se crea automáticamente con los datos que proporcionas en el JSON.

El sistema busca por `identificacion` + `tipodocumento_id`, y:
- Si existe → Lo usa
- Si no existe → Lo crea

---

### ¿Puedo usar el mismo proveedor en múltiples conceptos?

**SÍ**, es lo recomendado. Ejemplo:
```json
{
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "proveedor": {
        "nombre": "ACME CORP",
        "identificacion": "900123456",
        ...
      }
    },
    {
      "subcuenta_id": 1105,
      "proveedor": {
        "nombre": "ACME CORP",
        "identificacion": "900123456",
        ...
      }
    }
  ]
}
```

Ambos conceptos se asocian al mismo proveedor (identificado por NIT).

---

### ¿Qué validaciones se hacen en la BD?

1. ✅ El usuario existe y está activo
2. ✅ La subcuenta existe y está activa
3. ✅ El centro de costo existe y está activo
4. ✅ La sede (si aplica) existe y está activa
5. ✅ El empleado (si aplica) existe y está activo
6. ✅ El proveedor se crea/actualiza correctamente

Si alguna falla → Error 400 con detalles.

---

### ¿Cuál es el tiempo de procesamiento esperado?

Normalmente **100-300 milisegundos**, dependiendo de:
- Número de conceptos
- Validaciones de BD
- Creación de proveedores nuevos
- Velocidad de conexión a BD

Se reporta en `processing_time_ms` en la respuesta.

---

## 🐛 Troubleshooting

### Error: `User {id} not found or inactive`

**Causa**: El `creado_por_id` no existe o el usuario está inactivo.

**Solución**:
1. Verifica que el ID sea correcto
2. Verifica que el usuario esté activo en la BD
3. Usa un usuario activo

---

### Error: `Sub-account {id} not found or inactive`

**Causa**: El `subcuenta_id` no existe o está inactivo.

**Solución**:
1. Verifica el ID de subcuenta
2. Consulta la tabla `contablesubcuentas`
3. Asegúrate que `estado_id = 1`

---

### Error: `Cost center {id} not found or inactive`

**Causa**: El `cencosto_id` no existe o está inactivo.

**Solución**:
1. Verifica el ID del centro de costo
2. Consulta la tabla `cencostos`
3. Asegúrate que esté activo

---

### Error: `Cannot have both debits and credits on the same concept`

**Causa**: Un concepto tiene valor en AMBOS `valordebitos` Y `valorcreditos`.

**Solución**: 
- Debe haber SOLO débito, O SOLO crédito
```json
// ❌ MAL
{"valordebitos": 100, "valorcreditos": 50}

// ✅ BIEN
{"valordebitos": 100, "valorcreditos": 0}
// O
{"valordebitos": 0, "valorcreditos": 50}
```

---

### Error: `Total debits must equal total credits`

**Causa**: La suma de débitos no iguala la suma de créditos.

**Ejemplo**:
```
Concepto 1: Débito 1,000,000 | Crédito 0
Concepto 2: Débito 0         | Crédito 800,000
─────────────────────────────────────────
Total:      Débito 1,000,000 | Crédito 800,000 ❌ NO EQUILIBRA
```

**Solución**: Ajusta los montos para que se equilibren.

---

### Error: `Must specify either a debit or credit amount`

**Causa**: Un concepto tiene `valordebitos = 0` Y `valorcreditos = 0`.

**Solución**: Especifica al menos uno con valor > 0.

```json
// ❌ MAL
{"valordebitos": 0, "valorcreditos": 0}

// ✅ BIEN
{"valordebitos": 100, "valorcreditos": 0}
```

---

### Error 401: Unauthorized

**Causa**: 
- Token JWT no válido o expirado
- API Key no válida o no proporcionada

**Solución**:
1. Obtén un token JWT válido
2. Incluye el header `Authorization: Bearer {token}`
3. Incluye el header `X-API-Key: {api_key}`

---

### Error 403: Forbidden

**Causa**: Token válido pero usuario no tiene permisos.

**Solución**: Verifica los permisos del usuario.

---

### Error 429: Too Many Requests

**Causa**: Se excedió el rate limit.

**Solución**: Espera el tiempo indicado en `Retry-After` header.

---

### Error 500: Internal Server Error

**Causa**: Error en el servidor (base de datos, conexión, etc.).

**Solución**:
1. Revisa los logs del servidor
2. Verifica la conexión a BD
3. Intenta de nuevo

Si persiste, contacta al soporte.

---

## 📊 Validación de Datos

### Formato de Fechas
```
✅ Válido:  "2024-12-25"  (ISO 8601)
❌ Inválido: "25/12/2024"
❌ Inválido: "25-12-2024"
```

### Formato de Montos
```
✅ Válido:  100, 100.50, "100.50"
❌ Inválido: "$ 100"
❌ Inválido: "100,50"  (con coma como separador)
```

### Longitud de Campos
- `referencia`: máx 100 caracteres
- `descripcion`: sin límite recomendado
- `nombre` (proveedor): máx 255 caracteres
- `identificacion` (proveedor): máx 16 caracteres

---

## 📈 Mejores Prácticas

### 1. **Referencias Únicas**
Usa referencias que sean únicas por cliente:
```
✅ BUENO: "ADJ-2024-001", "CIERRE-DIC-2024"
❌ MALO:  "AJUSTE", "DOCUMENTO" (podría repetirse)
```

### 2. **Descripción Detallada**
Incluye información útil:
```
✅ "Ajuste CxP - Descuento por pronto pago a Acme Corp"
❌ "Ajuste"
```

### 3. **Agrupación Lógica**
Agrupa conceptos relacionados en un mismo comprobante:
```
✅ Todos los ajustes de un mismo período
❌ Mezclar ajustes de períodos distintos
```

### 4. **Validación Local**
Antes de enviar a la API:
```python
# Verificar que débitos = créditos
total_debitos = sum(c['valordebitos'] for c in conceptos)
total_creditos = sum(c['valorcreditos'] for c in conceptos)

if total_debitos != total_creditos:
    print("ERROR: Desbalance")
```

---

## 🔍 Debugging

### Habilitar logging detallado
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Verificar payload antes de enviar
```bash
cat voucher_payload.json | jq .
```

### Usar curl con verbose
```bash
curl -v -X POST ... (muestra toda la comunicación)
```

### Revisar respuesta completa
```bash
curl -X POST ... | jq . (formatea el JSON)
```

---

## 📚 Referencias

- [Documentación del Módulo](../contexto/ACCOUNTING_VOUCHERS_MODULE.md)
- [Ejemplo de Payload](../contexto/Modules/ACCOUNTING_VOUCHER_EXAMPLE.json)
- [Resumen de Implementación](../RESUMEN_IMPLEMENTACION_COMPROBANTES.md)
- [Changelog](../CHANGELOG_COMPROBANTES_CONTABLES.md)
- [Guía de Comprobantes](../COMPROBANTES_CONTABLES_GUIA.md)
