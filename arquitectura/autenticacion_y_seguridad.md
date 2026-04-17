# Sistema de Autenticación y Seguridad - ESuite GetData API

## Descripción General

La API implementa un sistema de autenticación multinivel con tres esquemas de seguridad diferentes según el tipo de endpoint y el usuario que accede.

## Arquitectura de Autenticación

### 1. Esquemas de Seguridad Disponibles

#### a) **BearerAuth (JWT)**
- **Tipo**: HTTP Bearer
- **Formato**: JWT (JSON Web Token)
- **Ubicación**: Header `Authorization: Bearer <token>`
- **Uso**: Autenticación de administradores y usuarios autenticados
- **Generación**: Endpoint `/api/v1/auth/login`

#### b) **OAuth2PasswordBearer**
- **Tipo**: OAuth2 Password Flow
- **Token URL**: `/api/v1/auth/login`
- **Ubicación**: Header `Authorization: Bearer <token>`
- **Uso**: Alternativa al BearerAuth, mismo token JWT
- **Compatibilidad**: Swagger UI OAuth2 flow

#### c) **APIKeyAuth**
- **Tipo**: API Key
- **Ubicación**: Header `X-API-Key` (case-insensitive: `x-api-key`)
- **Uso**: Identificación de clientes multi-tenant
- **Gestión**: Administrado por endpoints `/api/v1/api-clients`

---

## Módulos de Autenticación

### Archivo: `main.py`

#### Función: `custom_openapi()`
**Ubicación**: `/home/gojofx/projects/eholding/esuite_getdata_api/main.py:30`

Define el esquema OpenAPI personalizado con las tres configuraciones de seguridad:

```python
openapi_schema["components"]["securitySchemes"] = {
    "OAuth2PasswordBearer": {
        "type": "oauth2",
        "flows": {
            "password": {
                "tokenUrl": "/api/v1/auth/login",
                "scopes": {}
            }
        }
    },
    "BearerAuth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT"
    },
    "APIKeyAuth": {
        "type": "apiKey",
        "in": "header",
        "name": "x-api-key",
        "description": "API Key for client authentication"
    }
}
```

#### Reglas de Seguridad por Endpoint

**Líneas 67-90 en main.py**

1. **Endpoints Admin** (`/api/v1/api-clients`, `/api/v1/admin-users`):
   - Requiere: JWT (BearerAuth O OAuth2PasswordBearer)
   - Sin API Key requerido
   ```python
   operation["security"] = [
       {"BearerAuth": []},
       {"OAuth2PasswordBearer": []}
   ]
   ```

2. **Endpoints de Cliente** (`/api/v1/invoices`, `/api/v1/batches`):
   - Requiere: JWT (BearerAuth O OAuth2PasswordBearer) **Y** API Key
   - Autenticación dual obligatoria
   ```python
   operation["security"] = [
       {"BearerAuth": [], "APIKeyAuth": []},
       {"OAuth2PasswordBearer": [], "APIKeyAuth": []}
   ]
   ```

3. **Endpoints de Autenticación** (`/api/v1/auth/*`):
   - `/api/v1/auth/login`: Sin seguridad (público)
   - `/api/v1/auth/validate`: Requiere JWT
   ```python
   # Login
   operation["security"] = []

   # Validate
   operation["security"] = [
       {"BearerAuth": []},
       {"OAuth2PasswordBearer": []}
   ]
   ```

#### Middleware de Logging
**Ubicación**: main.py:136-161

Registra todas las peticiones HTTP con:
- Método HTTP
- URL completa
- IP del cliente
- User-Agent
- Tiempo de procesamiento
- Código de estado HTTP

```python
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = datetime.utcnow()

    logger.info("api_request_started", ...)
    response = await call_next(request)
    logger.info("api_request_completed", ...)

    return response
```

---

### Archivo: `app/core/auth.py`

#### 1. Configuración Base

**Líneas 16-18**
```python
logger = structlog.get_logger()
security = HTTPBearer()  # Extractor de Bearer tokens
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
```

#### 2. Funciones de Autenticación

##### a) `verify_api_key()`
**Ubicación**: auth.py:26-96
**Uso**: Autenticación solo con API Key (legacy)

**Flujo**:
1. Extrae el API key del header `Authorization: Bearer`
2. Consulta configuración del cliente en base de datos
3. Valida que el cliente esté activo
4. Verifica restricciones de IP (si están configuradas)
5. Guarda información en `request.state`

**Request State**:
```python
request.state.client_config = client_config
request.state.client_code = client_config.client_code
```

##### b) `verify_jwt_and_api_key()`
**Ubicación**: auth.py:309-413
**Uso**: Autenticación dual para endpoints de invoices y batches

**Flujo**:
1. **Validación JWT**:
   - Extrae token del header `Authorization: Bearer <jwt>`
   - Verifica firma, expiración y formato con `verify_jwt_token()`
   - Retorna payload con información del usuario

2. **Validación API Key**:
   - Extrae API key del header `X-API-Key`
   - Consulta configuración del cliente
   - Valida estado activo del cliente
   - Verifica restricciones de IP

3. **Almacenamiento en Request State**:
```python
request.state.jwt_payload = jwt_payload
request.state.client_config = client_config
request.state.client_code = client_config.client_code
request.state.authenticated_user = jwt_payload.get("sub")
```

**Retorno**:
```python
return tuple[dict, ClientConfig]  # (jwt_payload, client_config)
```

##### c) `create_access_token()`
**Ubicación**: auth.py:99-125
**Uso**: Generación de tokens JWT

**Parámetros**:
- `data`: Payload del token (usuario, roles, etc.)
- `expires_delta`: Tiempo de expiración opcional

**Proceso**:
```python
to_encode = data.copy()
expire = datetime.utcnow() + timedelta(minutes=30)  # Default
to_encode.update({"exp": expire})

encoded_jwt = jwt.encode(
    to_encode,
    settings.SECRET_KEY,
    algorithm=settings.ALGORITHM  # HS256
)
```

##### d) `verify_jwt_token()`
**Ubicación**: auth.py:128-155
**Uso**: Validación de tokens JWT

**Excepciones**:
- `jwt.ExpiredSignatureError`: Token expirado
- `jwt.PyJWKError`: Token inválido o firma incorrecta
- `Exception`: Error genérico de verificación

##### e) `get_current_user()`
**Ubicación**: auth.py:215-238
**Uso**: Dependency para obtener usuario autenticado de JWT

**Dependencia**:
```python
async def get_current_user(payload: dict = Depends(verify_jwt_dependency))
```

##### f) `get_current_client()`
**Ubicación**: auth.py:167-186
**Uso**: Dependency para obtener cliente desde request state

```python
async def get_current_client(request: Request) -> ClientConfig:
    if not hasattr(request.state, "client_config"):
        raise HTTPException(status_code=401)
    return request.state.client_config
```

##### g) `get_current_client_with_jwt()`
**Ubicación**: auth.py:416-438
**Uso**: Dependency para obtener JWT + cliente desde request state

```python
async def get_current_client_with_jwt(request: Request) -> tuple[dict, ClientConfig]:
    return jwt_payload, client_config
```

#### 3. Rate Limiting

##### Clase `RateLimiter`
**Ubicación**: auth.py:241-276

**Implementación**: In-memory con sliding window

```python
class RateLimiter:
    def __init__(self):
        self.requests = {}  # {client_code: [timestamp, ...]}

    async def is_allowed(self, client_code: str, limit: int, window: int = 60):
        # Limpia requests antiguos
        # Verifica si está bajo el límite
        # Registra nuevo request
        return bool
```

##### Función `check_rate_limit()`
**Ubicación**: auth.py:283-306

```python
async def check_rate_limit(request: Request, client_config: ClientConfig):
    if not await rate_limiter.is_allowed(
        client_config.client_code,
        client_config.rate_limit,
        settings.RATE_LIMIT_WINDOW
    ):
        raise HTTPException(status_code=429)
```

#### 4. Password Hashing

**Ubicación**: auth.py:157-164

```python
def hash_password(password: str) -> str:
    """Usa bcrypt para hash seguro"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica password contra hash"""
    return pwd_context.verify(plain_password, hashed_password)
```

---

## Flujo de Autenticación por Tipo de Endpoint

### 1. Endpoints de Invoices/Batches

**Endpoint de ejemplo**: `POST /api/v1/invoices/single`

**Headers requeridos**:
```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
X-API-Key: sk_live_abc123xyz456
```

**Flujo**:
```
1. Request llega a FastAPI
2. Middleware de logging registra inicio
3. Dependency verify_jwt_and_api_key() se ejecuta:
   a. Valida JWT del header Authorization
   b. Valida API Key del header X-API-Key
   c. Verifica cliente activo
   d. Verifica IP permitida
   e. Guarda datos en request.state
4. Función del endpoint se ejecuta:
   a. Extrae (jwt_payload, client_config) de auth_data
   b. Ejecuta check_rate_limit()
   c. Procesa la lógica de negocio
5. Middleware de logging registra fin
6. Retorna respuesta al cliente
```

**Código en endpoint**:
```python
@router.post("/single", response_model=APIResponse)
async def process_single_invoice(
    request: Request,
    invoice_request: FlexibleInvoiceRequest,
    auth_data: tuple = Depends(verify_jwt_and_api_key)
):
    jwt_payload, client_config = auth_data
    await check_rate_limit(request, client_config)
    # ... lógica de negocio
```

### 2. Endpoints de Administración

**Endpoint de ejemplo**: `GET /api/v1/api-clients`

**Headers requeridos**:
```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Flujo**:
```
1. Request llega a FastAPI
2. Dependency get_current_user() se ejecuta:
   a. verify_jwt_dependency() valida JWT
   b. Extrae username del payload
   c. Retorna información del usuario
3. Función del endpoint se ejecuta con user info
```

**Configuración en main.py**:
```python
app.include_router(
    api_clients.router,
    prefix="/api/v1",
    tags=["API Clients"],
    dependencies=[Depends(get_current_user)]  # Aplica a todos los endpoints
)
```

### 3. Endpoint de Login

**Endpoint**: `POST /api/v1/auth/login`

**Sin autenticación requerida**

**Flujo**:
```
1. Recibe username y password
2. Verifica credenciales contra base de datos
3. Genera JWT con create_access_token()
4. Retorna token al cliente
```

---

## Configuración de Seguridad

### Variables de Entorno (`.env`)

```bash
# JWT Configuration
SECRET_KEY=your-secret-key-change-in-production
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALGORITHM=HS256

# Rate Limiting
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60  # seconds

# API Key Header
API_KEY_HEADER=X-API-Key
```

### Archivo `app/core/config.py`

```python
class Settings(BaseSettings):
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"
    API_KEY_HEADER: str = "X-API-Key"
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60
```

---

## Almacenamiento de Estado en Request

Cada request mantiene información de autenticación en `request.state`:

### Para autenticación solo con API Key:
```python
request.state.client_config: ClientConfig
request.state.client_code: str
```

### Para autenticación dual (JWT + API Key):
```python
request.state.jwt_payload: dict
request.state.client_config: ClientConfig
request.state.client_code: str
request.state.authenticated_user: str  # username del JWT
```

---

## Seguridad Adicional

### 1. Restricciones de IP
Configuradas por cliente en la tabla `api_clients`:
```python
if client_config.allowed_ips and client_ip not in client_config.allowed_ips:
    raise HTTPException(status_code=403, detail="IP address not authorized")
```

### 2. Cliente Activo/Inactivo
```python
if not client_config.active:
    raise HTTPException(status_code=403, detail="Client account is inactive")
```

### 3. CORS Middleware
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
```

---

## Swagger UI Integration

### Configuración OAuth2
**main.py:116-120**

```python
swagger_ui_init_oauth={
    "clientId": "swagger-ui",
    "appName": "ESuite API",
    "scopes": "read write",
}
```

### Uso en Swagger UI

1. **Para endpoints de Invoices/Batches**:
   - Click en "Authorize"
   - Ingresar JWT en "BearerAuth" o "OAuth2PasswordBearer"
   - Ingresar API Key en "APIKeyAuth"
   - Ambos son requeridos

2. **Para endpoints de Admin**:
   - Click en "Authorize"
   - Ingresar JWT en "BearerAuth" o "OAuth2PasswordBearer"
   - Solo JWT es requerido

---

## Mejores Prácticas

1. **Nunca** exponer `SECRET_KEY` en código
2. **Siempre** usar HTTPS en producción
3. **Rotar** API keys periódicamente
4. **Configurar** rate limits apropiados por cliente
5. **Validar** IPs permitidas en ambientes sensibles
6. **Monitorear** logs de autenticación fallida
7. **Expirar** tokens JWT en tiempo razonable (30 min default)

---

## Troubleshooting

### Error: "Invalid JWT token: Token has expired"
- Token expiró, obtener nuevo token con `/api/v1/auth/login`

### Error: "API key required in X-API-Key header"
- Falta header `X-API-Key` en request a endpoints de invoices/batches

### Error: "Invalid API key"
- API key no existe en base de datos o es inválido

### Error: "Client account is inactive"
- Cliente deshabilitado, contactar administrador

### Error: "IP address not authorized"
- IP del cliente no está en lista de IPs permitidas

### Error: "Rate limit exceeded"
- Cliente excedió límite de requests por minuto
- Esperar o contactar administrador para aumentar límite

---

## Referencias de Código

- **main.py**: `/home/gojofx/projects/eholding/esuite_getdata_api/main.py`
- **auth.py**: `/home/gojofx/projects/eholding/esuite_getdata_api/app/core/auth.py`
- **config.py**: `/home/gojofx/projects/eholding/esuite_getdata_api/app/core/config.py`
- **Endpoints Invoices**: `/home/gojofx/projects/eholding/esuite_getdata_api/app/api/routes/invoices.py`
- **Endpoints Batches**: `/home/gojofx/projects/eholding/esuite_getdata_api/app/api/routes/batches.py`
