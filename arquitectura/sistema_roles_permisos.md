# Sistema de Roles y Permisos - is_superuser

## Descripción General

ESuite GetData API implementa un sistema de control de acceso basado en roles (RBAC) utilizando el campo `is_superuser` en la tabla `admin_users`. Este sistema define dos niveles de acceso para usuarios autenticados vía JWT.

---

## Roles de Usuario

### 1. **Superusuario** (`is_superuser = true`)

**Acceso completo** a todos los módulos de la API:

✓ **Módulos Administrativos**:
- `/api/v1/api-clients` - Gestión de clientes API
- `/api/v1/admin-users` - Gestión de usuarios administradores

✓ **Módulos de Operación**:
- `/api/v1/invoices` - Procesamiento de facturas
- `/api/v1/batches` - Gestión de lotes

✓ **Autenticación**:
- `/api/v1/auth/login` - Iniciar sesión
- `/api/v1/auth/validate` - Validar token JWT

✓ **Salud del Sistema**:
- `/api/v1/health` - Estado de la API

### 2. **Usuario Regular** (`is_superuser = false`)

**Acceso limitado** solo a módulos operacionales:

✓ **Módulos de Operación**:
- `/api/v1/invoices` - Procesamiento de facturas (requiere JWT + API Key)
- `/api/v1/batches` - Gestión de lotes (requiere JWT + API Key)

✓ **Autenticación**:
- `/api/v1/auth/login` - Iniciar sesión
- `/api/v1/auth/validate` - Validar token JWT

✓ **Salud del Sistema**:
- `/api/v1/health` - Estado de la API

✗ **SIN acceso a**:
- `/api/v1/api-clients` - Gestión de clientes API
- `/api/v1/admin-users` - Gestión de usuarios administradores

---

## Estructura de Base de Datos

### Tabla: admin_users

```sql
CREATE TABLE IF NOT EXISTS admin_users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    is_superuser BOOLEAN DEFAULT false,  -- ← Control de permisos
    last_login TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Campo clave**:
- `is_superuser`: `false` por defecto → Usuario regular
- `is_superuser`: `true` → Superusuario con privilegios completos

---

## Implementación del Control de Acceso

### Función: `require_superuser()`

**Ubicación**: `/home/gojofx/projects/eholding/esuite_getdata_api/app/core/auth.py:241`

```python
async def require_superuser(current_user: dict = Depends(get_current_user)) -> dict:
    """
    Dependency that requires the user to be a superuser

    Args:
        current_user: Current authenticated user from JWT

    Returns:
        dict: User information with is_superuser=True

    Raises:
        HTTPException: If user is not a superuser or not found
    """
    # Get full user data from database (includes is_superuser)
    user_data = await db_manager.get_admin_user_by_username(current_user["username"])

    if not user_data:
        logger.error("User not found in database",
                    username=current_user["username"])
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    if not user_data.get("is_superuser"):
        logger.warning("Non-superuser attempted to access admin endpoint",
                      username=current_user["username"])
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required for this operation"
        )

    # Add is_superuser to user dict for convenience
    current_user["is_superuser"] = True
    current_user["user_id"] = user_data.get("id")

    logger.info("Superuser access granted",
               username=current_user["username"])

    return current_user
```

**Características**:
1. Verifica que el usuario tenga JWT válido (via `get_current_user`)
2. Consulta la base de datos para obtener `is_superuser`
3. Rechaza con HTTP 403 si `is_superuser = false`
4. Retorna información del usuario si `is_superuser = true`

---

## Aplicación en Routers

### main.py - Configuración de Rutas

**Ubicación**: `/home/gojofx/projects/eholding/esuite_getdata_api/main.py:176-187`

```python
# Routers que requieren SUPERUSUARIO
app.include_router(
    api_clients.router,
    prefix="/api/v1",
    tags=["API Clients"],
    dependencies=[Depends(require_superuser)]  # ← Solo superusuarios
)

app.include_router(
    admin_users.router,
    prefix="/api/v1",
    tags=["Admin Users"],
    dependencies=[Depends(require_superuser)]  # ← Solo superusuarios
)

# Routers que requieren JWT + API Key (cualquier usuario autenticado)
app.include_router(
    invoices.router,
    prefix="/api/v1/invoices",
    tags=["Invoices"]
    # La autenticación se maneja dentro de cada endpoint con verify_jwt_and_api_key
)

app.include_router(
    batches.router,
    prefix="/api/v1/batches",
    tags=["Batches"]
    # La autenticación se maneja dentro de cada endpoint con verify_jwt_and_api_key
)

# Routers públicos o con autenticación propia
app.include_router(health.router, prefix="/api/v1/health", tags=["Health"])
app.include_router(auth.router, prefix="/api/v1", tags=["Authentication"])
```

---

## Matriz de Permisos

| Endpoint | Superusuario | Usuario Regular | Autenticación Requerida |
|----------|--------------|-----------------|-------------------------|
| `POST /api/v1/auth/login` | ✓ | ✓ | Ninguna (pública) |
| `GET /api/v1/auth/validate` | ✓ | ✓ | JWT |
| `GET /api/v1/health` | ✓ | ✓ | Ninguna |
| **Invoices** | | | |
| `POST /api/v1/invoices/validate` | ✓ | ✓ | JWT + API Key |
| `POST /api/v1/invoices/single` | ✓ | ✓ | JWT + API Key |
| `POST /api/v1/invoices/batch` | ✓ | ✓ | JWT + API Key |
| `GET /api/v1/invoices/check-dian-status/{id}` | ✓ | ✓ | JWT + API Key |
| **Batches** | | | |
| `GET /api/v1/batches/` | ✓ | ✓ | JWT + API Key |
| `GET /api/v1/batches/{batch_id}` | ✓ | ✓ | JWT + API Key |
| `GET /api/v1/batches/{batch_id}/summary` | ✓ | ✓ | JWT + API Key |
| `DELETE /api/v1/batches/{batch_id}` | ✓ | ✓ | JWT + API Key |
| **API Clients (Admin)** | | | |
| `GET /api/v1/api-clients` | ✓ | ✗ | JWT + Superuser |
| `POST /api/v1/api-clients` | ✓ | ✗ | JWT + Superuser |
| `GET /api/v1/api-clients/{code}` | ✓ | ✗ | JWT + Superuser |
| `PUT /api/v1/api-clients/{code}` | ✓ | ✗ | JWT + Superuser |
| `DELETE /api/v1/api-clients/{code}` | ✓ | ✗ | JWT + Superuser |
| `POST /api/v1/api-clients/{code}/regenerate-key` | ✓ | ✗ | JWT + Superuser |
| **Admin Users (Admin)** | | | |
| `GET /api/v1/admin-users` | ✓ | ✗ | JWT + Superuser |
| `POST /api/v1/admin-users` | ✓ | ✗ | JWT + Superuser |
| `GET /api/v1/admin-users/{id}` | ✓ | ✗ | JWT + Superuser |
| `PUT /api/v1/admin-users/{id}` | ✓ | ✗ | JWT + Superuser |
| `DELETE /api/v1/admin-users/{id}` | ✓ | ✗ | JWT + Superuser |
| `PATCH /api/v1/admin-users/{id}/password` | ✓ | ✗ | JWT + Superuser |

**Leyenda**:
- ✓ Permitido
- ✗ Denegado (HTTP 403)

---

## Flujos de Autenticación

### Flujo 1: Superusuario Accede a Endpoint Admin

```
1. Usuario hace login
   POST /api/v1/auth/login
   Body: { username: "admin@example.com", password: "..." }

2. API valida credenciales y genera JWT
   Response: { access_token: "eyJhbGc...", ... }

3. Usuario solicita listar clientes API
   GET /api/v1/api-clients
   Headers:
     Authorization: Bearer eyJhbGc...

4. FastAPI ejecuta dependencias en orden:
   a. verify_jwt_dependency() → Valida JWT ✓
   b. get_current_user() → Extrae username del JWT ✓
   c. require_superuser() → Consulta DB:
      - admin_users WHERE username = '...'
      - is_superuser = true ✓

5. Endpoint ejecuta lógica de negocio
   Response: { success: true, data: [...] }
```

### Flujo 2: Usuario Regular Intenta Acceder a Endpoint Admin

```
1. Usuario regular hace login
   POST /api/v1/auth/login
   Body: { username: "user@example.com", password: "..." }

2. API valida credenciales y genera JWT
   Response: { access_token: "eyJhbGc...", ... }

3. Usuario regular intenta crear cliente API
   POST /api/v1/api-clients
   Headers:
     Authorization: Bearer eyJhbGc...

4. FastAPI ejecuta dependencias:
   a. verify_jwt_dependency() → Valida JWT ✓
   b. get_current_user() → Extrae username del JWT ✓
   c. require_superuser() → Consulta DB:
      - admin_users WHERE username = 'user@example.com'
      - is_superuser = false ✗
      - logger.warning("Non-superuser attempted...")
      - HTTPException(403, "Superuser privileges required") ✗

5. Respuesta de error
   Status: 403 Forbidden
   Response: {
     "detail": "Superuser privileges required for this operation"
   }
```

### Flujo 3: Usuario Regular Accede a Invoices (Permitido)

```
1. Usuario regular hace login
   POST /api/v1/auth/login
   Response: { access_token: "eyJhbGc...", ... }

2. Usuario procesa factura
   POST /api/v1/invoices/single
   Headers:
     Authorization: Bearer eyJhbGc...
     X-API-Key: sk_client001_abc123

3. FastAPI ejecuta:
   a. verify_jwt_and_api_key() →
      - Valida JWT ✓
      - Valida API Key ✓
      - No verifica is_superuser (no requerido)

4. Endpoint ejecuta lógica de facturación
   Response: { success: true, ... }
```

---

## Verificación de is_superuser

### Consulta a Base de Datos

El valor de `is_superuser` **NO** se almacena en el JWT token. Se consulta de la base de datos en cada request que lo requiere:

```python
# En require_superuser()
user_data = await db_manager.get_admin_user_by_username(current_user["username"])

# Query ejecutado:
SELECT id, username, email, full_name,
       is_active, is_superuser,  # ← Consultado en cada request
       last_login, created_at, updated_at
FROM admin_users
WHERE username = $1
```

**Ventajas**:
- Cambios en permisos son inmediatos (no requiere re-login)
- Mayor seguridad (no se puede manipular el JWT para elevar privilegios)
- Auditoría centralizada en base de datos

**Desventajas**:
- Query adicional a DB por cada request a endpoints admin
- Latencia mínima adicional (~5-10ms)

---

## Logging y Auditoría

### Logs de Acceso Exitoso

```python
logger.info("Superuser access granted",
           username=current_user["username"])
```

**Ejemplo**:
```json
{
  "event": "Superuser access granted",
  "username": "admin@example.com",
  "timestamp": "2025-10-03T15:30:45Z",
  "level": "info"
}
```

### Logs de Acceso Denegado

```python
logger.warning("Non-superuser attempted to access admin endpoint",
              username=current_user["username"])
```

**Ejemplo**:
```json
{
  "event": "Non-superuser attempted to access admin endpoint",
  "username": "user@example.com",
  "timestamp": "2025-10-03T15:31:12Z",
  "level": "warning"
}
```

---

## Códigos de Error HTTP

| Código | Descripción | Cuándo ocurre |
|--------|-------------|---------------|
| 401 Unauthorized | "User not found" | Usuario en JWT no existe en DB |
| 403 Forbidden | "Superuser privileges required for this operation" | Usuario regular intenta acceder a endpoint admin |

---

## Swagger UI

### Comportamiento en Documentación Interactiva

Los endpoints de `api-clients` y `admin-users` **NO** muestran advertencias especiales en Swagger UI sobre el requisito de superusuario.

**Experiencia del usuario**:
1. Usuario regular se autentica en Swagger UI (obtiene JWT válido)
2. Intenta ejecutar `GET /api/v1/api-clients`
3. Request se envía correctamente
4. Recibe HTTP 403: "Superuser privileges required for this operation"

**Mejora futura**: Agregar descripción en OpenAPI schema indicando requisito de superusuario.

---

## Gestión de Usuarios Superusuario

### Crear Superusuario

**Opción 1: Via Script (Recomendado para primer usuario)**

```python
# scripts/create_superuser.py
from app.core.database import db_manager
from app.core.auth import hash_password
import asyncio

async def create_superuser():
    password_hash = hash_password("SecurePassword123!")

    user_id = await db_manager.create_admin_user(
        username="admin",
        email="admin@example.com",
        password_hash=password_hash,
        full_name="System Administrator",
        is_superuser=True  # ← Crear como superusuario
    )

    print(f"Superuser created with ID: {user_id}")

asyncio.run(create_superuser())
```

**Opción 2: Via API (Requiere superusuario existente)**

```http
POST /api/v1/admin-users
Authorization: Bearer <superuser_jwt>
Content-Type: application/json

{
  "username": "newadmin",
  "email": "newadmin@example.com",
  "password": "SecurePass123!",
  "full_name": "New Administrator",
  "is_superuser": true
}
```

### Promover Usuario a Superusuario

```http
PUT /api/v1/admin-users/5
Authorization: Bearer <superuser_jwt>
Content-Type: application/json

{
  "is_superuser": true
}
```

**Restricción**: Solo un superusuario existente puede cambiar el campo `is_superuser` de otros usuarios.

---

## Casos de Uso Comunes

### Caso 1: Usuario Regular de Operaciones

**Perfil**:
- Rol: Operador de facturación
- is_superuser: `false`
- Responsabilidades: Procesar facturas, consultar lotes

**Acceso**:
- ✓ Puede procesar facturas via `/api/v1/invoices`
- ✓ Puede consultar batches via `/api/v1/batches`
- ✗ NO puede crear/modificar clientes API
- ✗ NO puede gestionar otros usuarios

**Autenticación**:
```
1. Login: POST /api/v1/auth/login
2. Obtiene JWT válido
3. Requiere también API Key del cliente para invoices/batches
```

### Caso 2: Administrador de Sistema

**Perfil**:
- Rol: Administrador
- is_superuser: `true`
- Responsabilidades: Configuración completa del sistema

**Acceso**:
- ✓ Acceso completo a todos los endpoints
- ✓ Puede crear/modificar clientes API
- ✓ Puede gestionar usuarios administradores
- ✓ Puede promover/degradar superusuarios
- ✓ Puede procesar facturas (si tiene API Key)

---

## Seguridad y Mejores Prácticas

1. **Principio de Mínimo Privilegio**:
   - Otorgar `is_superuser = true` solo a usuarios que realmente lo necesiten
   - La mayoría de usuarios deben ser regulares

2. **Auditoría**:
   - Monitorear logs de intentos de acceso denegado
   - Revisar periódicamente lista de superusuarios

3. **Protección del Primer Superusuario**:
   - Mantener credenciales del primer superusuario en secreto
   - Usar contraseñas fuertes

4. **No Eliminar Último Superusuario**:
   - Siempre mantener al menos un superusuario activo
   - El sistema NO previene eliminar al último superusuario

5. **Cambios de Permisos**:
   - Los cambios son inmediatos (no requiere re-login)
   - Comunicar a usuarios cuando se cambian sus permisos

6. **Separación de Concerns**:
   - Superusuarios para gestión administrativa
   - Usuarios regulares para operaciones diarias

---

## Referencias de Código

- **require_superuser()**: `/app/core/auth.py:241`
- **Configuración routers**: `/main.py:176-187`
- **Tabla admin_users**: `/app/core/database.py:126`
- **Modelo AdminUserCreate**: `/app/models/admin_users.py:10`
- **Login endpoint**: `/app/api/routes/auth.py:86`