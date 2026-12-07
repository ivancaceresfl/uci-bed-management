# Sprint 4: Egreso, flujo operativo y notificaciones (2 semanas)

## Objetivo
Implementar el egreso formal de pacientes, la creación y gestión de tareas de limpieza y
mantenimiento, y preparar un punto único de emisión de eventos. La entrega 4A cubre HU-15, HU-18 y
HU-19; la entrega 4B cubre HU-20 y conecta los eventos a WebSockets. No se implementan WebSockets
en 4A.

## Historias de usuario
- **Entrega 4A:** HU-15, HU-18 y HU-19 (ver `docs/backlog.md`).
- **Entrega 4B:** HU-20 (ver `docs/backlog.md`).

## Sprint Backlog

### Entrega 4A — Backend
- [x] S4-01 Crear un emisor común de eventos, desacoplado de Channels, que programe emisiones con
  `transaction.on_commit` y no incluya datos personales.
- [x] S4-02 Añadir estado `egresado`, categorías de egreso, campos de egreso y evento de historial
  en waitlist; generar una migración nueva sin modificar `0001`.
- [x] S4-03 Implementar egreso transaccional para administrador, médico y enfermería: bloquear
  entrada y cama en ese orden, registrar actor/fecha/categoría, escribir historial y cambiar la cama
  a `en_limpieza` mediante el servicio central.
- [x] S4-04 Exponer `?status=egresado` para administrador, médico y enfermería; mantener serializers
  por rol: enfermería ve estado, categoría y fecha, pero no usuario de egreso ni datos de asignación.
- [x] S4-05 Registrar desde `WaitlistConfig.ready()` una guardia que rechace `ocupada -> en_limpieza`
  por `change-status` cuando exista un paciente activo; mantener permitida la transición de ocupación
  manual sin paciente.
- [x] S4-06 Añadir la vía interna de transición usada por egreso, que omite la guardia sin omitir el
  historial ni las reglas de transición centralizadas.
- [x] S4-07 Crear `apps/housekeeping` y `BedTask`, con CHECKs para coherencia de estado/fechas y
  unicidad condicional de tarea abierta por cama y tipo.
- [x] S4-08 Registrar el manejador de tareas desde `HousekeepingConfig.ready()`; crear/cerrar tareas
  dentro de la transacción central de cambio de cama. Beds debe funcionar si no se registró el
  manejador.
- [x] S4-09 Implementar `sync_bed_tasks`, idempotente y manual, para camas existentes en limpieza o
  mantenimiento; tareas sincronizadas sin solicitante se muestran como “Sistema”.
- [x] S4-10 Implementar bandeja y acciones: filtros/visibilidad por rol, serializers por rol, iniciar
  y finalizar con bloqueo, transacción y horas fijadas por servidor.
- [x] S4-11 Finalizar limpieza hacia disponible o mantenimiento
  (`requires_maintenance=true`); finalizar mantenimiento hacia disponible. Crear la tarea siguiente
  en el mismo flujo y rechazar segundos intentos con `400`.
- [x] S4-12 Registrar waitlist/housekeeping en configuración y URLs; generar migraciones waitlist
  `0002` y housekeeping `0001_initial`.
- [x] S4-13 Cubrir roles, `is_staff`/`is_superuser`, privacidad, transiciones, CHECKs, rollback,
  concurrencia, serialización y sincronización idempotente.
- [x] S4-14 Verificar que clínica, laboratorio y enfermería excluyan egresados por la consulta común
  de internados activos, sin cancelar automáticamente indicaciones ni solicitudes.
- [x] S4-15 Probar el registro de guardia y manejador en `AppConfig.ready()`; comprobar emisión solo
  tras commit y ausencia de eventos si hay rollback.

### Entrega 4A — Frontend
- [x] S4-16 Añadir acción de egreso a la ficha con confirmación y categorías alta, traslado y
  fallecimiento.
- [x] S4-17 Añadir filtro “Egresados” a la lista de espera y mostrar solo los campos que permite la
  respuesta por rol.
- [x] S4-18 Crear bandeja “Limpieza y mantenimiento” con pestañas/filtros por tipo y tareas abiertas;
  incluir actor de solicitud/inicio según estado.
- [x] S4-19 Añadir acciones Iniciar y Finalizar según rol; al finalizar limpieza, permitir indicar si
  requiere mantenimiento.
- [x] S4-20 Mostrar notas de mantenimiento solo a mantenimiento y administrador, con la advertencia
  “No incluya nombres ni documentos”; mostrar “Sin descripción” cuando corresponda.
- [x] S4-21 Añadir rutas, menú, protección por rol, estados de carga/error/vacío, accesibilidad y
  diseño adaptable; usar refresco periódico en 4A, sin WebSockets.

### Entrega 4B — Backend y eventos
- [ ] S4-22 Conectar el emisor común a Channels/Redis sin mover reglas de negocio a consumers.
- [ ] S4-23 Autorizar suscripciones y grupos de WebSocket según rol; rechazar roles no autorizados.
- [ ] S4-24 Publicar eventos mínimos de egreso, cambio de estado de cama y tarea; emitir únicamente
  después del commit y sin datos personales.
- [ ] S4-25 Probar autorización, distribución por rol, payloads, commit/rollback, reconexión y
  eventos simultáneos.

### Entrega 4B — Frontend
- [ ] S4-26 Conectar las pantallas de lista de espera, camas y bandejas a los eventos autorizados;
  actualizar datos sin recarga completa.
- [ ] S4-27 Gestionar carga inicial, reconexión, desconexión y fallback a consulta periódica.
- [ ] S4-28 Verificar accesibilidad, roles, privacidad y comportamiento ante eventos duplicados o
  fuera de orden.

## Criterios de aceptación — Entrega 4A
- Solo administrador, médico y enfermería pueden egresar una entrada asignada; el motivo es una
  categoría cerrada y la fecha/usuario los fija el servidor.
- El egreso actualiza entrada, historial y cama en una transacción; cualquier fallo revierte todos
  los cambios.
- Una entrada egresada deja de ser paciente internado activo para clínica, laboratorio y enfermería.
- La lista acepta `?status=egresado`; enfermería ve categoría y fecha, pero no `discharged_by` ni
  datos de asignación.
- `change-status` rechaza `ocupada -> en_limpieza` si hay paciente activo; la ocupación manual sin
  paciente aún permite la transición. La vía interna del egreso omite solo esa guardia.
- Una tarea se crea automáticamente al entrar a limpieza o mantenimiento y se cierra al salir del
  estado, dentro de la misma transacción.
- Solo hay una tarea abierta por cama y tipo; las restricciones también se aplican en base de datos.
- La sincronización de camas existentes es manual e idempotente.
- Limpieza ve su bandeja y categoría `egreso`/`otro`, nunca notas de mantenimiento ni datos de
  pacientes. Mantenimiento ve su bandeja y nota; administrador ve ambas bandejas y tareas
  finalizadas, pero no ejecuta acciones.
- Pendientes muestran solicitante o “Sistema”; tareas en proceso muestran quién las inició.
- Iniciar/finalizar fija usuario y hora del servidor; segundos intentos responden `400`.
- Eventos pasan por un único emisor y se publican solo después de commit. No hay WebSockets en 4A.

## Criterios de aceptación — Entrega 4B
- Los WebSockets autorizan conexión y suscripción según el rol, sin depender de `is_staff` ni
  `is_superuser`.
- Eventos de egreso, cama y tareas llegan a los roles pertinentes después del commit; nunca se
  emiten si la transacción revierte.
- Los payloads no incluyen nombre, documento, motivo de ingreso ni otros datos personales.
- Las pantallas actualizan sus datos sin recarga completa y cuentan con estado inicial y recuperación
  ante desconexión.

## Fuera de alcance
- Reportes e indicadores (Sprint 5).
- Asignación nominal de personal a tareas y listas de verificación de limpieza.
- Cancelación automática de indicaciones médicas o solicitudes pendientes al egresar.
- Categorías de falla de mantenimiento; se usa nota libre de hasta 200 caracteres con advertencia.
