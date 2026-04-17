# Módulo de Gestión de API Clients

## Introducción

El módulo de gestión de API Clients proporciona endpoints administrativos para gestionar los clientes de la API multi-tenant de ESuite GetData. Este módulo permite crear, consultar, actualizar y eliminar configuraciones de clientes, así como rotar sus claves API.

## Arquitectura

### Ubicación de Archivos

```
app/
├── models/
│   └── api_clients.py          # Modelos Pydantic para API clients
├── api/
│   └── routes/
│       └── api_clients.py      # Endpoints de gestión de clientes
└── core/
    ├── database.py             # Gestor de base de datos multi-tenant
    └── auth.py                 # Sistema de autenticación JWT
```

### Base de Datos

Los API clients se almacenan en la tabla `api_clients` de la base de datos maestra (`esuite_api_config`):

```sql
CREATE TABLE api_clients (
    id SERIAL PRIMARY KEY,
    client_code VARCHAR(50) UNIQUE NOT NULL,
    client_name VARCHAR(200) NOT NULL,
    api_key VARCHAR(100) UNIQUE NOT NULL,
    active BOOLEAN DEFAULT true,
    rate_limit INTEGER DEFAULT 100,
    allowed_ips JSONB,
    database_config JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE
);
```

## Modelos de Datos

### DatabaseConfig

Configuración de la base de datos del cliente:

```python
class DatabaseConfig(BaseModel):
    host: str                    # Servidor de base de datos
    port: int = 5432            # Puerto (default: 5432)
    database: str               # Nombre de la base de datos
    user: str                   # Usuario de base de datos
    password: str               # Contraseña
    ssl_mode: str = "prefer"    # Modo SSL
```

### APIClientCreate

Modelo para crear un nuevo cliente:

```python
class APIClientCreate(BaseModel):
    client_code: str            # Código único del cliente (a-z, 0-9, _)
    client_name: str            # Nombre descriptivo del cliente
    database_config: DatabaseConfig  # Configuración de BD del cliente
    rate_limit: int = 100       # Límite de requests por minuto
    allowed_ips: List[str] = [] # IPs permitidas (opcional)
    active: bool = True         # Estado activo/inactivo
```

### APIClientUpdate

Modelo para actualizar un cliente existente:

```python
class APIClientUpdate(BaseModel):
    client_name: Optional[str] = None
    rate_limit: Optional[int] = None
    allowed_ips: Optional[List[str]] = None
    active: Optional[bool] = None
    database_config: Optional[DatabaseConfig] = None
```

### APIClientResponse

Respuesta completa incluyendo datos sensibles (solo para administradores):

```python
class APIClientResponse(BaseModel):
    id: int
    client_code: str
    client_name: str
    api_key: str                # ⚠️ Dato sensible
    active: bool
    rate_limit: int
    allowed_ips: List[str]
    database_config: Dict[str, Any]  # ⚠️ Datos sensibles
    created_at: datetime
    updated_at: Optional[datetime]
```

### APIClientListResponse

Respuesta para listados (sin datos sensibles):

```python
class APIClientListResponse(BaseModel):
    id: int
    client_code: str
    client_name: str
    active: bool
    rate_limit: int
    allowed_ips: List[str]
    created_at: datetime
    updated_at: Optional[datetime]
```

## Endpoints

Todos los endpoints requieren autenticación JWT de administrador.

### GET /api/v1/api-clients/

Lista todos los clientes API.

**Parámetros de consulta:**
- `active_only` (bool): Filtrar solo clientes activos (default: false)

**Respuesta:** Lista de `APIClientListResponse`

### GET /api/v1/api-clients/{client_code}

Obtiene los detalles completos de un cliente específico.

**Parámetros:**
- `client_code` (str): Código del cliente

**Respuesta:** `APIClientResponse` (incluye datos sensibles)

### POST /api/v1/api-clients/

Crea un nuevo cliente API.

**Cuerpo:** `APIClientCreate`

**Respuesta:** `APIClientResponse` con la clave API generada

**Proceso:**
1. Valida que el `client_code` no exista
2. Genera una clave API única: `sk_{client_code}_{16_char_uuid}`
3. Crea el registro en la base de datos
4. Retorna la configuración completa incluyendo la clave API

### PUT /api/v1/api-clients/{client_code}

Actualiza un cliente existente.

**Parámetros:**
- `client_code` (str): Código del cliente

**Cuerpo:** `APIClientUpdate`

**Respuesta:** `APIClientResponse` actualizada

### DELETE /api/v1/api-clients/{client_code}

Elimina (desactiva) un cliente API.

**Parámetros:**
- `client_code` (str): Código del cliente

**Respuesta:** Confirmación de desactivación

**Nota:** Implementa eliminación suave estableciendo `active = false`

### POST /api/v1/api-clients/{client_code}/rotate-key

Rota la clave API de un cliente.

**Parámetros:**
- `client_code` (str): Código del cliente

**Respuesta:** `APIKeyRotateResponse` con la nueva clave

## Autenticación y Autorización

### Requerimientos

- **Autenticación JWT:** Todos los endpoints requieren un token JWT válido
- **Rol de Administrador:** Solo usuarios administradores pueden acceder
- **Token en Header:** `Authorization: Bearer <jwt_token>`

### Flujo de Autenticación

1. **Login:** POST `/api/v1/auth/login` con credenciales de administrador
2. **Token JWT:** Recibir token de acceso válido por 24 horas (configurable)
3. **Acceso:** Incluir token en header `Authorization` para todas las requests

### Obtener Token JWT

```bash
curl -X POST "/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@esuite.com&password=tu_password"
```

## Validaciones

### Client Code
- Solo caracteres alfanuméricos y guiones bajos
- Único en el sistema
- Se convierte automáticamente a minúsculas
- No puede estar vacío

### Database Config
- Host no puede estar vacío
- Puerto debe ser numérico (default: 5432)
- Nombre de base de datos requerido
- Usuario y contraseña requeridos

### Rate Limit
- Debe ser un número positivo
- Representa requests por minuto
- Default: 100 RPM

### Allowed IPs
- Formato IPv4 válido
- Soporta notación CIDR (ej: 192.168.1.0/24)
- Array opcional (vacío permite todas las IPs)

## Ejemplos de Uso

### 1. Crear un Cliente

```bash
# Primero obtener token JWT
LOGIN_RESPONSE=$(curl -s -X POST "/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@esuite.com&password=admin123")

TOKEN=$(echo $LOGIN_RESPONSE | jq -r '.access_token')

# Crear cliente
curl -X POST "/api/v1/api-clients/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "client_code": "restaurant_abc",
    "client_name": "Restaurante ABC Corp",
    "database_config": {
      "host": "192.168.1.100",
      "port": 5432,
      "database": "esuite_restaurant_abc",
      "user": "esuite_user",
      "password": "secure_password123"
    },
    "rate_limit": 200,
    "allowed_ips": ["192.168.1.0/24", "10.0.0.50"],
    "active": true
  }'
```

### 2. Listar Clientes

```bash
curl -X GET "/api/v1/api-clients/?active_only=true" \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Obtener Cliente Específico

```bash
curl -X GET "/api/v1/api-clients/restaurant_abc" \
  -H "Authorization: Bearer $TOKEN"
```

### 4. Actualizar Cliente

```bash
curl -X PUT "/api/v1/api-clients/restaurant_abc" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "client_name": "Restaurante ABC Corp - Sede Principal",
    "rate_limit": 300,
    "allowed_ips": ["192.168.1.0/24", "10.0.0.0/16"]
  }'
```

### 5. Rotar Clave API

```bash
curl -X POST "/api/v1/api-clients/restaurant_abc/rotate-key" \
  -H "Authorization: Bearer $TOKEN"
```

### 6. Desactivar Cliente

```bash
curl -X DELETE "/api/v1/api-clients/restaurant_abc" \
  -H "Authorization: Bearer $TOKEN"
```

## Integración con Sistema Existente

### Script de Gestión

El módulo mantiene compatibilidad con el script existente `scripts/client_management.py`:

```bash
# Crear cliente con script (método alternativo)
python scripts/client_management.py create restaurant_abc "Restaurante ABC" \
  --db-host 192.168.1.100 \
  --db-port 5432 \
  --db-name esuite_restaurant_abc \
  --db-user esuite_user \
  --db-password secure_password123
```

### Base de Datos Multi-tenant

Los clientes creados a través de la API:

1. Se registran en la tabla `api_clients` de la BD maestra
2. Se cargan automáticamente en el pool de conexiones multi-tenant
3. Están disponibles inmediatamente para recibir facturas via API

### Flujo de Facturas

Una vez creado un cliente:

```bash
# El cliente puede enviar facturas usando su API key
curl -X POST "/api/v1/invoices/validate" \
  -H "X-API-Key: sk_restaurant_abc_1234567890abcdef" \
  -H "Content-Type: application/json" \
  -d '{ ... datos de factura ... }'
```

## Seguridad

### Datos Sensibles

- **API Keys:** Solo se muestran en respuestas de creación y rotación
- **Database Config:** Solo visible para administradores autenticados
- **Passwords:** Se almacenan en texto plano en `database_config` (⚠️ consideración futura de cifrado)

### Rate Limiting

- Cada cliente tiene su propio límite configurable
- Se aplica por API key en el middleware de autenticación
- Default: 100 requests por minuto

### IP Restrictions

- `allowed_ips` lista blanca opcional
- Soporta IPs individuales y rangos CIDR
- Array vacío = permite todas las IPs

### Eliminación Suave

- DELETE no elimina físicamente el registro
- Establece `active = false` manteniendo histórico
- Clientes inactivos no pueden usar la API

## Logging y Monitoreo

### Eventos Auditados

Todos los cambios generan logs estructurados:

```json
{
  "event": "api_client_created",
  "client_code": "restaurant_abc",
  "user": "admin@esuite.com",
  "timestamp": "2024-09-28T17:30:00Z",
  "ip": "192.168.1.200"
}
```

### Eventos Registrados

- `api_client_created`
- `api_client_updated`
- `api_client_deleted`
- `api_key_rotated`
- `api_clients_listed`
- `api_client_retrieved`

## Consideraciones Futuras

### Cifrado de Configuración

Implementar cifrado para `database_config.password`:

```python
# Futura implementación
from cryptography.fernet import Fernet

def encrypt_db_password(password: str) -> str:
    f = Fernet(settings.ENCRYPTION_KEY)
    return f.encrypt(password.encode()).decode()
```

### Auditoria Detallada

Tabla dedicada para auditoria:

```sql
CREATE TABLE api_client_audit (
    id SERIAL PRIMARY KEY,
    client_id INTEGER REFERENCES api_clients(id),
    action VARCHAR(50) NOT NULL,
    old_values JSONB,
    new_values JSONB,
    user_id INTEGER,
    ip_address INET,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### Notificaciones

Sistema de notificaciones para cambios críticos:

- Creación de nuevos clientes
- Rotación de claves API
- Desactivación de clientes
- Cambios en configuraciones de BD

## Conclusión

El módulo de API Clients proporciona una interfaz administrativa completa y segura para gestionar clientes en el sistema multi-tenant de ESuite GetData API. Mantiene compatibilidad con herramientas existentes mientras ofrece una API REST moderna con validaciones robustas y auditoría completa.