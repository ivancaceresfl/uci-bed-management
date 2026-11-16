# Arquitectura y reglas de negocio

## Arquitectura
Aplicación web desacoplada: SPA en React que consume una API REST (Django REST Framework) y recibe
notificaciones por WebSockets (Django Channels + Redis). Base de datos PostgreSQL. Autenticación con JWT.
Entorno local con Docker Compose para PostgreSQL y Redis.

## Roles (RBAC)
administrador, medico, enfermeria, laboratorio, limpieza, mantenimiento.
Pendiente de decidir con el Product Owner: si existe un rol de admisión para HU-07; mientras tanto
pueden registrar pacientes en espera el médico y el administrador.

| Capacidad | admin | medico | enfermeria | laboratorio | limpieza | mantenimiento |
|-----------|:-----:|:------:|:----------:|:-----------:|:--------:|:-------------:|
| Gestionar usuarios y roles | X | | | | | |
| Registrar y editar camas | X | | | | | |
| Ver tablero de camas | X | X | X | X | X | X |
| Cambiar estado de cama | X | X | X | | X | X |
| Ver historial de cambios | X | | | | | |
| Lista de espera (registrar, clasificar) | X | X | | | | |
| Asignar cama a paciente | X | X | | | | |
| Indicaciones médicas y pedidos de laboratorio | | X | | | | |
| Signos vitales y checklist de medicación | | | X | | | |
| Solicitar limpieza de cama | | | X | | | |
| Cargar resultados de laboratorio | | | | X | | |
| Bandeja de limpieza | | | | | X | |
| Bandeja de mantenimiento | | | | | | X |
| Reportes e indicadores | X | | | | | |

Esta matriz es la propuesta inicial; se ajusta conforme avanzan los sprints y la valida el Product Owner.
Los permisos finos (por ejemplo, qué transición puede hacer cada rol) se definen en cada HU.

## Estados de la cama y transiciones permitidas
Estados: `ocupada`, `en_limpieza`, `en_mantenimiento`, `disponible`, `reservada`.

| Desde | Hacia |
|-------|-------|
| disponible | reservada, ocupada, en_mantenimiento |
| reservada | ocupada, disponible |
| ocupada | en_limpieza |
| en_limpieza | disponible, en_mantenimiento |
| en_mantenimiento | disponible |

Toda transición registra: cama, estado anterior, estado nuevo, usuario responsable y marca de tiempo.
Solo se puede asignar a un paciente una cama en estado `disponible` (o `reservada` para ese paciente).

## Lista de espera y priorización
Gravedad: `critico`, `urgente`, `estable`. Orden: primero por gravedad (crítico antes que urgente
antes que estable) y, dentro de la misma gravedad, por mayor tiempo de espera. El sistema sugiere el
siguiente paciente cuando se libera una cama compatible, pero la sugerencia NO es vinculante.

## Convenciones
- Ramas: `feature/hu-XX-descripcion-corta`. Commits en español, estilo `feat: ...`, `fix: ...`, `test: ...`, `docs: ...`.
- Un commit o PR pequeño por tarea; cada HU cierra su issue en GitHub.
- Datos de prueba siempre ficticios.
