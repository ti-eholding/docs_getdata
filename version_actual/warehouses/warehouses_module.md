# Módulo de Bodegas (Warehouses)

## Introducción

Módulo **read-only** que expone el catálogo de bodegas (tabla `bodegas`) del cliente. Permite listar las bodegas activas y obtener el detalle de una bodega específica — incluyendo tipo de bodega y centro de costos — a partir del `cliente_id` asociado al API Key.

Está pensado para integraciones externas (por ejemplo, ecommerce) que necesitan conocer qué bodegas existen en ESuite antes de enviar movimientos de stock, órdenes de venta o facturas.

## Arquitectura

### Ubicación de archivos

```
app/
├── models/
│   └── warehouses.py              # Modelos Pydantic (respuesta)
├── api/
│   └── routes/
│       └── warehouses.py          # Endpoints HTTP
└── services/
    └── warehouse_service.py       # Lógica de consulta a DB
```

### Registro del router

Se registra en [main.py](../main.py) bajo el prefijo `/api/v1`:

```python
app.include_router(warehouses.router, prefix="/api/v1", tags=["Warehouses"])
```

### Base de datos

El módulo consulta la DB **tenant** del cliente (no la master). Tablas involucradas:

| Tabla             | Uso                                                                     |
|-------------------|-------------------------------------------------------------------------|
| `bodegas`         | Fuente principal                                                        |
| `catalogodetalle` | Resuelve `tipobodega_id` → nombre legible (filtro `catalogotitulo_id = 122`) |
| `cencostos`       | Resuelve `cencosto_id` → `nombre_cct` (solo en el detalle)              |

Filtros aplicados a `bodegas` en todas las consultas:

- `cliente_id = <cliente_id del API Key>` — aislamiento multi-empresa dentro del tenant.
- `estado_id = 1` — solo bodegas activas.

### Dependencia de `cliente_id`

`cliente_id` es un campo **entero** que identifica la empresa dentro de la DB tenant (no debe confundirse con `client_code`, que es la cadena que identifica al tenant). Se almacena en `api_clients.cliente_id` (master DB) y se carga al levantar la API dentro de `ClientConfig.cliente_id`.

Si el API Key no tiene `cliente_id` configurado, los endpoints responden **HTTP 500** con el mensaje `cliente_id no configurado para este API key`.

Asignación vía CLI:

```bash
python scripts/client_management.py create <code> "<name>" \
  --db-host ... --db-name ... --db-user ... --db-password ... \
  --cliente-id 1

python scripts/client_management.py update <code> --cliente-id 1
```

## Modelos de datos

Definidos en [app/models/warehouses.py](../app/models/warehouses.py):

### `WarehouseResponse`
Representación resumida utilizada en el listado.

| Campo       | Tipo   | Descripción              |
|-------------|--------|--------------------------|
| `bodega_id` | `int`  | ID de la bodega          |
| `nombre`    | `str`  | Nombre de la bodega      |
| `activa`    | `bool` | `true` si `estado_id = 1`|

### `WarehouseListResponse`
Envoltorio de la respuesta de listado.

| Campo        | Tipo                      | Descripción        |
|--------------|---------------------------|--------------------|
| `total`      | `int`                     | Cantidad total     |
| `warehouses` | `List[WarehouseResponse]` | Lista de bodegas   |

### `WarehouseDetailResponse`
Detalle completo de una bodega.

| Campo          | Tipo            | Descripción                                            |
|----------------|-----------------|--------------------------------------------------------|
| `bodega_id`    | `int`           | ID de la bodega                                        |
| `bodegakey`    | `str \| null`   | Clave alternativa alfanumérica                         |
| `nombre`       | `str`           | Nombre de la bodega                                    |
| `tipobodega`   | `str \| null`   | Tipo resuelto desde `catalogodetalle` (título 122)     |
| `centrocostos` | `str \| null`   | `nombre_cct` del centro de costos asociado             |
| `codigo`       | `str \| null`   | Código interno                                         |
| `activa`       | `bool`          | `true` si `estado_id = 1`                              |

## Endpoints

Todos los endpoints requieren autenticación vía `X-API-Key`.

### `GET /api/v1/warehouses`

Lista las bodegas activas del `cliente_id` asociado al API Key.

**Query SQL (resumen):**

```sql
SELECT b.id, b.nombre, b.estado_id, b.bodegakey, b.codigo,
       cd.nombre AS tipobodega
FROM bodegas b
LEFT JOIN catalogodetalle cd
    ON cd.id = b.tipobodega_id
    AND cd.catalogotitulo_id = 122
WHERE b.cliente_id = $1 AND b.estado_id = 1
ORDER BY b.nombre;
```

**Respuesta 200:**

```json
{
  "total": 2,
  "warehouses": [
    { "bodega_id": 1, "nombre": "Bodega Principal", "activa": true },
    { "bodega_id": 2, "nombre": "Bodega Secundaria", "activa": true }
  ]
}
```

**Errores:**

| Código | Motivo                                           |
|--------|--------------------------------------------------|
| 401    | API Key inválido                                 |
| 429    | Rate limit excedido                              |
| 500    | `cliente_id` no configurado / error de consulta  |

### `GET /api/v1/warehouses/{bodega_id}`

Obtiene el detalle de una bodega. El parámetro `bodega_id` acepta **dos formatos**:

- El ID numérico (`bodegas.id`).
- El `bodegakey` alfanumérico (`bodegas.bodegakey`).

**Query SQL (resumen):**

```sql
SELECT b.id, b.nombre, b.estado_id, b.bodegakey, b.codigo,
       cd.nombre AS tipobodega,
       cc.nombre_cct AS centrocostos
FROM bodegas b
LEFT JOIN catalogodetalle cd
    ON cd.indice = b.tipobodega_id
    AND cd.catalogotitulo_id = 122
LEFT JOIN cencostos cc
    ON cc.id = b.cencosto_id
WHERE (b.id::text = $1 OR b.bodegakey = $1)
  AND b.cliente_id = $2
  AND b.estado_id = 1;
```

> **Nota:** el cast `b.id::text = $1` permite compartir el mismo parámetro para el ID numérico y el `bodegakey` textual. Los paréntesis alrededor del `OR` son críticos: sin ellos, la precedencia de `AND` permitiría devolver bodegas de otro cliente o inactivas.

**Respuesta 200:**

```json
{
  "bodega_id": 1,
  "bodegakey": "BOD-001",
  "nombre": "Bodega Principal",
  "tipobodega": "Almacén general",
  "centrocostos": "CC-01",
  "codigo": "B001",
  "activa": true
}
```

**Errores:**

| Código | Motivo                                           |
|--------|--------------------------------------------------|
| 401    | API Key inválido                                 |
| 404    | Bodega no encontrada o inactiva                  |
| 429    | Rate limit excedido                              |
| 500    | `cliente_id` no configurado / error de consulta  |

## Servicio

`WarehouseService` ([app/services/warehouse_service.py](../app/services/warehouse_service.py)) encapsula el acceso a la DB tenant. Requiere `client_code` y `cliente_id` en el constructor.

| Método                          | Retorno                    | Uso                                                 |
|---------------------------------|----------------------------|-----------------------------------------------------|
| `list_warehouses()`             | `List[Dict[str, Any]]`     | Bodegas activas del cliente                         |
| `get_warehouse(bodega_id: str)` | `Optional[Dict[str, Any]]` | Detalle por `id` o `bodegakey`                      |
| `warehouse_exists(bodega_id)`   | `bool`                     | Helper de validación para otros módulos             |

Todas las consultas envuelven la ejecución en `try/except` y registran `traceback.format_exc()` vía `structlog` antes de re-lanzar la excepción. Los endpoints añaden otra capa de `try/except` que convierte cualquier error no HTTP a `HTTP 500`.

## Consideraciones de seguridad

- **Aislamiento multi-tenant:** el `client_code` selecciona la DB; el `cliente_id` filtra la empresa dentro de esa DB. Ambos se obtienen del API Key — **nunca** deben aceptarse como entrada del usuario.
- **Paréntesis en condiciones `OR`:** cualquier modificación futura de la query debe preservar el agrupamiento `(b.id::text = $1 OR b.bodegakey = $1)` para no bypassear el filtro por tenant/estado.
- **Módulo read-only:** no expone endpoints de creación/actualización/eliminación. Mantener esta restricción salvo requerimiento explícito.
