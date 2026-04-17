# Changelog — ESuite GetData API

Registro cronológico de cambios significativos, organizado por **año y mes** (más reciente primero).

**Convención**: al cerrar un cambio relevante (feature, fix, refactor de alcance amplio), agrega una entrada bajo el mes correspondiente con formato `- **YYYY-MM-DD** — `hash` — tipo: descripción`. Detalles largos van en docs dedicados del módulo; aquí solo el resumen y el enlace.

Basado en `git log` del repo. Las fechas reflejan la fecha del commit.

---

## 2026

### 2026-04 — Abril

- **2026-04-15** — `2ce5f8b` — **fix**: Recargar config del cliente tras mutaciones en `api_clients` (invalidación en caliente de `client_configs` / `client_pools`). Ver [version_actual/auto_reload_client_config/auto_reload_client_config.md](../version_actual/auto_reload_client_config/auto_reload_client_config.md).
- **2026-04-15** — `662b83f` — **feat**: Módulo **Warehouses (bodegas)** de consulta read-only; introduce `cliente_id` en `api_clients` y `ClientConfig`. Ver [version_actual/warehouses/warehouses_module.md](../version_actual/warehouses/warehouses_module.md).
- **2026-04-15** — `a756510` — **refactor**: Eliminar módulos deprecated como preparación al rediseño v2 (invoices v1, credit notes v1, kardex v1, sales orders v1). Ver [deprecated/README.md](../deprecated/README.md) y [arquitectura/proyecto_rediseno_api.md](../arquitectura/proyecto_rediseno_api.md).
- **2026-04-15** — `cbe5621` — **feat**: Expandir módulo Kardex con operaciones completas de inventario (previo a la simplificación read-only del rediseño v2).

### 2026-02 — Febrero

- **2026-02-04** — `2279884` — **refactor**: Eliminar endpoints obsoletos del módulo de facturas.
- **2026-02-04** — `be6f3f3` — **refactor**: Eliminar módulo de gestión de lotes (batches).
- **2026-02-04** — `ed34d64` — **feat**: Mejoras al módulo de Notas de Crédito/Débito.

### 2026-01 — Enero

- **2026-01-15** — `f49edd9` — **feat**: Módulo Kardex pasa a usar `codigointerno` para validación de stock.
- **2026-01-15** — `a7463e8` — **feat**: Agregar módulo de Notas de Crédito/Débito.
- **2026-01-13** — `6c7825e` — **feat**: Ajuste en búsqueda de validación de `Clienteserialfacturas`.
- **2026-01-09** — `b9ed4f3` — **feat**: Automatizar obtención de impuestos desde configuración de productos en facturas.
- **2026-01-07** — `77b37aa` — **fix**: Estandarizar formato de timestamp `created_at` sin microsegundos en Comprobantes Contables.
- **2026-01-02** — `0caa4b8` — **feat**: Búsqueda por nombre en Comprobantes Contables.
- **2026-01-02** — `837f2e5` — **feat**: Integrar sistema de inventarios Kardex con módulo de facturas.

---

## 2025

### 2025-12 — Diciembre

- **2025-12-26** — `6d73e38` — **refactor**: Optimizar endpoints de Comprobantes Contables eliminando duplicados.
- **2025-12-26** — `0815253` — **feat**: Módulo completo de **Comprobantes Contables** (`contablecomprobantecontable`). Ver [modulos/accounting_vouchers/](../modulos/accounting_vouchers/).
- **2025-12-25** — `2e797ed` — **feat**: Búsqueda de insumos pasa de `insumo_id` a `codigointerno`; se añade campo `creadopor`.
- **2025-12-09** — `e20a6aa` — **fix**: Módulo proveedor.
- **2025-12-09** — `4bee893` — **fix**: Remover validaciones en Invoices.
- **2025-12-03** — `045241e` — **feat**: Módulo completo de **Sales Orders** (Órdenes de Pedido). Ver [modulos/sales_orders/](../modulos/sales_orders/).

### 2025-11 — Noviembre

- **2025-11-26** — `0f69642` — **fix**: Ajustes en la creación de proveedores.
- **2025-11-23** — `79debe7` — **feat**: Añadir modelo `ProveedorRequest` y método `_insert_proveedor`.

### 2025-10 — Octubre

- **2025-10-24** — `aad7fb1` — **fix**: Corregir tipo de `consecutivo` y `external_id` a `int`.
- **2025-10-24** — `69f2a61` — **refactor**: Mejoras en validación de facturas y configuración de clientes. Ver [changelog_recent.md](changelog_recent.md) para detalle de auth.
- **2025-10-06** — `5edac20` — **feat**: Autenticación doble **JWT + API Key** en endpoints.
- **2025-10-03** — `3127add` — **feat**: Autenticación.
- **2025-10-01** — `e736274` — **feat**: Se añaden librerías pendientes.

### 2025-09 — Septiembre

- **2025-09-29** — `5813f2e` — **feat**: CRUD de Admin Users.
- **2025-09-28** — `9d13420` — **feat**: Ambientes Dev y Prod.
- **2025-09-28** — `b449b24` — **feat**: `.gitignore`.
- **2025-09-28** — `1e1172a` — **feat**: Credenciales en SwaggerUI.
- **2025-09-28** — `3ccd402` — **feat**: CRUD de API Keys.
- **2025-09-26** — `ab2a80f` — **feat**: Endpoint de Auth.
- **2025-09-21** — `6aa4435` — Commit inicial.
- **2025-09-17** — `0b68d4c` — Initial commit.

---

## Documentos de detalle relacionados

Este changelog es un índice. Los cambios con documentación extendida viven en:

- [version_actual/](../version_actual/) — cambios de la versión actual en desarrollo
- [arquitectura/proyecto_rediseno_api.md](../arquitectura/proyecto_rediseno_api.md) — rediseño v2 (warehouses, kardex, sales orders)
- [modulos/accounting_vouchers/changelog_comprobantes_contables.md](../modulos/accounting_vouchers/changelog_comprobantes_contables.md) — changelog específico del módulo
- [historial/changelog_recent.md](changelog_recent.md) — detalle extendido de cambios de auth (2025-10-24)
- [historial/cambios_campos_actualizados.md](cambios_campos_actualizados.md) — cambios de campos
- [historial/schema_fixes.md](schema_fixes.md) — ajustes de esquema
- [historial/implementation_status.md](implementation_status.md) — estado de implementación
