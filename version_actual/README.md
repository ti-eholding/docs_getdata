# Versión actual — documentación de cambios

Esta carpeta contiene la documentación de los cambios introducidos en la **versión actual** del API. Los documentos raíz de `contexto/` corresponden a versiones previas y no deben mezclarse con los de esta carpeta.

## Commits incluidos

| Commit     | Título                                                             |
|------------|--------------------------------------------------------------------|
| `662b83f`  | feat: Añadir módulo Warehouses (bodegas) de consulta read-only     |
| `2ce5f8b`  | fix: Recargar config del cliente tras mutaciones en api_clients    |

## Índice

- [warehouses/warehouses_module.md](warehouses/warehouses_module.md) — Nuevo módulo de consulta de bodegas (endpoints, queries, modelo de datos) + introducción del campo `cliente_id` en `api_clients` y `ClientConfig`.
- [auto_reload_client_config/auto_reload_client_config.md](auto_reload_client_config/auto_reload_client_config.md) — Invalidación y recarga en caliente de `client_configs` / `client_pools` tras mutaciones en `api_clients`.
