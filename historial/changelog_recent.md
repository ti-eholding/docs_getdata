# Registro de Cambios Recientes - ESuite GetData API

## Fecha: 2025-10-24

### 🔒 Seguridad en Autenticación

#### Archivos Modificados:
- `app/api/routes/auth.py`
- `app/models/auth.py`

#### Cambios Implementados:

##### 1. Nueva Función de Sanitización de Datos (`app/api/routes/auth.py`)

**Función agregada:**
```python
def sanitize_user_data(user_dict: dict) -> dict:
    """
    Remove sensitive data from user dictionary

    Args:
        user_dict: User data dictionary from database

    Returns:
        dict: User data without sensitive fields
    """
    # Create a copy to avoid modifying original
    safe_user = dict(user_dict)

    # Remove sensitive fields
    sensitive_fields = ['password_hash', 'password', 'is_superuser']
    for field in sensitive_fields:
        safe_user.pop(field, None)

    return safe_user
```

**Propósito:**
- Eliminar campos sensibles antes de devolver datos de usuario
- Prevenir exposición de contraseñas hasheadas
- Ocultar información de permisos administrativos

##### 2. Actualización de `authenticate_user`

**Antes:**
```python
return dict(user)
```

**Después:**
```python
# Return sanitized user data (without password_hash and other sensitive fields)
return sanitize_user_data(dict(user))
```

##### 3. Mejoras en Endpoint `/auth/login`

**Eliminado:**
- Log inseguro que mostraba toda la información del usuario: `logger.info("User", user=user)`

**Agregado:**
- Comentario de seguridad documentando que la función retorna datos sanitizados

##### 4. Actualización de Modelo `UserResponse` (`app/models/auth.py`)

**Agregado:**
```python
class Config:
    from_attributes = True
```

#### Campos Sensibles Removidos:

1. **`password_hash`** - Hash de contraseña del usuario
2. **`password`** - Contraseña en texto plano (si existiera)
3. **`is_superuser`** - Información de permisos administrativos

#### Comportamiento Antes y Después:

**ANTES:**
```json
// Datos internos logueados incluían:
{
  "id": 1,
  "username": "admin",
  "email": "admin@example.com",
  "password_hash": "$2b$12$...",  // ❌ SENSIBLE
  "is_superuser": true,             // ❌ SENSIBLE
  "is_active": true
}
```

**DESPUÉS:**
```json
// Datos sanitizados:
{
  "id": 1,
  "username": "admin",
  "email": "admin@example.com",
  "full_name": "Administrator",
  "is_active": true,
  "created_at": "2024-01-01T00:00:00",
  "last_login": "2024-01-15T10:30:00"
  // ✅ NO password_hash
  // ✅ NO is_superuser
}
```

#### Endpoints Afectados:

✅ **`POST /auth/login`** - Ahora devuelve datos sanitizados
✅ **Logs de autenticación** - No contienen información sensible

#### Endpoints NO Afectados (Intencional):

Los siguientes endpoints administrativos SÍ continúan mostrando `is_superuser` porque requieren autenticación de admin:
- `GET /admin-users`
- `GET /admin-users/{user_id}`
- `POST /admin-users`
- `PUT /admin-users/{user_id}`

---

### 📄 Nueva Documentación de API

#### Archivo Creado:
- `API_ENDPOINTS_DOCUMENTATION.md`

#### Contenido:

Documentación completa de todos los endpoints de Invoice y Batch Management, incluyendo:

1. **Endpoints de Invoices:**
   - Validación de facturas
   - Procesamiento individual
   - Procesamiento por lote
   - Verificación de estado DIAN
   - Endpoints específicos para datos base64

2. **Endpoints de Batches:**
   - Listar lotes
   - Obtener detalles de lote
   - Obtener resumen de lote
   - Eliminar lote

3. **Modelos de Datos:**
   - InvoiceDetail
   - PaymentMethod
   - TaxRetention
   - Formato de datos Base64

4. **Formato de Respuestas:**
   - Respuestas exitosas
   - Respuestas de error
   - Errores de validación

5. **Manejo de Errores:**
   - Códigos HTTP comunes
   - Códigos de error específicos
   - Ejemplos de respuestas de error

6. **Rate Limiting:**
   - Headers de rate limit
   - Respuestas cuando se excede el límite

7. **Ejemplos Completos:**
   - Ejemplos con cURL
   - Ejemplos con Python (requests)
   - Ejemplos con JavaScript/Node.js (axios)

#### Actualización de Ejemplos:

Todos los ejemplos fueron actualizados para reflejar:
- `consecutivo` como **integer** (no string)
- Ejemplos: `"consecutivo": 1` en lugar de `"consecutivo": "F001-00000001"`

---

### 📝 Notas de Implementación

#### Seguridad:

1. **Prevención de Exposición de Contraseñas:**
   - `password_hash` nunca se devuelve en respuestas de login
   - No se loguea en archivos de log

2. **Ocultación de Permisos:**
   - `is_superuser` no se expone en el login
   - Reduce superficie de ataque para enumeración de privilegios

3. **Separación de Responsabilidades:**
   - Endpoints administrativos SÍ devuelven `is_superuser` (solo para admins autenticados)
   - Endpoint de login NO devuelve información sensible

#### Compatibilidad:

- **Sin Breaking Changes:** Los cambios son retrocompatibles
- **Mejora de Seguridad:** Solo elimina información sensible, no altera funcionalidad

---

### 🔄 Estado Actual del Repositorio

#### Archivos Modificados (No Staged):
1. `README.md` - Cambios adicionales en documentación
2. `app/api/routes/auth.py` - Sanitización de datos de usuario
3. `app/models/auth.py` - Config en UserResponse

#### Archivos Sin Rastrear:
1. `API_ENDPOINTS_DOCUMENTATION.md` - Nueva documentación completa de API

---

### 📋 Próximos Pasos Sugeridos

1. **Revisar y agregar archivos al stage:**
   ```bash
   git add app/api/routes/auth.py app/models/auth.py
   git add API_ENDPOINTS_DOCUMENTATION.md
   ```

2. **Crear commit de seguridad:**
   ```bash
   git commit -m "Security: Sanitización de datos sensibles en autenticación"
   ```

3. **Crear commit de documentación:**
   ```bash
   git commit -m "Docs: Agregar documentación completa de endpoints API"
   ```

---

### ✅ Validaciones Implementadas

#### Validación de CUFE (Comprometido en el último commit):

**Archivo:** `app/models/invoices.py`

**Validador:**
```python
@validator('diancufe')
def validate_diancufe(cls, v):
    """Validate that CUFE is not empty or whitespace"""
    if not v or not v.strip():
        raise ValueError('CUFE (diancufe) cannot be empty or whitespace')
    return v.strip()
```

**Validación en Servicio:** `app/services/invoice_service.py`
```python
# Validate CUFE is not empty (additional check beyond Pydantic validation)
if not invoice.diancufe or not invoice.diancufe.strip():
    errors.append(ValidationError(
        field="diancufe",
        message="CUFE (diancufe) is required and cannot be empty",
        code="CUFE_REQUIRED"
    ))
```

#### Validación de Monto Final:

**Archivo:** `app/models/invoices.py` (líneas 128-136)

**Validador:**
```python
@validator('valorfinal')
def validate_final_amount(cls, v, values):
    """Validate final amount calculation"""
    if 'valorinicial' in values and 'valordescuento' in values and 'valoriva' in values:
        expected = values['valorinicial'] - values['valordescuento'] + values['valoriva']
        if abs(v - expected) > Decimal('0.01'):
            raise ValueError('Final amount must equal initial - discount + IVA')
    return v
```

**Propósito:**
- Validar que el monto final de la factura sea correcto
- Fórmula: `valorfinal = valorinicial - valordescuento + valoriva`
- Tolerancia de error: 0.01 (1 centavo) para manejar redondeos

---

### 🔍 Código de Referencia

#### Ubicación de Validaciones:
- **Modelos:** `app/models/invoices.py`
- **Servicio:** `app/services/invoice_service.py`
- **Rutas:** `app/api/routes/invoices.py`

#### Ubicación de Sanitización:
- **Función:** `app/api/routes/auth.py:35-53`
- **Uso:** `app/api/routes/auth.py:100`
- **Modelo:** `app/models/auth.py:41-52`

---

## Resumen de Impacto

### Seguridad: ⬆️ Mejorada
- Eliminación de datos sensibles en respuestas de autenticación
- Prevención de exposición de contraseñas hasheadas
- Ocultación de información de permisos

### Documentación: ⬆️ Mejorada
- Nueva documentación completa de endpoints API
- Ejemplos actualizados con tipos correctos
- Guías de uso con múltiples lenguajes

### Validaciones: ⬆️ Mejoradas
- CUFE obligatorio con múltiples niveles de validación
- Validación de montos finales con tolerancia de redondeo
- Traceback completo para debugging

### Mantenibilidad: ⬆️ Mejorada
- Código más claro y documentado
- Funciones reutilizables para sanitización
- Mejor manejo de errores con traceback

---

**Generado el:** 2025-10-24
**Rama:** dev
**Último Commit:** 69f2a6192dc243ce31f05449a88882273ff12de0
