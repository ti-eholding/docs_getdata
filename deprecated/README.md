# Módulos Deprecados

Esta carpeta contiene la documentación histórica de módulos que fueron eliminados del API durante el rediseño de **abril 2026** orientado a la integración Ecommerce ↔ ESuite.

## Módulos eliminados

| Módulo | Documento | Razón principal |
|---|---|---|
| Sales Orders v1 | [sales_orders_v1.md](sales_orders_v1.md) | Lógica acoplada a creación de órdenes complejas con cálculos contables; alcance no alineado con flujo Ecommerce → ESuite |
| Kardex v1 | [kardex_v1.md](kardex_v1.md) | Mezclaba operaciones internas (entradas/salidas/traslados/anulaciones) con consultas de stock; debe limitarse a consultas y conciliación |
| Invoices v1 | [invoices_v1.md](invoices_v1.md) | Dependía de KardexService para descontar inventario; la facturación es exclusiva del ERP ESuite, no del API |
| Credit Notes v1 | [credit_notes_v1.md](credit_notes_v1.md) | Mal construido (rutas comentadas, anulación incompleta); emisión de notas crédito/débito es exclusiva del ERP ESuite |

## ¿Por qué conservar esta documentación?

- **Trazabilidad de decisiones**: explicar por qué se eliminó algo evita reintroducir las mismas patologías.
- **Recuperación de lógica útil**: validaciones, queries SQL y reglas de negocio descritas aquí pueden reaprovecharse en módulos nuevos.
- **Onboarding**: nuevos colaboradores entienden el "antes" y el "por qué del cambio".

> **No restaurar estos módulos sin discusión previa.** Si surge una necesidad que parece justificarlo, primero revisar si el rediseño actual (Bodegas, Kardex v2 read-only, Sales Orders v2, Webhooks) ya la cubre o puede extenderse.
