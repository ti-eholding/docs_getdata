# Requerimientos del Proyecto ESuite GetData API

**Fecha de creación:** 17 de septiembre de 2025

## Contexto Original

Hay unos puestos de facturación que no tienen acceso al software ESuite y es necesario crear una API en FastAPI para recibir esta información. La API debe ser multiusuario y multicliente, de manera que si algún otro cliente tiene esta necesidad pueda usarla de igual manera.

**Ubicación del proyecto:** `C:\Users\luisc\envs\esuite_getdata_api`

## Respuestas del Usuario a Preguntas Técnicas

### 1. Arquitectura Multicliente:
- **Cada cliente tiene su propia base de datos ESuite separada**
- **Cada cliente tiene su propia API key para identificación**

### 2. Autenticación y Seguridad:
- **API Keys y JWT tokens (ambos)**
- **Cada punto de venta tiene credenciales independientes**
- **Logs de auditoría por usuario/cliente requeridos**

### 3. Configuración por Cliente:
- **Cada cliente puede tener diferentes configuraciones de impuestos, resoluciones DIAN, etc.**
- **Validar configuración de clienteserialfacturas antes de procesar**
- **La información de cada punto de venta ya debe estar ingresada en ESuite**

### 4. Procesamiento:
- **Las facturas normalmente ya están enviadas a DIAN, pero puede haber algunas que no**
- **Solo informar si no se han enviado, NO enviar automáticamente**
- **Solo adicionar facturas en las tablas adecuadas de ESuite**
- **Colas de procesamiento futuras con AWS**

### 5. Datos de Conexión:
- **Cada ubicación puede usar la API**
- **Puede crearse tabla en BD para configuración si es necesario**
- **API independiente que pueda crecer para otros documentos**

### 6. Funcionalidades:
- **Por ahora solo facturas de venta**
- **No consultar estado de facturas enviadas**
- **Planear interface para verificar batches recibidos en ESuite**

### 7. Entorno:
- **Python 3.12 o 3.14**
- **Ubicación específica proporcionada**

## Contexto del Sistema ESuite

### Tablas que Componen una Factura:
- **`facturas`** - Encabezado principal
- **`facturadetalles`** - Líneas de productos/servicios
- **`facturadetalleimpuesto`** - Impuestos detallados por línea
- **`facturametodopago`** - Métodos de pago múltiples
- **`facturaretencion`** - Retenciones fiscales
- **`facturadevolucion`** y **`facturadevoluciondetalle`** - Devoluciones

### Campos DIAN para Reconocer Envío:
- **`dianenviado`** - Boolean (true/false)
- **`diantrackid`** - ID de seguimiento DIAN
- **`diancufe`** - CUFE (Código Único de Facturación Electrónica)
- **`diandataqr`** - Datos del código QR

### Ubicación de Impuestos:
- **`facturadetalleimpuesto`** - Impuestos detallados por línea
- **`facturadetalles.tasaimpuesto`** y **`valorimpuesto`** - IVA principal
- **`insumoimpuestos`** - Configuración de impuestos por producto
- **`contabledocsoportesconceptos.valorimpuesto`** - Para documentos soporte

## Arquitectura Implementada

### Componentes Principales:
1. **FastAPI Multi-tenant** con autenticación
2. **Base de datos maestra** para configuración
3. **Conexiones dinámicas** a ESuite por cliente
4. **Sistema de validaciones** completo
5. **Logging y auditoría** estructurados
6. **Interface de lotes** para monitoreo
7. **Preparación AWS** para escalamiento

### Estructura de Datos:
- **InvoiceRequest** - Modelo completo de factura
- **BatchInvoiceRequest** - Lotes de facturas
- **PaymentMethod** - Métodos de pago
- **TaxRetention** - Retenciones fiscales
- **InvoiceDetail** - Líneas de detalle con impuestos

### Endpoints Implementados:
- `/api/v1/invoices/validate` - Validación sin guardar (flexible: raw/base64)
- `/api/v1/invoices/single` - Factura individual (flexible: raw/base64)
- `/api/v1/invoices/batch` - Lote de facturas (flexible: raw/base64)
- `/api/v1/invoices/validate-base64` - Validación específica base64
- `/api/v1/invoices/single-base64` - Factura individual base64
- `/api/v1/invoices/batch-base64` - Lote de facturas base64
- `/api/v1/invoices/check-dian-status/{consecutivo}` - Estado DIAN
- `/api/v1/batches/` - Gestión de lotes
- `/api/v1/health/` - Health checks

## Validaciones Implementadas

### Integridad de Datos:
- Cliente existe en ESuite
- Productos existen en ESuite
- Consecutivo único
- CUFE único (si se proporciona)
- Configuraciones válidas

### Cálculos Matemáticos:
- Total línea = cantidad × precio
- Total factura = inicial - descuento + IVA
- Suma métodos de pago = total factura

### Reglas de Negocio:
- Fecha vencimiento ≥ fecha emisión
- POS no puede ser crédito
- Ventas extranjeras requieren TRM

## Seguridad Implementada

### Autenticación:
- API Keys únicos por punto de venta
- JWT tokens para administración
- Rate limiting por cliente
- Restricciones por IP (opcional)

### Auditoría:
- Logs de todas las operaciones
- Métricas de rendimiento
- Seguimiento de errores
- Trazabilidad completa

## Escalabilidad Futura

### AWS Integration:
- SQS para colas de procesamiento
- CloudWatch para métricas
- S3 para archivo de logs
- Auto-scaling preparado

### Extensibilidad:
- Documentos adicionales (notas crédito, etc.)
- Nuevos clientes fácil configuración
- Integración con otros sistemas
- APIs adicionales

## Funcionalidades de Seguridad Avanzadas

### Transmisión Segura de Datos:
- **Codificación Base64** - Para datos sensibles en tránsito
- **Endpoints flexibles** - Soportan raw JSON y base64
- **Decodificación automática** - Manejo transparente de formatos
- **Validación de formato** - Verificación de integridad base64

### Formatos de Datos Soportados:
1. **JSON directo** - Formato tradicional
2. **Base64 codificado** - Para mayor seguridad
3. **Flexible** - Detección automática del formato

## Herramientas Proporcionadas

### Scripts de Gestión:
- `scripts/client_management.py` - Gestión de clientes
- `test_base64_api.py` - Script de pruebas base64
- `ejemplo_base64.py` - Ejemplo de codificación
- `docker-compose.yml` - Desarrollo con Docker
- `Dockerfile` - Containerización
- `requirements.txt` - Dependencias

### Documentación:
- `README.md` - Documentación completa
- `.env.example` - Configuración de ejemplo
- `contexto/` - Documentación arquitectónica completa
- Health checks y monitoreo
- Ejemplos de uso completos con base64