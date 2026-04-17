# Arquitectura ESuite Base - Contexto para API

**Fuente:** Análisis del sistema ESuite Laravel 5.8
**Fecha:** 17 de septiembre de 2025

## Sistema Base ESuite

### Información General:
- **Framework:** Laravel 5.8
- **Base de datos:** PostgreSQL
- **Tipo:** Business management application
- **Módulos:** Accounting, inventory, CRM, HR, project management
- **Sistema cron:** Python para automatización

### Estructura Laravel:
- **Modelos:** `app/` - Más de 200 modelos (Factura, Cliente, Empleado, etc.)
- **Controladores:** `app/Http/Controllers/` - Lógica de negocio MVC
- **Rutas:** `routes/web.php` y `routes/api.php`
- **Helpers:** `app/Http/helpers.php` - Utilidades globales
- **Middleware:** `app/Http/Middleware/` - Filtros y autenticación

## Módulo de Facturación

### Modelos Principales:

#### Factura (`app/Factura.php`)
- **Tabla:** `facturas`
- **Campos clave:**
  - `proveedor_id`: Cliente/tercero
  - `formapago_id`: Forma de pago (contado/crédito)
  - `modalidadpago_id`: Modalidad (POS/Electrónica)
  - `metodopago_id`: Método específico de pago
  - `valorinicial`, `valordescuento`, `valoriva`, `valorfinal`
  - `consecutivo`: Número de factura
  - `facturakey`: Identificador único
  - `tipoventa_id`: Nacional/Extranjera
  - `trm`: Tasa representativa del mercado
  - `cencosto_id`: Centro de costos

#### Facturadetalle (`app/Facturadetalle.php`)
- **Tabla:** `facturadetalles`
- **Campos clave:**
  - `factura_id`: Relación con factura
  - `insumo_id`: Producto/servicio vendido
  - `cantidad`, `valorunidad`
  - `tasadescuento`, `valordescuento`
  - `tasaimpuesto`, `valorimpuesto`
  - `subcuenta_venta`, `subcuenta_devolucion`

#### Modelos de Soporte:
- **Facturametodopago** - Múltiples métodos de pago
- **Facturaretencion** - Retenciones fiscales
- **Facturadevolucion** - Devoluciones
- **Facturadetalleimpuesto** - Impuestos detallados
- **Cotizacion** - Cotizaciones que se convierten en facturas

### Controlador Principal:
- **FacturaventaController** (`app/Http/Controllers/FacturaventaController.php`)
- **Métodos principales:**
  - `panel()`: Vista principal
  - `facturaventanuevo()`: Creación de facturas
  - `facturaventaelectronica()`: Facturación electrónica
  - `facturaventadevolucion()`: Devoluciones
  - `facturaventacuadrecaja()`: Cuadre de caja
  - `facturaventaimpresion()`: PDFs

## Sistema de Impuestos

### Almacenamiento de Impuestos:

#### Tabla Principal: `facturadetalleimpuesto`
- **Propósito:** Impuestos detallados por línea
- **Campos:**
  - `facturadetalle_id`: Línea de factura
  - `impuesto_id`: Tipo de impuesto
  - `base_impuesto`: Base gravable
  - `tasa_impuesto`: Porcentaje
  - `valor_impuesto`: Valor calculado

#### Campos en `facturadetalles`:
- `tasaimpuesto`: Tasa principal del IVA
- `valorimpuesto`: Valor del IVA calculado

#### Configuración por Producto: `insumoimpuestos`
- `insumo_id`: Producto
- `impuesto_id`: Tipo de impuesto
- `tasa`: Porcentaje aplicable
- `estado`: Activo/Inactivo

#### Códigos DIAN:
- **'01'** - IVA
- **'05'** - RETEIVA
- **'06'** - RETEFUENTE

## Estado DIAN

### Campos de Control:
- **`dianenviado`** - Boolean (true/false)
- **`diantrackid`** - ID de seguimiento DIAN
- **`diancufe`** - CUFE (Código Único de Facturación)
- **`diandataqr`** - Datos del código QR

### Documentos Soporte:
- **Tabla:** `contabledocsoportes`
- **Mismos campos DIAN** que facturas
- **Script Python:** `interfacefacturacionAviaDocumentosoporte.py`

## Catálogos Utilizados

### Configuraciones:
- **111:** Formas de pago
- **161:** Modalidades de pago
- **171:** Métodos de pago (deprecado, usar tabla `metodopagos`)
- **182:** Monedas
- **190:** Motivos DIAN

### Resoluciones de Facturación:
- **POS:** `clienteserialfactura_id`
- **Electrónica:** `clienteseriafacturaelectronica_id`

## Validaciones del Sistema

### Reglas de Negocio:
- POS no puede ser a crédito
- Ventas extranjeras requieren TRM y moneda
- Validación de stock antes de facturar
- Verificación de resolución DIAN vigente
- Cálculo automático de impuestos y retenciones

### Estados:
- **1:** Activa
- **9:** Anulada

## Integración con Inventarios

### Sistema Kardex:
- **Tabla:** `kardex`
- **Actualización automática** de existencias
- **Control por bodegas**
- **Trazabilidad completa**

### Modelos Relacionados:
- `Insumo`: Productos/servicios
- `Bodega`: Almacenes
- `Inventarioexistencia`: Existencias actuales

## Servicios JSON

### Controlador: `Serviciojson.php`
- **Tamaño:** 278KB (archivo muy grande)
- **Propósito:** Endpoints API y respuestas JSON
- **Integra múltiples módulos:** facturación, inventarios, CRM, proyectos

## Base de Datos

### Configuración:
- **Principal:** PostgreSQL
- **Archivos config:** `config/database.php`
- **Python config:** `dbcfg/database_eholding.ini`

### Convenciones:
- **Modelos:** Nombres en español (Factura, Cliente, etc.)
- **Tablas:** Minúsculas con sufijos (facturas, facturadetalles)
- **Relaciones:** Llaves foráneas con sufijo `_id`

## Seguridad

### Middleware:
- Autenticación requerida
- Validación de funciones por usuario
- Filtrado por `cliente_id` del usuario autenticado

### Funciones:
- **3901:** Función de facturación de venta

## Integración Python

### Scripts de Automatización:
- **Ubicación:** `./cron/`
- **Entorno virtual:** `./cron/.venv/`
- **Configuración:** `dbcfg/database_eholding.ini`

### Script DIAN:
- **`interfacefacturacionAviaDocumentosoporte.py`**
- **Propósito:** Envío documentos soporte tipo 902 a DIAN
- **API:** Integración con Avia
- **Ambientes:** Producción y pruebas

## Flujo de Facturación

### Proceso Normal:
1. **Cotización** (opcional)
2. **Factura** principal
3. **Detalles** de productos
4. **Métodos de pago**
5. **Retenciones** (si aplica)
6. **Integración contable**
7. **Actualización inventario**
8. **Envío DIAN** (si electrónica)

### Validaciones en Cada Paso:
- Existencia de cliente y productos
- Disponibilidad de inventario
- Configuración de resoluciones
- Cálculos matemáticos
- Reglas de negocio específicas