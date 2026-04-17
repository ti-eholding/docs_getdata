# 🏗️ Arquitectura del Módulo de Comprobantes Contables

## Diagrama de Flujo de Creación

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENTE API                               │
│  (POST /api/v1/accounting-vouchers/create)                      │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────┐
        │   Validación de Autenticación  │
        │  (JWT + API Key verificados)   │
        └────────┬───────────────────────┘
                 │
                 ▼
        ┌────────────────────────────────┐
        │ Check Rate Limiting            │
        └────────┬───────────────────────┘
                 │
                 ▼
        ┌────────────────────────────────┐
        │ Validación Pydantic            │
        │ (Estructura básica)            │
        └────────┬───────────────────────┘
                 │
                 ▼
        ┌────────────────────────────────┐
        │ AccountingVoucherService       │
        │ .create_voucher()              │
        └────────┬───────────────────────┘
                 │
                 ▼
        ┌────────────────────────────────┐
        │ validate_voucher()             │
        │ - Validar usuario existe       │
        │ - Validar conceptos            │
        │ - Validar equilibrio D=C       │
        └────────┬───────────────────────┘
                 │
         ┌───────┴────────┐
         │ ¿Válido?       │
         └───┬────────┬───┘
             │        │
         Sí  │        │  No
             │        └──────┬──────────────────────┐
             │               │                      │
             ▼               ▼                      │
        ┌─────────┐     ┌────────────┐             │
        │ Conectar│     │ Retornar   │             │
        │ a BD    │     │ Errores 400│             │
        └────┬────┘     └────────────┘             │
             │                                     │
             ▼                                     │
        ┌─────────────────────┐                    │
        │ BEGIN TRANSACTION   │                    │
        └────────┬────────────┘                    │
                 │                                 │
                 ▼                                 │
        ┌──────────────────────────────┐           │
        │ INSERT contablecomprobante   │           │
        │ contable (header)            │           │
        │ → Retorna voucher_id         │           │
        └────────┬─────────────────────┘           │
                 │                                 │
                 ▼                                 │
        ┌──────────────────────────────┐           │
        │ FOR EACH Concept:            │           │
        │  1. Get/Create Provider      │           │
        │  2. INSERT Concept Detail    │           │
        │  3. Continue...              │           │
        └────────┬─────────────────────┘           │
                 │                                 │
                 ▼                                 │
        ┌──────────────────────────────┐           │
        │ INSERT Audit Log             │           │
        └────────┬─────────────────────┘           │
                 │                                 │
                 ▼                                 │
        ┌──────────────────────────────┐           │
        │ COMMIT TRANSACTION           │           │
        └────────┬─────────────────────┘           │
                 │                                 │
                 ▼                                 │
        ┌──────────────────────────────┐           │
        │ Retornar 200 + voucher_id    │           │
        │ + referencia + metadata      │           │
        └──────────────────────────────┘           │
```

---

## Capas de la Aplicación

```
┌─────────────────────────────────────────────────────┐
│                    Capa de Presentación             │
│          (FastAPI - app/api/routes/)                │
│  - Endpoint: POST /accounting-vouchers/create       │
│  - Autenticación: JWT + API Key                     │
│  - Rate Limiting                                    │
└────────────────────┬────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────┐
│                Capa de Validación                   │
│       (Pydantic Models - app/models/)               │
│  - VoucherConcept                                   │
│  - AccountingVoucherRequest                         │
│  - Validadores de campo                            │
└────────────────────┬────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────┐
│                Capa de Lógica de Negocio           │
│      (Services - app/services/)                     │
│  - AccountingVoucherService                         │
│  - validate_voucher()                               │
│  - validate_concept()                               │
│  - create_voucher()                                 │
└────────────────────┬────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────┐
│                Capa de Integración                  │
│  - ProviderService (crear/actualizar proveedores)  │
│  - AuditLogger (registrar operaciones)              │
│  - DatabaseManager (conexiones multi-tenant)        │
└────────────────────┬────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────┐
│                Capa de Base de Datos                │
│            (PostgreSQL Multi-tenant)                │
│  - contablecomprobantecontable                      │
│  - contablecomprobantecontableconceptos             │
│  - tablas de validación (sedes, cencostos, etc)     │
└─────────────────────────────────────────────────────┘
```

---

## Estructura de Datos

```
┌─────────────────────────────────────────┐
│   AccountingVoucherRequest              │
├─────────────────────────────────────────┤
│ - fechacreaciondocumento: date          │
│ - creado_por_id: int                    │
│ - referencia: str (unique)              │
│ - descripcion: Optional[str]            │
│ - tipodocumentointerno_id: int = 18     │
│ - estado_id: int = 1                    │
│ - cierre: bool = False                  │
│ - conceptos: List[VoucherConcept]       │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   VoucherConcept (para cada línea)      │
├─────────────────────────────────────────┤
│ - subcuenta_id: int [FK]                │
│ - descripcion: str                      │
│ - valordebitos: Decimal (MUTEX)         │
│ - valorcreditos: Decimal (MUTEX)        │
│ - proveedor: ProveedorRequest           │
│ - sede_id: Optional[int] [FK]           │
│ - cencosto_id: int [FK]                 │
│ - empleados_id: Optional[int] [FK]      │
│ - concepto_id: Optional[int]            │
│ - tipoconcepto_id: Optional[int]        │
└─────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│   ProveedorRequest (JSON schema)        │
├─────────────────────────────────────────┤
│ - id: Optional[int]                     │
│ - nombre: str                           │
│ - identificacion: str (NIT/CC/CE)       │
│ - tipodocumento_id: int [FK]            │
│ - vinculocomercial_id: int              │
│ - telefonocelular: str                  │
│ - contactoemail: str                    │
│ - pais_id: int [FK]                     │
│ - ... (20+ campos opcionales)           │
└─────────────────────────────────────────┘
```

---

## Validaciones en Cascada

```
Nivel 1: Pydantic (app/models/accounting_vouchers.py)
├─ Estructura básica del JSON
├─ Tipos de dato
├─ Formato de fechas
├─ Rango de valores (Decimal > 0)
├─ Longitud máxima de strings
└─ Validadores personalizados:
   ├─ valorcreditos: debit/credit mutex
   └─ conceptos: must have at least 1

Nivel 2: Validaciones de Referencias (app/services/)
├─ Usuario (users.id) existe y estado_id=1
├─ Por cada concepto:
│  ├─ Subcuenta (contablesubcuentas.id) existe
│  ├─ Centro de costo (cencostos.id) existe
│  ├─ Sede (sedes.id) existe si se proporciona
│  └─ Empleado (empleados.id) existe si se proporciona
└─ Proveedor se crea/actualiza automáticamente

Nivel 3: Validaciones de Lógica (app/services/)
├─ Sum(debitos) == Sum(creditos)
├─ Cada concepto tiene SOLO debit O credit
├─ Cada concepto tiene algún valor > 0
└─ Ningún conflicto de datos

Nivel 4: Transacción (PostgreSQL)
├─ ACID guarantee
├─ Rollback si algo falla
└─ Atomicidad completa
```

---

## Interacciones con Otros Módulos

```
┌──────────────────────────┐
│ accounting_vouchers.py   │
│      (Nuevo)             │
└───────────┬──────────────┘
            │
    ┌───────┴────────────┬──────────────┬───────────────┐
    │                    │              │               │
    ▼                    ▼              ▼               ▼
┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌──────────────┐
│ invoices.py │  │sales_orders. │  │auth.py      │  │providers.py  │
│  (Ref)      │  │py (Ref)      │  │(Auth)       │  │(ProviderSvc) │
└─────────────┘  └──────────────┘  └─────────────┘  └──────────────┘

    ▼                    ▼              ▼               ▼
┌─────────────────────────────────────────────────────────────┐
│           Módulos Compartidos                              │
├─────────────────────────────────────────────────────────────┤
│  - core/database.py (Conexiones multi-tenant)              │
│  - core/logging.py (Auditoría y logging)                   │
│  - models/responses.py (APIResponse estándar)              │
│  - models/providers.py (ProveedorRequest schema)           │
└─────────────────────────────────────────────────────────────┘
```

---

## Flujo Multi-Tenant

```
Cliente A (BD: esuite_client_a)
    │
    ├─ Request: POST /api/v1/accounting-vouchers/create
    │   ├─ Headers: X-API-Key: sk_client_a_...
    │   ├─ Body: {...}
    │   │
    │   └─ Identificación: client_code = "cliente_a"
    │      │
    │      ▼
    │   get_client_connection(client_code="cliente_a")
    │      │
    │      ├─ Busca config de cliente en tabla api_clients
    │      ├─ Obtiene database_config
    │      └─ Conecta a: esuite_client_a
    │         │
    │         ├─ INSERT contablecomprobantecontable
    │         │  (client_id = cliente_a)
    │         │
    │         └─ INSERT contablecomprobantecontableconceptos
    │            (con proveedor de cliente_a)

Cliente B (BD: esuite_client_b)
    │
    ├─ Request: POST /api/v1/accounting-vouchers/create
    │   ├─ Headers: X-API-Key: sk_client_b_...
    │   └─ Body: {...}
    │
    └─ Completamente aislado de Cliente A
       (Base de datos diferente, datos diferentes)
```

---

## Seguridad - Capas

```
┌─────────────────────────────────────────────┐
│          Seguridad en Capas                 │
├─────────────────────────────────────────────┤
│                                             │
│  Capa 1: Autenticación (main.py)            │
│  ├─ verify_api_key() - API Key válida      │
│  └─ get_current_user() - JWT válido         │
│                                             │
│  Capa 2: Rate Limiting (main.py)            │
│  └─ check_rate_limit() - Límite no excedido│
│                                             │
│  Capa 3: Validación (Pydantic)              │
│  └─ Estructura y tipos de datos             │
│                                             │
│  Capa 4: Referencias (Service)              │
│  └─ Validar todas las FKs en BD             │
│                                             │
│  Capa 5: Transacción (PostgreSQL)           │
│  └─ ACID guarantee + rollback si falla      │
│                                             │
│  Capa 6: Auditoría (logging)                │
│  └─ Registrar operación (quién, qué, cuándo)│
│                                             │
└─────────────────────────────────────────────┘
```

---

## Tablas de Base de Datos

```
┌────────────────────────────────────────────┐
│  contablecomprobantecontable               │
│  (Encabezado del comprobante)              │
├────────────────────────────────────────────┤
│ PK  id                                     │
│     fechacreaciondocumento (date)          │
│ FK  creado_por (users.id)                  │
│ FK  estado_id (estados.id)                 │
│     descripcion (text)                     │
│     referencia (varchar 100, unique)       │
│ FK  client_id (clients.id)                 │
│     tipodocumentointerno_id = 18           │
│     documentointerno_id (null)             │
│     cierre (boolean)                       │
│     fecha_inicio (date, nullable)          │
│     fecha_fin (date, nullable)             │
│     created_at (timestamp)                 │
│     updated_at (null)                      │
└────────────────────────────────────────────┘
            │
            │ 1:N
            │
            ▼
┌────────────────────────────────────────────┐
│  contablecomprobantecontableconceptos      │
│  (Detalles del comprobante)                │
├────────────────────────────────────────────┤
│ PK  id                                     │
│ FK  contablecomprobantecontable_id         │
│ FK  subcuenta_id (contablesubcuentas.id)   │
│     descripcion (text)                     │
│ FK  sede_id (sedes.id, nullable)           │
│ FK  cencosto_id (cencostos.id)             │
│ FK  proveedors_id (proveedors.id)          │
│ FK  empleados_id (empleados.id, nullable)  │
│     valorcreditos (decimal)                │
│     valordebitos (decimal)                 │
│     concepto_id (int, nullable)            │
│     tipoconcepto_id (int, nullable)        │
│     tipo_documento (null) ← siempre NULL   │
│     documento_id (null) ← siempre NULL     │
└────────────────────────────────────────────┘
```

---

## Estados Posibles

```
Estado 1: ACTIVO (estado_id = 1)
├─ Comprobante creado correctamente
├─ Conceptos registrados
├─ Listo para consulta
└─ ⚠️ Inmutable - no se puede modificar

Estados Futuros (si se extienden):
├─ 2: ANULADO
├─ 3: CANCELADO
└─ 4: CERRADO
```

---

## Códigos de Error

```
╔════════════════════════════════════════════╗
║        Códigos de Error del Módulo        ║
╠════════════════════════════════════════════╣
║                                            ║
║  DEBIT_CREDIT_CONFLICT                     ║
║  → Ambos débito y crédito > 0 en concepto ║
║                                            ║
║  NO_AMOUNT_PROVIDED                        ║
║  → Ambos débito y crédito = 0              ║
║                                            ║
║  UNBALANCED_VOUCHER                        ║
║  → Total débitos ≠ Total créditos          ║
║                                            ║
║  SUBCUENTA_NOT_FOUND                       ║
║  → Subcuenta no existe o está inactiva     ║
║                                            ║
║  CENCOSTO_NOT_FOUND                        ║
║  → Centro de costo no existe o inactivo    ║
║                                            ║
║  SEDE_NOT_FOUND                            ║
║  → Sede no existe o está inactiva          ║
║                                            ║
║  EMPLEADO_NOT_FOUND                        ║
║  → Empleado no existe o está inactivo      ║
║                                            ║
║  USER_NOT_FOUND                            ║
║  → Usuario creador no existe o inactivo    ║
║                                            ║
║  VALIDATION_ERROR                          ║
║  → Error general de validación             ║
║                                            ║
╚════════════════════════════════════════════╝
```

---

## Performance

```
Operación: INSERT comprobante + 2 conceptos

┌─────────────────────────────────────┐
│ Fase 1: Validación Pydantic         │  ~10 ms
├─────────────────────────────────────┤
│ Fase 2: Validaciones de BD          │  ~40 ms
│  ├─ Verificar usuario               │
│  ├─ Verificar subcuentas (×2)       │
│  └─ Verificar centros de costo (×2) │
├─────────────────────────────────────┤
│ Fase 3: Creación de proveedores     │  ~30 ms
│  └─ Get/Create provider (×2)        │
├─────────────────────────────────────┤
│ Fase 4: INSERT en BD (transacción)  │  ~100 ms
│  ├─ INSERT comprobante              │
│  ├─ INSERT conceptos (×2)           │
│  └─ INSERT audit log                │
├─────────────────────────────────────┤
│ Fase 5: Respuesta y serialización   │  ~20 ms
├─────────────────────────────────────┤
│ TOTAL APROXIMADO                    │  ~200 ms
└─────────────────────────────────────┘

Escalabilidad:
- +1 concepto: +50 ms
- Válido para hasta 100 conceptos/comprobante
```

---

**Diagrama actualizado**: 2024-12-25  
**Compatibilidad**: Python 3.8+, FastAPI 0.100+, PostgreSQL 12+
