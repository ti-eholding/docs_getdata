```markdown
# 📋 Módulo de Comprobantes Contables - Implementación en API

## Descripción General

Módulo de comprobantes contables (asientos contables manuales) para la API GetData de ESuite. Permite crear registros contables directos sin vinculación a documentos externos.

**IMPORTANTE**: Los comprobantes contables son **inmutables** una vez creados. No se pueden editar ni eliminar desde la API.

---

## 🏗️ Estructura de Archivos

```
app/
├── models/
│   └── accounting_vouchers.py          # Modelos Pydantic para comprobantes contables
├── services/
│   └── accounting_voucher_service.py   # Servicio de procesamiento y validación
├── api/
│   └── routes/
│       └── accounting_vouchers.py      # Endpoints de la API
└── core/
    ├── database.py                     # Conexión a base de datos (multi-tenant)
    └── auth.py                         # Autenticación y autorización
```

---

## 📊 Modelos de Datos

### `VoucherConcept` - Concepto Contable Individual

Cada movimiento contable dentro de un comprobante.

```python
class VoucherConcept(BaseModel):
    subcuenta_id: int                    # FK → contablesubcuentas (REQUERIDO)
    descripcion: str                     # Descripción del movimiento
    
    valordebitos: Decimal = 0            # Débito (MUTEX con crédito)
    valorcreditos: Decimal = 0           # Crédito (MUTEX con débito)
    
    proveedor: ProveedorRequest          # Tercero/proveedor (JSON schema)
    sede_id: Optional[int]               # FK → sedes (opcional)
    cencosto_id: int                     # FK → cencostos (REQUERIDO)
    empleados_id: Optional[int]          # FK → empleados (opcional)
    
    concepto_id: Optional[int]           # Concepto relacionado
    tipoconcepto_id: Optional[int]       # Tipo de concepto
```

**Restricciones**:
- `valordebitos` Y `valorcreditos` son mutuamente excluyentes
- Al menos uno debe tener un valor > 0
- `subcuenta_id` DEBE existir en `contablesubcuentas`
- `cencosto_id` DEBE existir en `cencostos` y estar activo
- `sede_id` (si se proporciona) DEBE existir en `sedes` y estar activo
- `empleados_id` (si se proporciona) DEBE existir en `empleados` y estar activo

### `AccountingVoucherRequest` - Solicitud de Creación

```python
class AccountingVoucherRequest(BaseModel):
    fechacreaciondocumento: date         # Fecha del documento (REQUERIDO)
    creado_por_id: int                   # ID del usuario creador (REQUERIDO)
    
    referencia: str                      # Referencia única, max 100 chars (REQUERIDO)
    descripcion: Optional[str]           # Notas/descripción (opcional)
    
    tipodocumentointerno_id: int = 18    # Tipo de documento (DEFAULT: 18)
    estado_id: int = 1                   # Estado (DEFAULT: 1 = Activo)
    
    cierre: bool = False                 # ¿Es comprobante de cierre?
    fecha_inicio: Optional[date]         # Inicio del período (si cierre=True)
    fecha_fin: Optional[date]            # Fin del período (si cierre=True)
    
    conceptos: List[VoucherConcept]      # Lista de conceptos (min 1)
```

### `AccountingVoucherResponse` - Respuesta de Creación

```python
class AccountingVoucherResponse(BaseModel):
    success: bool                        # ¿Creación exitosa?
    message: str                         # Mensaje de estado
    
    # Datos si suceso
    voucher_id: Optional[int]            # ID del comprobante creado
    referencia: Optional[str]            # Referencia del comprobante
    fechacreaciondocumento: Optional[date]  # Fecha
    conceptos_count: Optional[int]       # Cantidad de conceptos
    
    # Errores si fallo
    errors: Optional[List[dict]]         # Lista de errores de validación
    
    processing_time_ms: int              # Tiempo de procesamiento
```

---

## 🔌 Endpoints

### `POST /api/v1/accounting-vouchers/create`

**Crear un nuevo comprobante contable con conceptos directos**

**Headers Requeridos**:
```
Authorization: Bearer {jwt_token}
X-API-Key: {client_api_key}
Content-Type: application/json
```

**Body** (AccountingVoucherRequest):

```json
{
  "fechacreaciondocumento": "2024-12-25",
  "creado_por_id": 1,
  "referencia": "ADJ-2024-001",
  "descripcion": "Ajuste por error en contabilidad",
  "tipodocumentointerno_id": 18,
  "estado_id": 1,
  "cierre": false,
  "conceptos": [
    {
      "subcuenta_id": 2105,
      "descripcion": "Cuentas por pagar - Acme Corp",
      "valordebitos": 1000000,
      "valorcreditos": 0,
      "proveedor": {
        "id": 123,
        "nombre": "ACME CORP",
        "identificacion": "900123456",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 1,
        "telefonocelular": "3001234567",
        "contactoemail": "contact@acme.com",
        "pais_id": 46
      },
      "sede_id": 1,
      "cencosto_id": 5
    },
    {
      "subcuenta_id": 1105,
      "descripcion": "Bancos - descuento por pago",
      "valordebitos": 0,
      "valorcreditos": 1000000,
      "proveedor": {
        "id": 123,
        "nombre": "ACME CORP",
        "identificacion": "900123456",
        "tipodocumento_id": 6,
        "vinculocomercial_id": 1,
        "telefonocelular": "3001234567",
        "contactoemail": "contact@acme.com",
        "pais_id": 46
      },
      "sede_id": 1,
      "cencosto_id": 5
    }
  ]
}
```

**Response Success (200)**:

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
  },
  "timestamp": "2024-12-25T15:30:00.123456"
}
```

**Response Error - Validación (400)**:

```json
{
  "success": false,
  "message": "Validation failed",
  "data": {
    "success": false,
    "message": "Validation failed with 2 errors",
    "errors": [
      {
        "field": "conceptos[0].subcuenta_id",
        "message": "Sub-account 9999 not found or inactive",
        "code": "SUBCUENTA_NOT_FOUND"
      },
      {
        "field": "conceptos",
        "message": "Total debits (500000) must equal total credits (1000000)",
        "code": "UNBALANCED_VOUCHER"
      }
    ],
    "processing_time_ms": 125
  },
  "timestamp": "2024-12-25T15:30:00.123456"
}
```

**Response Error - Debit/Credit Conflict (400)**:

```json
{
  "success": false,
  "message": "Validation failed",
  "data": {
    "success": false,
    "message": "Validation failed with 1 errors",
    "errors": [
      {
        "field": "conceptos[0].valordebitos",
        "message": "Cannot have both debits and credits on the same concept",
        "code": "DEBIT_CREDIT_CONFLICT"
      }
    ],
    "processing_time_ms": 95
  },
  "timestamp": "2024-12-25T15:30:00.123456"
}
```

---

## 🔍 Validaciones Implementadas

### 1. **Debit/Credit Exclusivity**
   - Si `valordebitos > 0`, entonces `valorcreditos` DEBE ser 0
   - Si `valorcreditos > 0`, entonces `valordebitos` DEBE ser 0
   - Al menos uno DEBE tener un valor > 0
   - Error: `DEBIT_CREDIT_CONFLICT` o `NO_AMOUNT_PROVIDED`

### 2. **Subcuenta Obligatoria**
   - Cada concepto REQUIERE un `subcuenta_id` válido
   - DEBE existir en tabla `contablesubcuentas`
   - DEBE estar activo (`estado_id = 1`)
   - Error: `SUBCUENTA_NOT_FOUND`

### 3. **Centro de Costo Obligatorio**
   - Cada concepto REQUIERE un `cencosto_id` válido
   - DEBE existir en tabla `cencostos`
   - DEBE estar activo
   - Error: `CENCOSTO_NOT_FOUND`

### 4. **Saldos Equilibrados**
   - La suma de todos `valordebitos` DEBE IGUALAR la suma de `valorcreditos`
   - Error: `UNBALANCED_VOUCHER`

### 5. **Referencias Externas Opcionales**
   - `sede_id` (si se proporciona) DEBE existir y estar activo
   - `empleados_id` (si se proporciona) DEBE existir y estar activo
   - Errores: `SEDE_NOT_FOUND`, `EMPLEADO_NOT_FOUND`

### 6. **Usuario Creador**
   - El `creado_por_id` DEBE corresponder a un usuario existente y activo
   - Error: `USER_NOT_FOUND`

---

## 🔄 Flujo de Creación

```
1. Recibir solicitud POST /api/v1/accounting-vouchers/create
   │
2. Verificar autenticación (JWT + API Key)
   │
3. Validar estructura de datos (Pydantic)
   │ └─ Validar debit/credit exclusivity por concepto
   │
4. Conectar a BD del cliente (multi-tenant)
   │
5. Validar referencias (solo si validate_references=True)
   │ ├─ Usuario creador existe
   │ ├─ Cada subcuenta existe y activa
   │ ├─ Cada cencosto existe y activo
   │ ├─ Sede (si aplica) existe y activa
   │ └─ Empleado (si aplica) existe y activo
   │
6. Validar saldos (debitos = creditos)
   │
7. Si hay errores → Retornar 400 con lista de errores
   │
8. Si validaciones OK → Iniciar transacción
   │
9. Insertar en contablecomprobantecontable
   │ └─ Retorna voucher_id
   │
10. Para cada concepto:
    │ ├─ Crear/obtener proveedor (ProviderService)
    │ └─ Insertar en contablecomprobantecontableconceptos
    │    └─ proveedor_id = ID obtenido
    │    └─ tipo_documento = NULL (conceptos directos)
    │    └─ documento_id = NULL (sin vinculación)
    │
11. Registrar en audit log (DocumentoLog)
    │
12. Hacer COMMIT de transacción
    │
13. Retornar 200 con detalles del comprobante creado
```

---

## 🛡️ Seguridad

### Autenticación
- **Requerido**: JWT token válido + API Key válida
- El cliente está identificado por el API Key
- El usuario está identificado por el JWT token

### Aislamiento Multi-tenant
- Cada cliente tiene su propia BD
- Los comprobantes se asocian a `client_id`
- Validaciones se ejecutan contra la BD del cliente específico

### Auditoría
- Cada comprobante creado se registra en logs de auditoría
- Se incluyen: usuario creador, fecha, hora, cliente, detalles

---

## 🔧 Especificidades de Implementación

### Campos por Defecto
- `tipodocumentointerno_id`: 18 (siempre para comprobantes contables)
- `estado_id`: 1 (siempre activo al crear)
- `tipo_documento`: NULL (para conceptos directos)
- `documento_id`: NULL (sin vinculación a documentos)
- `updated_at`: NULL (comprobantes no se actualizan)

### Inmutabilidad
- No hay endpoints de actualización o eliminación
- Los comprobantes no pueden modificarse después de creados
- Se deben crear nuevos comprobantes de ajuste si es necesario

### Proveedor/Tercero
- Sigue el esquema `ProveedorRequest` como en otros módulos
- Se crea o actualiza automáticamente si no existe
- El `proveedor_id` se almacena en `proveedors_id` del concepto

---

## 📈 Ejemplo Completo

**Solicitud**:
```bash
curl -X POST http://localhost:8000/api/v1/accounting-vouchers/create \
  -H "Authorization: Bearer eyJ..." \
  -H "X-API-Key: sk_123456..." \
  -H "Content-Type: application/json" \
  -d '{
    "fechacreaciondocumento": "2024-12-25",
    "creado_por_id": 1,
    "referencia": "AJUSTE-DEUDA-2024",
    "descripcion": "Ajuste manual: reducción de deuda",
    "conceptos": [
      {
        "subcuenta_id": 2105,
        "descripcion": "Reducción CxP - Cliente X",
        "valordebitos": 500000,
        "valorcreditos": 0,
        "proveedor": {
          "nombre": "CLIENTE X",
          "identificacion": "123456789",
          "tipodocumento_id": 6,
          "vinculocomercial_id": 3,
          "telefonocelular": "3001111111",
          "contactoemail": "cliente@x.com",
          "pais_id": 46
        },
        "cencosto_id": 1
      },
      {
        "subcuenta_id": 1105,
        "descripcion": "Ingreso bancario - descuento",
        "valordebitos": 0,
        "valorcreditos": 500000,
        "proveedor": {
          "nombre": "CLIENTE X",
          "identificacion": "123456789",
          "tipodocumento_id": 6,
          "vinculocomercial_id": 3,
          "telefonocelular": "3001111111",
          "contactoemail": "cliente@x.com",
          "pais_id": 46
        },
        "cencosto_id": 1
      }
    ]
  }'
```

**Respuesta**:
```json
{
  "success": true,
  "message": "Accounting voucher created successfully",
  "data": {
    "voucher_id": 789,
    "referencia": "AJUSTE-DEUDA-2024",
    "conceptos_count": 2,
    "fechacreaciondocumento": "2024-12-25",
    "processing_time_ms": 187
  }
}
```

---

## 📚 Tablas de Base de Datos

### `contablecomprobantecontable`
- `id`: Identificador único
- `fechacreaciondocumento`: Fecha del documento
- `creado_por`: FK a `users.id`
- `estado_id`: FK a `estados.id` (1=activo)
- `descripcion`: Notas del comprobante
- `referencia`: Identificador único varchar(100)
- `client_id`: FK a `clients.id`
- `tipodocumentointerno_id`: 18 para comprobantes contables
- `documentointerno_id`: NULL para conceptos directos
- `cierre`: Boolean para comprobantes de cierre
- `fecha_inicio`, `fecha_fin`: Período de cierre
- `created_at`: Timestamp de creación
- `updated_at`: NULL (no se actualiza)

### `contablecomprobantecontableconceptos`
- `id`: Identificador único
- `contablecomprobantecontable_id`: FK al comprobante
- `subcuenta_id`: FK a `contablesubcuentas.id`
- `descripcion`: Descripción del movimiento
- `sede_id`: FK a `sedes.id` (opcional)
- `cencosto_id`: FK a `cencostos.id`
- `proveedors_id`: FK a `proveedors.id`
- `empleados_id`: FK a `empleados.id` (opcional)
- `valorcreditos`: Monto del crédito
- `valordebitos`: Monto del débito
- `concepto_id`: ID del concepto (opcional)
- `tipoconcepto_id`: Tipo de concepto
- `tipo_documento`: NULL para conceptos directos
- `documento_id`: NULL para conceptos directos

---

## 🚀 Próximas Extensiones Posibles

1. **Endpoints de Consulta**: GET para listar/obtener comprobantes
2. **Generación de PDF**: Descargar comprobante como PDF
3. **Búsqueda Avanzada**: Filtrar por fecha, referencia, proveedor
4. **Reportes**: Resúmenes contables de comprobantes
5. **Recalcificación de Saldos**: Ajuste automático de saldos de terceros
```
