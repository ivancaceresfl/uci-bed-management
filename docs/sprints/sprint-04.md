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

### Entrega 4B — Backend
- [ ] S4-22 Crear `apps/notifications` con notificaciones, lecturas y tickets WebSocket de un solo
  uso; incluir una migración inicial con restricciones para eventos, roles y mensajes válidos.
- [ ] S4-23 Exponer listado de las últimas 50 notificaciones con contador de no leídas y acciones
  para marcar una o todas como leídas; autenticar a los seis roles y purgar registros con más de
  30 días mediante un comando manual idempotente.
- [ ] S4-24 Registrar en `NotificationsConfig.ready()` los manejadores del emisor común; añadir
  emisiones faltantes en laboratorio, clínica y waitlist sin importar notifications desde esas apps.
  Centralizar plantillas fijas y mantener separados avisos persistidos y señales efímeras de
  actualización.
- [ ] S4-25 Persistir avisos y enviar ambos tipos de mensaje únicamente después del commit. Aislar
  fallos de persistencia, Redis y manejadores sin datos personales y sin afectar la operación clínica.
- [ ] S4-26 Configurar Daphne, ASGI, Channels y Redis por entorno; autenticar WebSockets con tickets
  cuyo hash se consume atómicamente, validar origen exacto, revalidar usuario/rol cada cinco minutos,
  limitar conexiones a 30 minutos y mantener como máximo tres por usuario.
- [ ] S4-27 Probar roles, origen, tickets vencidos/reutilizados y concurrentes, límites de conexión,
  grupos y payloads serializados, callbacks commit/rollback, fallos aislados, endpoints y registro
  de manejadores. Probar consumers con utilidades síncronas de Channels, sin pytest-asyncio.

### Entrega 4B — Frontend
- [ ] S4-28 Añadir campana, contador de no leídas, panel y marcado como leído; obtener un ticket por
  API autenticada, conectar por WebSocket, anunciar mensajes con `aria-live` y reconectar con espera
  creciente.
- [ ] S4-29 Actualizar camas, lista de espera, ficha clínica y bandejas al recibir señales de los
  temas permitidos; conservar consulta periódica como fallback y evitar recargas completas.
- [ ] S4-30 Verificar accesibilidad, navegación por destino, privacidad, desconexión, eventos
  duplicados/fuera de orden y recuperación mediante las APIs REST.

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
- La API autentica a cualquiera de los seis roles; solo usuarios activos pueden pedir tickets y
  conectar. Un ticket aleatorio de un solo uso, válido 30 segundos, se persiste únicamente como hash
  y se consume atómicamente. No se usa JWT en la URL.
- El origen WebSocket debe coincidir exactamente con uno de los orígenes configurados (scheme, host
  y puerto); conexiones sin origen válido se rechazan.
- Cada usuario tiene como máximo tres conexiones simultáneas; al abrirse una cuarta se cierra la más
  antigua. La conexión dura como máximo 30 minutos y revalida usuario activo y rol cada cinco minutos.
- Los grupos son por rol. Los mensajes persistidos contienen texto fijo y se guardan una vez por cada
  rol destinatario; las señales efímeras solo incluyen el tema, no texto, y no se persisten.
- La persistencia y el envío se ejecutan después del commit. Rollback no produce notificación ni
  mensaje; fallos de persistencia o de Redis se registran sin datos personales y no revierten la
  operación clínica.
- Notificaciones REST devuelven las últimas 50 y el contador de no leídas; cualquier rol autenticado
  puede marcar una o todas como leídas. `purge_notifications` elimina registros de más de 30 días y es
  manual e idempotente.
- Los eventos y destinatarios corresponden al contrato documentado en Arquitectura; mensajes y
  payloads serializados nunca exponen nombre, documento, motivo, resultado, notas ni indicaciones.
- Las pantallas consultan de nuevo la API al recibir temas relevantes, mantienen un fallback periódico
  y se recuperan de desconexiones sin recarga completa. La ficha de cama puede mostrar al paciente
  actual si la cama fue reutilizada antes de que se abra la notificación.

## Fuera de alcance
- Reportes e indicadores (Sprint 5).
- Asignación nominal de personal a tareas y listas de verificación de limpieza.
- Cancelación automática de indicaciones médicas o solicitudes pendientes al egresar.
- Categorías de falla de mantenimiento; se usa nota libre de hasta 200 caracteres con advertencia.
