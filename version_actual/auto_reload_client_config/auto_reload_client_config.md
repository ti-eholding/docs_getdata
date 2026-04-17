# Recarga automática de configuración de cliente

## Problema

`DatabaseManager` mantiene dos cachés en memoria que se poblan una única vez, al arrancar el servicio:

- `client_configs: Dict[str, ClientConfig]` — se carga desde `api_clients` en `load_client_configs()`.
- `client_pools: Dict[str, asyncpg.Pool]` — se crea bajo demanda en `get_client_pool()` y se reutiliza.

Cuando un superusuario ejecuta operaciones administrativas sobre la tabla `api_clients` (crear, actualizar, desactivar o rotar el API Key), esos cambios impactan solo la master DB pero **no** los cachés. Resultado: el API sigue sirviendo la configuración anterior hasta que se reinicia el proceso. Los síntomas típicos eran:

- API Keys recién rotadas que seguían aceptando la clave vieja.
- Clientes desactivados que permanecían operativos.
- Cambios de `cliente_id`, `rate_limit` o `allowed_ips` ignorados.
- Cambios en `database_config` que no se aplicaban porque el pool ya estaba abierto contra la DB anterior.

## Solución

Se añade `DatabaseManager.reload_client_config(client_code)` en [app/core/database.py](../../app/core/database.py). La función:

1. Relee la fila de `api_clients` desde la master DB.
2. Cierra y descarta el pool previo de ese `client_code` (para que el próximo acceso abra uno nuevo con la configuración actualizada).
3. Si la fila ya no existe o `active = false`, elimina la entrada del caché de configs.
4. Si la fila está activa, reconstruye `ClientConfig` y la persiste en `client_configs`.

```python
async def reload_client_config(self, client_code: str) -> Optional[ClientConfig]:
    async with self.master_pool.acquire() as conn:
        row = await conn.fetchrow("""
            SELECT client_code, client_name, api_key, active, rate_limit,
                   allowed_ips, database_config, cliente_id, created_at, updated_at
            FROM api_clients
            WHERE client_code = $1
        """, client_code)

    pool = self.client_pools.pop(client_code, None)
    if pool is not None:
        await pool.close()

    if not row or not row["active"]:
        self.client_configs.pop(client_code, None)
        return None

    client_config = ClientConfig({...})
    self.client_configs[client_code] = client_config
    return client_config
```

### Puntos de invocación

`app/api/routes/api_clients.py` invoca `db_manager.reload_client_config(client_code)` al final de cada endpoint mutador, justo después del `COMMIT`:

| Endpoint                             | Momento de recarga                                                |
|--------------------------------------|-------------------------------------------------------------------|
| `POST /api-clients`                  | Tras insertar el nuevo registro                                   |
| `PUT /api-clients/{client_code}`     | Tras actualizar nombre, rate_limit, allowed_ips, etc.             |
| `DELETE /api-clients/{client_code}`  | Tras desactivar (soft delete); elimina el caché                   |
| `POST /api-clients/{client_code}/rotate-key` | Tras rotar el API Key                                     |

## Por qué esta estrategia

- **Recarga selectiva:** sólo afecta al cliente modificado, no re-carga los N clientes restantes (que pueden ser muchos en producción).
- **Cierre explícito del pool:** evita que queden conexiones huérfanas contra `database_config` obsoleto. Si el cierre falla, se loguea como warning pero no se interrumpe la operación — la siguiente petición abrirá un pool nuevo de todos modos.
- **Idempotente:** si la fila ya no existe, limpia caché y retorna `None`. No requiere lógica especial de "primera vez" vs "recarga".
- **Sin dependencia de eventos externos** (Redis pub/sub, PostgreSQL LISTEN/NOTIFY, etc.). La operación administrativa ya corre en el mismo proceso, así que llamar directamente al método es lo más simple y confiable.

## Consideraciones

- En despliegues **multi-instancia** (varios workers uvicorn o varias réplicas), cada proceso tiene sus propios cachés. Este fix sólo recarga la instancia que recibió la petición administrativa; las demás seguirán viendo la config vieja hasta reiniciar o hasta que se implemente un mecanismo de invalidación distribuido (pub/sub). Para el modelo actual (un único contenedor por ambiente) es suficiente.
- La columna `cliente_id` se incluye explícitamente en el `SELECT` de `reload_client_config` para mantener paridad con `load_client_configs`.
