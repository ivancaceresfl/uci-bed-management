# Arquitectura y reglas de negocio

## Arquitectura
Aplicación web desacoplada: SPA en React que consume una API REST (Django REST Framework) y recibe
notificaciones por WebSockets (Django Channels + Redis). Base de datos PostgreSQL. Autenticación con JWT.
Entorno local con Docker Compose para PostgreSQL y Redis.

## Roles (RBAC)
administrador, medico, enfermeria, laboratorio, limpieza, mantenimiento.
El rol de admisión está fuera de alcance; para HU-07 pueden registrar pacientes en espera el médico y
el administrador.

| Capacidad | admin | medico | enfermeria | laboratorio | limpieza | mantenimiento |
|-----------|:-----:|:------:|:----------:|:-----------:|:--------:|:-------------:|
| Gestionar usuarios y roles | X | | | | | |
| Registrar y editar camas | X | | | | | |
| Ver tablero de camas | X | X | X | X | X | X |
| Cambiar estado de cama | X | X | X | | X | X |
| Ver historial de cambios | X | | | | | |
| Lista de espera (registrar, clasificar y cancelar) | X | X | | | | |
| Consultar lista de espera | X | X | X | | | |
| Consultar historial de lista de espera | X | | | | | |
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
Para asignar un paciente desde la lista de espera, la cama debe estar activa y en estado `disponible`;
las camas reservadas no se asignan mediante este flujo.

## Lista de espera y priorización
La app `waitlist` gestiona entradas con los estados `en_espera`, `asignado` y `cancelado`. La hora de
ingreso es `created_at` de la entrada. El registro, cambio explícito de gravedad, asignación y cancelación
corresponden a administrador y médico; la consulta de la lista corresponde a administrador, médico y
enfermería. El historial de eventos solo puede consultarlo administrador. Los permisos se validan en
backend con el rol del usuario; `is_staff` y `is_superuser` no conceden permisos funcionales.

La gravedad es `critico`, `urgente` o `estable`. El servidor ordena por gravedad (crítico antes que
urgente antes que estable) y, dentro de la misma gravedad, por mayor tiempo de espera. Solo la primera
entrada en espera del orden calculado lleva `suggested: true`; es una sugerencia de apoyo, no vinculante.
La gravedad solo se cambia mediante su acción específica. El listado devuelve por defecto entradas en
espera y acepta el filtro `status` para `en_espera`, `asignado` o `cancelado`.

El documento se normaliza recortando extremos, colapsando espacios consecutivos y convirtiendo a
mayúsculas. Solo debe ser único entre entradas `en_espera`, con validación en el servicio y una
restricción única parcial en la base de datos. Una entrada cancelada no reserva su documento.

Las respuestas completas de lista, detalle y acciones corresponden a administrador y médico. Enfermería
recibe únicamente identificador, nombre, edad, motivo, gravedad, estado, sugerencia, tiempo de espera en
segundos y posición de cola; el documento se enmascara mostrando solo sus últimos tres caracteres (si
tiene tres o menos, se enmascara completo). La respuesta de enfermería no incluye motivo de cancelación
ni campos de asignación de usuario.

La asignación solo se realiza sobre una entrada `en_espera` y una cama activa en estado `disponible`;
no se asignan camas reservadas. La entrada y la cama se bloquean en un orden consistente y la asignación
se ejecuta en una única transacción usando el servicio central de transiciones de camas para cambiarla
a `ocupada` y registrar su historial. Cualquier error revierte ambos cambios. Cambiar gravedad, asignar
o cancelar una entrada que no esté en espera se rechaza.

La cancelación requiere un motivo no vacío, recortado y de hasta 200 caracteres; se guarda recortado
en la entrada y el detalle del evento. Las representaciones textuales de entradas y eventos usan solo
identificadores, nunca nombre ni documento.

Los eventos de alta, cambio de gravedad, asignación y cancelación se registran con usuario, fecha y
detalle en un historial sin edición ni borrado por API. El serializer de camas puede exponer únicamente
la gravedad de la asignación más reciente en una cama ocupada, y solo a administrador, médico y
enfermería; nunca expone datos personales del paciente.

## Convenciones
- Ramas: `feature/hu-XX-descripcion-corta`. Commits en español, estilo `feat: ...`, `fix: ...`, `test: ...`, `docs: ...`.
- Un commit o PR pequeño por tarea; cada HU cierra su issue en GitHub.
- Datos de prueba siempre ficticios.
