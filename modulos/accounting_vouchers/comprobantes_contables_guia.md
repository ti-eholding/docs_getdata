# 📋 Guía de Comprobantes Contables

## Descripción General

Los comprobantes contables son documentos que formalizan y registran movimientos contables en el sistema. Permiten crear asientos contables manuales para documentar transacciones que no se originan automáticamente de otros procesos (facturas, ingresos, egresos, etc.).

---

## 🏗️ Estructura de Tablas

### Tabla Principal: `contablecomprobantecontable`

Almacena el encabezado de cada comprobante contable.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | INT | ID único del comprobante |
| `fechacreaciondocumento` | DATE | Fecha de creación del comprobante |
| `creado_por` | INT (FK) | Usuario que creó el documento (referencia a `users.id`) |
| `estado_id` | INT (FK) | Estado del comprobante (referencia a `estados.id`) |
| `descripcion` | TEXT | Descripción o notas del comprobante |
| `referencia` | VARCHAR(100) | Referencia única/identificador del comprobante |
| `client_id` | INT (FK) | Cliente/empresa propietaria (referencia a `clients.id`) |
| `tipodocumentointerno_id` | INT | Tipo de documento interno (si está vinculado) |
| `documentointerno_id` | INT | ID del documento interno vinculado |
| `cierre` | BOOLEAN | Indica si es un comprobante de cierre (default: false) |
| `fecha_inicio` | DATE | Fecha de inicio del período de cierre |
| `fecha_fin` | DATE | Fecha de fin del período de cierre |
| `created_at` | TIMESTAMP | Fecha de creación del registro |
| `updated_at` | NULL | No se actualiza (const UPDATED_AT = null) |

### Tabla de Detalles: `contablecomprobantecontableconceptos`

Almacena los movimientos contables individuales (débitos y créditos) dentro de un comprobante.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | INT | ID único del concepto |
| `contablecomprobantecontable_id` | INT (FK) | ID del comprobante padre |
| `subcuenta_id` | INT (FK) | Subcuenta contable afectada (referencia a `contablesubcuentas.id`) |
| `descripcion` | TEXT | Descripción del movimiento |
| `sede_id` | INT (FK) | Sede de operación (referencia a `sedes.id`, nullable) |
| `cencosto_id` | INT (FK) | Centro de costo (referencia a `cencostos.id`) |
| `proveedors_id` | INT (FK) | Tercero/proveedor vinculado (referencia a `proveedors.id`) |
| `empleados_id` | INT (FK) | Empleado vinculado (referencia a `empleados.id`, nullable) |
| `valorcreditos` | DECIMAL | Valor acreditado en la subcuenta |
| `valordebitos` | DECIMAL | Valor debitado en la subcuenta |
| `concepto_id` | INT | ID del concepto (si aplica) |
| `tipoconcepto_id` | INT | Tipo de concepto |
| `tipo_documento` | INT | Tipo de documento vinculado (3=FV, 4=FC, 2=DS, 8=RC, 1=CE) |
| `documento_id` | INT | ID del documento vinculado |

---

## 🔄 Tablas Relacionadas

El sistema de comprobantes contables se relaciona con múltiples documentos:

### Documentos que pueden vincularse:

```
┌─────────────────────────────────────────────────────┐
│           COMPROBANTE CONTABLE (CC)                 │
│         (contablecomprobantecontable)               │
│                                                     │
│  Puede contener conceptos vinculados a:            │
├─────────────────────────────────────────────────────┤
│  • Facturas de Venta (FV) - tipo_documento = 3    │
│    └─ Tabla: facturas                             │
│                                                    │
│  • Facturas de Compra (FC) - tipo_documento = 4   │
│    └─ Tabla: contablefacturas                     │
│                                                    │
│  • Documentos Soporte (DS) - tipo_documento = 2   │
│    └─ Tabla: contabledocsoportes                  │
│                                                    │
│  • Recibos de Caja (RC) - tipo_documento = 8      │
│    └─ Tabla: contableingresos                     │
│                                                    │
│  • Comprobantes de Egreso (CE) - tipo_documento = 1│
│    └─ Tabla: contableegresos                      │
│                                                    │
│  • Conceptos Contables Directos                   │
│    └─ Sin vinculación a documento                 │
└─────────────────────────────────────────────────────┘
```

### Otras tablas importantes:

- **contablesubcuentas**: Define las subcuentas contables donde se registran débitos/créditos
- **cencostos**: Centros de costo para clasificación analítica
- **sedes**: Ubicaciones o puntos operativos
- **proveedors**: Terceros involucrados en la transacción
- **empleados**: Empleados vinculados a los movimientos
- **users**: Usuario que creó el documento
- **estados**: Estados posibles del comprobante

---

## 📝 Proceso de Creación

### 1. **Acceso a la Interfaz**
   - Ruta: `/contable/comprobantecontable/create`
   - Controlador: `ComprobanteContableController@create`
   - Visualización de sedes y centros de costo disponibles

### 2. **Validación Inicial**
   ```php
   $rules = [
       'conceptos' => 'required_without:documentos|array',      // Se requiere uno u otro
       'documentos' => 'required_without:conceptos|array',
       'referencia' => 'required|string|max:100',
       'fechacreaciondocumento' => 'required|date',
       'descripcion' => 'nullable|string'
   ];
   ```

### 3. **Dos Modos de Creación**

#### **Modo A: Conceptos Contables Directos**
   - Agregar movimientos contables manuales directamente
   - Especificar subcuenta, débito/crédito, centro de costo, sede
   - Vinculación opcional a terceros

#### **Modo B: Vinculación con Documentos**
   - Seleccionar documentos existentes (FV, FC, DS, RC, CE)
   - Buscar por proveedor o documento específico
   - Registrar conceptos contables basados en el documento

### 4. **Proceso de Almacenamiento** (`store()` method)

```
1. Iniciar transacción (DB::beginTransaction)
   │
2. Validar datos de entrada
   │
3. Verificar que el período no esté cerrado
   │ └─ ContableCierreController::verificarPeriodoCerrado()
   │
4. Crear registro en contablecomprobantecontable
   │ ├─ fechacreaciondocumento
   │ ├─ creado_por (usuario logueado)
   │ ├─ estado_id = 1 (activo)
   │ ├─ referencia (proporcionada)
   │ ├─ descripcion
   │ └─ client_id (empresa del usuario)
   │
5. Procesar documentos vinculados (si aplica)
   │ └─ Para cada documento:
   │    ├─ Buscar proveedor por proveedorkey
   │    ├─ Crear concepto en contablecomprobantecontableconceptos
   │    └─ Llamar: actulizarSaldoDocumento()
   │
6. Procesar conceptos directos (si aplica)
   │ └─ Para cada concepto:
   │    ├─ Buscar proveedor
   │    └─ Crear concepto en contablecomprobantecontableconceptos
   │
7. Commit de transacción
   │
8. Registrar logs en DocumentoLogController
   │
9. Retornar respuesta JSON
```

---

## 🔗 Actualización de Saldos

### Método: `actulizarSaldoDocumento()`

Cuando un comprobante contable se vincula a un documento, actualiza automáticamente los saldos del documento:

```php
function actulizarSaldoDocumento($tipodocumentointerno, $documento, $valor, $comprobante, $subcuenta)
```

#### Documentos Impactados:

| Tipo | Tabla | Campos Actualizados |
|------|-------|-------------------|
| 3 (FV) | `facturas` | valorabonado ↑, valorporpagar ↓ |
| 4 (FC) | `contablefacturas` | abonado ↑, porpagar ↓ |
| 2 (DS) | `contabledocsoportes` | abonado ↑, porpagar ↓ |
| 8 (RC) | `contableingresos` | valorporcruzar ↓ + nuevo detalle |
| 1 (CE) | `contableegresos` | valorporcruzar ↓ + nuevo detalle |

#### Para Ingresos (8) y Egresos (1):
- Se crea un registro en la tabla de detalles
  - `contableingresodetalles` (para RC)
  - `contableegresosdetalles` (para CE)
- Incluye la subcuenta y el comprobante como referencia

---

## 📊 Visualización y Reporte

### Listar Comprobantes
- **Ruta**: `GET /contable/comprobantecontable`
- **Método**: `datatable()`
- **Incluye**: Conceptos, autor, tipo documento vinculado
- **Ordenamiento**: Más recientes primero

### Generar PDF
- **Ruta**: `GET /contable/comprobantecontable/pdf/{id}`
- **Información en el PDF**:
  - Encabezado del comprobante
  - Todos los conceptos (débitos/créditos)
  - Total de movimientos
  - Documentos referenciados (si aplica)
  - Para facturas de venta: impuestos asociados

---

## 🔍 Búsqueda de Documentos

### Búsqueda por Documento Específico
- **Ruta**: `GET /contable/comprobantecontable/busquedadocumento/`
- **Parámetros**:
  - `tipodocumentointerno`: tipo de documento (1-8)
  - `documento`: ID del documento
- **Retorna**: Datos del documento con subcuentas y saldos

### Búsqueda por Tercero
- **Ruta**: `GET /contable/comprobantecontable/buscardocumentoportercero/`
- **Parámetros**:
  - `tipodocumentointerno`: tipo de documento
  - `tercerokey`: proveedorkey del tercero
- **Retorna**: Lista de documentos del tercero seleccionado

---

## 🛡️ Validaciones

1. **Transacción Obligatoria**: Uno de `conceptos` o `documentos` debe estar presente
2. **Referencia**: Máximo 100 caracteres, obligatoria
3. **Fecha**: Debe ser una fecha válida y no puede estar en período cerrado
4. **Proveedor**: Todo concepto debe estar vinculado a un proveedor válido
5. **Valores**: Se convierten usando `monedaToNumberFormat()`
6. **Subcuenta**: Debe existir en la tabla de subcuentas

---

## 📈 Flujo Completo de Ejemplo

```
USUARIO CREA COMPROBANTE CONTABLE
    ↓
INGRESA DATOS:
    - Referencia: "ADJ-2024-001"
    - Fecha: 2024-12-20
    - Descripción: "Ajuste por error en registro"
    ↓
AGREGA CONCEPTOS:
    Concepto 1:
        - Subcuenta: 2105-01 (Cuentas por pagar)
        - Débito: $1,000,000
        - Proveedor: "Acme Corp"
        - Centro de Costo: "Operaciones"
    
    Concepto 2:
        - Subcuenta: 1105-02 (Bancos)
        - Crédito: $1,000,000
        - Proveedor: "Acme Corp"
    ↓
SISTEMA VALIDA:
    ✓ Datos completos y válidos
    ✓ Período no cerrado
    ✓ Saldos débito = crédito
    ✓ Proveedor existe
    ↓
ALMACENA EN BD:
    1. Crea registro en contablecomprobantecontable
    2. Crea 2 registros en contablecomprobantecontableconceptos
    3. Registra en tablageneraldemovimientos
    4. Inserta logs en DocumentoLog
    ↓
RETORNA JSON:
    {
        "estado": true,
        "mensaje": "El comprobante se procesó correctamente"
    }
    ↓
USUARIO VISUALIZA EN LISTADO:
    - Referencia: ADJ-2024-001
    - Fecha: 20/12/2024
    - Autor: [Usuario]
    - Acciones: Ver PDF
```

---

## 🔐 Seguridad y Auditoría

### Control de Acceso
- Requiere autenticación de usuario (`Auth::check()`)
- Aislamiento por cliente: `client_id = Auth::user()->cliente_id`

### Auditoría
- Cada concepto registrado en `DocumentoLogController`
- Incluye IP de origen (`$request->ip()`)
- Rastrea datos anteriores y nuevos
- Identificador de documento: tipo 14 (comprobante contable)

### Validaciones de Seguridad
- CSRF token requerido
- Trimming de espacios en descripción
- Validación de tipos de dato
- Conversión segura de valores monetarios

---

## 🐛 Manejo de Errores

Los errores se capturan en try-catch:

```php
try {
    // Operaciones...
} catch(Exception $e){
    DB::rollback();  // Deshace transacción
    return response()->json([
        'estado' => false,
        'mensaje' => $e->getMessage(),
        'evento' => $e->getLine()
    ], 200);
}
```

Errores comunes:
- "Los conceptos del documento son obligatorio"
- "No se encontró el proveedor"
- "La subcuenta no existe"
- "El período contable está cerrado"
- "Error al actualizar el saldo del documento"

---

## 📋 Estados Posibles

- **1**: Activo (estado_id = 1, asignado al crear)
- Otros estados disponibles en tabla `estados`

---

## 🔧 Configuración de Fechas

```php
protected $casts = [
    'cierre' => 'boolean',
    'fecha_inicio' => 'date',
    'fecha_fin' => 'date',
    'fechacreaciondocumento' => 'date',
];
```

Los atributos de fecha se castean automáticamente a objetos Date de Laravel.

---

## 📚 Archivos Relacionados

- **Modelo**: [app/Contablecomprobantecontable.php](app/Contablecomprobantecontable.php)
- **Conceptos**: [app/Contablecomprobantecontableconceptos.php](app/Contablecomprobantecontableconceptos.php)
- **Controlador**: [app/Http/Controllers/ComprobanteContableController.php](app/Http/Controllers/ComprobanteContableController.php)
- **Vistas**: `resources/views/contable/comprobantecontable/`
- **Migraciones**: 
  - [database/migrations/2025_10_16_113052_add_cierre_fields_to_contablecomprobantecontable_table.php](database/migrations/2025_10_16_113052_add_cierre_fields_to_contablecomprobantecontable_table.php)

---

## 🚀 Próximas Acciones

Para trabajar con comprobantes contables:

1. **Listar**: `GET /contable/comprobantecontable` (vista index)
2. **Crear**: `GET /contable/comprobantecontable/create` → Formulario
3. **Guardar**: `POST /contable/comprobantecontable/create` → BD
4. **Ver Datos**: `GET /contable/comprobantecontable/datatable` (AJAX)
5. **Imprimir**: `GET /contable/comprobantecontable/pdf/{id}` (PDF)
6. **Buscar Doc**: `GET /contable/comprobantecontable/busquedadocumento/` (AJAX)
7. **Buscar Tercero**: `GET /contable/comprobantecontable/buscardocumentoportercero/` (AJAX)

