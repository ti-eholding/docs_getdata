# Contexto del Proyecto — Índice

Documentación de apoyo para el API `esuite_getdata_api` (puente Ecommerce ↔ ESuite).

> ⚠️ `contexto/` está en `.gitignore` — estos archivos no se versionan. La documentación oficial del código vive junto al código fuente.

---

## Estructura

```
contexto/
├── INDEX.md                 ← este archivo
├── arquitectura/            Diseño general, seguridad, roles, requerimientos
├── guias_cliente/           Docs orientadas al consumidor del API
├── modulos/                 Un subdirectorio por dominio funcional
│   ├── api_clients/
│   ├── invoices/
│   ├── sales_orders/
│   ├── accounting_vouchers/
│   ├── kardex/
│   ├── inventarios/
│   └── base64/
├── esquema_db/              CSVs de tablas, índices y FKs del ESuite base
├── historial/               Changelogs y cambios de esquema
├── version_actual/          Cambios de la versión actual (ver su README)
└── deprecated/              Docs de versiones anteriores (no usar)
```

---

## Arquitectura

- [arquitectura/arquitectura_esuite_base.md](arquitectura/arquitectura_esuite_base.md) — Arquitectura base del sistema ESuite
- [arquitectura/decisiones_arquitectura_api.md](arquitectura/decisiones_arquitectura_api.md) — Decisiones arquitectónicas del API
- [arquitectura/autenticacion_y_seguridad.md](arquitectura/autenticacion_y_seguridad.md) — Autenticación (API Key + JWT) y seguridad
- [arquitectura/sistema_roles_permisos.md](arquitectura/sistema_roles_permisos.md) — Roles y permisos
- [arquitectura/requerimientos_proyecto.md](arquitectura/requerimientos_proyecto.md) — Requerimientos originales
- [arquitectura/proyecto_rediseno_api.md](arquitectura/proyecto_rediseno_api.md) — Proyecto de rediseño

## Guías para clientes del API

- [guias_cliente/guia_uso_api_cliente.md](guias_cliente/guia_uso_api_cliente.md) — Guía completa de uso
- [guias_cliente/api_documentation.md](guias_cliente/api_documentation.md) — Documentación del API
- [guias_cliente/api_endpoints_documentation.md](guias_cliente/api_endpoints_documentation.md) — Endpoints generales
- [guias_cliente/ejemplos_integracion.md](guias_cliente/ejemplos_integracion.md) — Ejemplos de integración
- [guias_cliente/esuite_api_guia_cliente.docx](guias_cliente/esuite_api_guia_cliente.docx) — Versión Word

## Módulos

### api_clients
- [modulos/api_clients/api_clients_module.md](modulos/api_clients/api_clients_module.md)

### invoices
- [modulos/invoices/invoices_endpoints.md](modulos/invoices/invoices_endpoints.md)

### sales_orders
- [modulos/sales_orders/sales_orders_endpoints.md](modulos/sales_orders/sales_orders_endpoints.md)
- [modulos/sales_orders/sales_order_fields.md](modulos/sales_orders/sales_order_fields.md)
- Ejemplos: [sales_order_example.json](modulos/sales_orders/sales_order_example.json), [sales_order_minimal_example.json](modulos/sales_orders/sales_order_minimal_example.json), [sales_order_batch_example.json](modulos/sales_orders/sales_order_batch_example.json)

### accounting_vouchers
- [modulos/accounting_vouchers/readme.md](modulos/accounting_vouchers/readme.md) — Punto de entrada
- [modulos/accounting_vouchers/index.md](modulos/accounting_vouchers/index.md) — Índice interno del módulo
- [modulos/accounting_vouchers/accounting_vouchers_module.md](modulos/accounting_vouchers/accounting_vouchers_module.md) — Documentación técnica
- [modulos/accounting_vouchers/architecture_comprobantes.md](modulos/accounting_vouchers/architecture_comprobantes.md) — Arquitectura
- [modulos/accounting_vouchers/quick_reference_comprobantes.md](modulos/accounting_vouchers/quick_reference_comprobantes.md) — Referencia rápida
- [modulos/accounting_vouchers/api_endpoints_quick_reference.md](modulos/accounting_vouchers/api_endpoints_quick_reference.md) — Endpoints
- [modulos/accounting_vouchers/faq_comprobantes_contables.md](modulos/accounting_vouchers/faq_comprobantes_contables.md) — FAQ
- [modulos/accounting_vouchers/provider_handling.md](modulos/accounting_vouchers/provider_handling.md) — Manejo de proveedores
- [modulos/accounting_vouchers/cambios_sistema_proveedores.md](modulos/accounting_vouchers/cambios_sistema_proveedores.md)
- [modulos/accounting_vouchers/comprobantes_contables_guia.md](modulos/accounting_vouchers/comprobantes_contables_guia.md)
- [modulos/accounting_vouchers/changelog_comprobantes_contables.md](modulos/accounting_vouchers/changelog_comprobantes_contables.md)
- [modulos/accounting_vouchers/deployment_ready.md](modulos/accounting_vouchers/deployment_ready.md)
- [modulos/accounting_vouchers/implementation_complete.md](modulos/accounting_vouchers/implementation_complete.md)
- [modulos/accounting_vouchers/resumen_implementacion_comprobantes.md](modulos/accounting_vouchers/resumen_implementacion_comprobantes.md)
- [modulos/accounting_vouchers/project_summary.md](modulos/accounting_vouchers/project_summary.md)
- [modulos/accounting_vouchers/verification_checklist.md](modulos/accounting_vouchers/verification_checklist.md)
- Ejemplos: [accounting_voucher_example.json](modulos/accounting_vouchers/accounting_voucher_example.json), [accounting_voucher_example_with_concept_providers.json](modulos/accounting_vouchers/accounting_voucher_example_with_concept_providers.json)

### kardex
- [modulos/kardex/readme.md](modulos/kardex/readme.md)
- [modulos/kardex/kardex_readme.md](modulos/kardex/kardex_readme.md)
- [modulos/kardex/kardex_inventory_system.md](modulos/kardex/kardex_inventory_system.md)
- [modulos/kardex/kardex_integration_guide.md](modulos/kardex/kardex_integration_guide.md)
- Código de referencia: `kardex_models.py`, `kardex_routes.py`, `kardex_service.py`
- [modulos/kardex/docs/](modulos/kardex/docs/) — Documentación adicional (inventario/especificación)

### inventarios
- [modulos/inventarios/sistema_inventario_explicacion.md](modulos/inventarios/sistema_inventario_explicacion.md) — **Documento principal**
- [modulos/inventarios/inventario_existencias_combos.md](modulos/inventarios/inventario_existencias_combos.md) — Especificación funcional
- [modulos/inventarios/setup_inventario_existencias.sql](modulos/inventarios/setup_inventario_existencias.sql) — Triggers y funciones PostgreSQL

### base64
- [modulos/base64/funcionalidad_base64.md](modulos/base64/funcionalidad_base64.md)

## Esquema de base de datos

CSVs exportados del ESuite base:

- [esquema_db/bodegas.csv](esquema_db/bodegas.csv)
- [esquema_db/insumos.csv](esquema_db/insumos.csv)
- [esquema_db/kardexes.csv](esquema_db/kardexes.csv)
- [esquema_db/ordenpedidos.csv](esquema_db/ordenpedidos.csv)
- [esquema_db/ordenpedidodetalles.csv](esquema_db/ordenpedidodetalles.csv)
- [esquema_db/indices_de_las_tablas.csv](esquema_db/indices_de_las_tablas.csv)
- [esquema_db/foreign_keys.csv](esquema_db/foreign_keys.csv)

## Historial

- [historial/changelog.md](historial/changelog.md) — **Changelog principal** (por año/mes, todos los cambios)
- [historial/changelog_recent.md](historial/changelog_recent.md) — Detalle extendido de cambios de auth (2025-10-24)
- [historial/schema_fixes.md](historial/schema_fixes.md) — Ajustes de esquema
- [historial/cambios_campos_actualizados.md](historial/cambios_campos_actualizados.md) — Campos actualizados
- [historial/implementation_status.md](historial/implementation_status.md) — Estado de implementación

## Versión actual

- [version_actual/README.md](version_actual/README.md) — Cambios de la versión actual (warehouses, auto-reload)

## Deprecated

- [deprecated/README.md](deprecated/README.md) — Docs de versiones anteriores
