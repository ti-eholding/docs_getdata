# Decisiones de Arquitectura - ESuite GetData API

**Fecha:** 17 de septiembre de 2025
**Proyecto:** API para recepción de facturas desde puntos de venta externos

## Decisiones Técnicas Principales

### 1. Framework: FastAPI
**Decisión:** FastAPI con Python 3.12+
**Razones:**
- Performance superior a Flask/Django para APIs
- Documentación automática con OpenAPI/Swagger
- Validación automática con Pydantic
- Soporte nativo para async/await
- Tipado estático y mejor IDE support

### 2. Arquitectura Multi-tenant
**Decisión:** Base de datos maestra + conexiones dinámicas por cliente
**Estructura:**
```
Master DB (esuite_api_config)
├── api_clients (configuración clientes)
├── api_usage_logs (logs de uso)
├── invoice_batches (control de lotes)
└── invoice_processing_logs (logs individuales)

Client DBs (separadas)
├── facturas (datos ESuite existentes)
├── facturadetalles
├── facturametodopago
└── ... (resto del esquema ESuite)
```

**Razones:**
- Aislamiento total de datos por cliente
- Escalabilidad independiente por cliente
- Configuración flexible de conexiones
- Mantenimiento simplificado

### 3. Autenticación: API Keys + JWT
**Decisión:** Doble sistema de autenticación
**Implementación:**
- **API Keys:** Para puntos de venta (Bearer tokens)
- **JWT:** Para administración futura
- **Rate limiting:** Por cliente configurable
- **IP restrictions:** Opcional por cliente

**Razones:**
- API Keys simples para integración POS
- JWT para interfaces administrativas futuras
- Control granular de acceso
- Auditoría completa

### 4. Validación de Datos
**Decisión:** Validación en múltiples capas
**Capas implementadas:**
1. **Pydantic models:** Validación de tipos y formato
2. **Business rules:** Reglas de negocio ESuite
3. **Database constraints:** Validación de referencias
4. **Custom validators:** Cálculos matemáticos

**Ejemplo:**
```python
@validator('valorfinal')
def validate_final_amount(cls, v, values):
    if 'valorinicial' in values and 'valordescuento' in values:
        expected = values['valorinicial'] - values['valordescuento'] + values['valoriva']
        if abs(v - expected) > Decimal('0.01'):
            raise ValueError('Final amount calculation error')
    return v
```

### 5. Manejo de Errores
**Decisión:** Códigos de error estructurados
**Categorías:**
- **CLIENT_NOT_FOUND:** Referencias inválidas
- **VALIDATION_ERROR:** Errores de validación
- **PROCESSING_ERROR:** Errores de procesamiento
- **RATE_LIMIT_EXCEEDED:** Límites excedidos

**Formato de respuesta:**
```json
{
  "success": false,
  "message": "Validation failed",
  "data": {
    "errors": [
      {
        "field": "cliente_id",
        "message": "Client 999 not found",
        "code": "CLIENT_NOT_FOUND"
      }
    ]
  }
}
```

### 6. Logging y Auditoría
**Decisión:** Structured logging con múltiples niveles
**Implementación:**
- **structlog:** Para logs estructurados JSON
- **Audit logger:** Eventos específicos de negocio
- **API usage logs:** Todas las peticiones HTTP
- **Security logs:** Eventos de seguridad

**Niveles de logs:**
```python
# API request/response
logger.info("api_request_started", method="POST", url="/invoices/single")

# Business events
audit_logger.log_invoice_processed(client_code, batch_id, invoice_id)

# Security events
audit_logger.log_security_event("unauthorized_access", severity="high")
```

### 7. Base de Datos
**Decisión:** PostgreSQL con asyncpg
**Razones:**
- Compatibilidad con ESuite existente
- Performance superior con async
- Conexiones pooling automático
- JSON support para configuraciones

**Pool management:**
```python
# Pool por cliente con gestión automática
async def get_client_pool(client_code: str) -> asyncpg.Pool:
    if client_code not in self.client_pools:
        config = self.client_configs[client_code]
        pool = await asyncpg.create_pool(config.database.async_database_url)
        self.client_pools[client_code] = pool
    return self.client_pools[client_code]
```

### 8. Procesamiento de Lotes
**Decisión:** Procesamiento secuencial con control de errores
**Opciones implementadas:**
- **validate_only:** Solo validar sin guardar
- **continue_on_error:** Continuar si falla una factura
- **Batch tracking:** Seguimiento completo en master DB

**Flujo:**
1. Crear registro de lote en master DB
2. Procesar facturas una por una
3. Log individual de cada factura
4. Actualizar estadísticas del lote
5. Marcar lote como completado

### 9. Configuración por Cliente
**Decisión:** JSON en base de datos + validación dinámica
**Estructura de configuración:**
```json
{
  "client_code": "cliente001",
  "client_name": "Cliente de Prueba",
  "api_key": "sk_cliente001_abc123...",
  "active": true,
  "rate_limit": 100,
  "allowed_ips": ["192.168.1.0/24"],
  "database": {
    "host": "localhost",
    "port": 5432,
    "database": "esuite_cliente001",
    "username": "cliente001_user",
    "password": "encrypted_password",
    "schema": "public"
  }
}
```

### 10. Escalabilidad AWS
**Decisión:** Preparación para SQS sin implementación inmediata
**Componentes preparados:**
- **aws_integration.py:** Módulo de integración
- **MetricsCollector:** CloudWatch metrics
- **Queue interfaces:** Para implementación futura

**Razones:**
- Requerimiento futuro identificado
- Arquitectura preparada sin complejidad inmediata
- Fácil activación cuando sea necesario

## Decisiones de Modelado de Datos

### 1. Estructura de Factura
**Decisión:** Modelo completo compatible con ESuite
**Campos principales:**
```python
class InvoiceRequest(BaseModel):
    # Identificación
    consecutivo: str
    fecha_emision: date
    cliente_id: int

    # Totales
    valorinicial: Decimal
    valordescuento: Optional[Decimal]
    valoriva: Optional[Decimal]
    valorfinal: Decimal

    # DIAN (pre-procesado)
    dianenviado: bool = True
    diancufe: Optional[str]
    diantrackid: Optional[str]

    # Líneas y pagos
    detalles: List[InvoiceDetail]
    metodos_pago: List[PaymentMethod]
    retenciones: Optional[List[TaxRetention]]
```

### 2. Impuestos Detallados
**Decisión:** Soporte para impuestos múltiples por línea
**Estructura:**
```python
class InvoiceDetail(BaseModel):
    # Básico
    insumo_id: int
    cantidad: Decimal
    valorunidad: Decimal

    # Impuesto principal
    tasaimpuesto: Optional[Decimal]
    valorimpuesto: Optional[Decimal]

    # Impuestos detallados (futuro)
    impuestos: Optional[List[Dict[str, Any]]]
```

### 3. Métodos de Pago
**Decisión:** Soporte para pagos múltiples y moneda extranjera
```python
class PaymentMethod(BaseModel):
    metodopago_id: int
    valor: Decimal
    moneda_id: Optional[int] = 1
    trm: Optional[Decimal] = 1
    referencia: Optional[str]
```

## Decisiones de Seguridad

### 1. Gestión de API Keys
**Decisión:** Generación automática con prefijos identificables
**Formato:** `sk_{client_code}_{random_16_chars}`
**Ejemplo:** `sk_cliente001_a1b2c3d4e5f6g7h8`

### 2. Rate Limiting
**Decisión:** Límites configurables por cliente
**Implementación:** In-memory con Redis para producción
**Default:** 100 requests/minute por cliente

### 3. Validación de IP
**Decisión:** Opcional con rangos CIDR
**Configuración:** Array de rangos permitidos
**Ejemplo:** `["192.168.1.0/24", "10.0.0.100"]`

## Decisiones de Monitoreo

### 1. Health Checks
**Decisión:** Múltiples niveles de verificación
**Endpoints:**
- `/health/` - Estado básico
- `/health/detailed` - Con base de datos
- `/health/database` - Estado detallado BD

### 2. Métricas
**Decisión:** Preparación para CloudWatch
**Métricas planeadas:**
- Facturas procesadas por cliente
- Tiempos de procesamiento
- Tasas de éxito/error
- Uso de API por endpoint

## Consideraciones de Rendimiento

### 1. Conexiones de Base de Datos
**Decisión:** Connection pooling por cliente
**Configuración:**
- Min connections: 1
- Max connections: 5
- Command timeout: 60s

### 2. Validaciones
**Decisión:** Validación progresiva
**Orden:**
1. Validación de tipos (Pydantic)
2. Validación de negocio (custom validators)
3. Validación de base de datos (si necesario)

### 3. Logging
**Decisión:** Asíncrono sin bloqueo
**Implementación:** Structured logging con buffering

## Extensibilidad Futura

### 1. Nuevos Tipos de Documento
**Preparación:** Arquitectura extensible para:
- Notas crédito
- Notas débito
- Documentos soporte
- Otros documentos contables

### 2. Nuevos Clientes
**Facilidad:** Script automatizado de gestión
**Proceso:**
1. Ejecutar script de creación
2. Configurar base de datos
3. Generar API key
4. Probar conexión

### 3. Integración con Otros Sistemas
**Arquitectura:** Plugin-based para nuevos conectores
**Interfaces:** Definidas para fácil extensión

## Decisiones de Seguridad de Datos

### 1. Codificación Base64
**Decisión:** Soporte nativo para datos codificados en base64
**Implementación:**
- **Modelos flexibles:** Aceptan tanto JSON directo como base64
- **Decodificación automática:** Transparente para el usuario
- **Validación de formato:** Verificación de integridad base64
- **Endpoints específicos:** Para uso exclusivo de base64

**Estructura de modelos:**
```python
class FlexibleInvoiceRequest(BaseModel):
    invoice_data: Optional[InvoiceRequest] = None
    encoded_data: Optional[Base64InvoiceData] = None

    def get_invoice_data(self) -> InvoiceRequest:
        if self.invoice_data:
            return self.invoice_data
        elif self.encoded_data:
            return self.encoded_data.decode_data()
```

**Razones:**
- Mayor seguridad en transmisión de datos sensibles
- Flexibilidad para diferentes tipos de clientes
- Compatibilidad con sistemas legacy
- Preparación para encriptación futura

### 2. Endpoints Duales
**Decisión:** Endpoints flexibles + endpoints específicos
**Implementación:**
- **Flexibles:** `/validate`, `/single`, `/batch` (auto-detectan formato)
- **Específicos:** `/validate-base64`, `/single-base64`, `/batch-base64`
- **Delegación:** Endpoints específicos delegan a flexibles

**Beneficios:**
- Claridad en la API para diferentes casos de uso
- Facilidad de migración gradual
- Mejor documentación y ejemplos
- Optimización futura por tipo de endpoint

### 3. Validación de Formato Base64
**Decisión:** Validación temprana con mensajes específicos
**Implementación:**
```python
@validator('data')
def validate_base64(cls, v):
    try:
        base64.b64decode(v, validate=True)
    except Exception:
        raise ValueError('Invalid base64 data')
    return v
```

**Manejo de errores:**
- **400 Bad Request:** Para errores de formato base64
- **Logs específicos:** Diferenciados por tipo de error
- **Mensajes claros:** Para facilitar debugging

## Decisiones de Compatibilidad

### 1. Retrocompatibilidad
**Decisión:** 100% compatible con implementación anterior
**Garantías:**
- Todos los endpoints existentes funcionan igual
- Mismo formato de respuesta
- Misma lógica de validación
- Sin cambios en base de datos

### 2. Evolución Gradual
**Decisión:** Adopción opcional de base64
**Estrategia:**
- Clientes pueden usar JSON tradicional
- Migración gradual endpoint por endpoint
- Documentación para ambos formatos
- Herramientas de conversión incluidas