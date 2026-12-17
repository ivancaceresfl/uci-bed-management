# Arquitectura y reglas de negocio

## Arquitectura
Aplicación web desacoplada: SPA en React que consume una API REST (Django REST Framework) y recibe
notificaciones por WebSockets (Django Channels + Redis). Base de datos PostgreSQL. Autenticación con JWT.
Entorno local con Docker Compose para PostgreSQL y Redis.

## Roles (RBAC)
administrador, medico, enfermeria, laboratorio, limpieza, mantenimiento.
El rol de admisión está fuera de alcance; para HU-07 pueden registrar pacientes en espera el médico y
el administrador.

## Notificaciones y eventos en tiempo real (HU-20)

`apps/core/events.py` es el emisor único de eventos de dominio. Las apps de camas, lista de espera,
clínica, laboratorio y tareas emiten eventos sin importar `notifications`; la app de notificaciones
registra sus manejadores desde `NotificationsConfig.ready()`. Los manejadores se ejecutan después del
commit. Un fallo se registra únicamente con el nombre del evento, la etiqueta de operación (`handler`,
`persistence` o `channel`) y la clase del error; nunca se registra el mensaje de la excepción, el
contenido de la notificación, el payload, el código de cama ni datos del paciente. Los errores no se
propagan a la operación clínica.

Hay dos tipos de mensaje WebSocket:

1. **Notificación persistida:** evento relevante con texto fijo, guardado una vez por cada rol
   destinatario. Solo se envía al grupo del rol si se guardó correctamente.
2. **Señal efímera de actualización:** contiene únicamente un tema (`beds`, `waitlist`, `clinical`,
   `tasks` o `lab`), no contiene texto y no se persiste. El cliente vuelve a consultar la API REST.

| Evento | Notificación fija y ruta | Roles destinatarios |
|---|---|---|
| Cama entra a limpieza | Mensaje fijo con código de cama; `/tasks` | limpieza |
| Cama entra a mantenimiento | Mensaje fijo con código de cama; `/tasks` | mantenimiento |
| Cama queda disponible | Mensaje fijo con código de cama; `/beds` | administrador, médico, enfermería |
| Nueva solicitud de laboratorio | Mensaje fijo con código de cama e indicación de prioridad urgente cuando corresponda; `/lab` | laboratorio |
| Resultado de laboratorio cargado | Mensaje fijo con código de cama; `/beds/{bed_id}/patient` | médico |
| Nueva indicación médica | Mensaje fijo con código de cama; `/beds/{bed_id}/patient` | enfermería |
| Paciente crítico registrado en espera | `Nuevo paciente crítico en lista de espera`; `/waitlist` | médico, administrador |

Las señales efímeras se distribuyen por tema: `beds` a los seis roles; `waitlist` y `clinical` a
administrador, médico y enfermería; `tasks` a limpieza, mantenimiento y administrador; `lab` a
laboratorio, médico y administrador. `housekeeping.task_changed` solo provoca una señal `tasks`, no
una notificación persistida. El aviso de cama disponible cubre también la finalización de tareas.
Las plantillas viven en un solo lugar y no interpolan texto libre. Los eventos de ficha incluyen el
código de cama, nunca datos personales. Si la cama fue reutilizada antes de que el destinatario abra
la ruta de ficha, esta mostrará al paciente que ocupa la cama en ese momento; no se garantiza que sea
el paciente relacionado con el evento.

Los seis roles pueden acceder a la API de notificaciones y a la conexión autenticada; solo una sesión
ausente o un usuario inactivo es rechazado como no autenticado. La API devuelve como máximo las 50
notificaciones más recientes del usuario y rol, junto con lectura y contador de no leídas; permite
marcar una notificación o todas como leídas. La retención es de 30 días y el comando manual e
idempotente `purge_notifications` elimina las anteriores.

El endpoint autenticado de ticket crea un valor aleatorio de un solo uso, válido durante 30 segundos.
La base solo conserva su hash, usuario, caducidad y `used_at`; el consumo es una actualización atómica
que exige que aún no se haya usado y que no esté vencido. Se permiten hasta 10 emisiones por minuto y
usuario; al emitir se eliminan los tickets vencidos de ese usuario. El comando manual e idempotente
`purge_notifications` elimina notificaciones de más de 30 días y tickets vencidos hace más de un día.
El JWT no se envía en la URL. El WebSocket exige un origen presente que coincida exactamente
(scheme, host y puerto) con la lista de orígenes permitidos por entorno. Cada conexión vive como
máximo 30 minutos y cada cinco minutos revalida que la cuenta siga activa y conserve el mismo rol. Se
permiten hasta tres conexiones simultáneas por usuario; una cuarta cierra la más antigua. Los grupos
de Channels se separan por rol.

La persistencia de notificaciones y el envío de notificaciones/señales se programan después del
commit. Un rollback no deja registros ni mensajes; errores de persistencia o de Redis se registran y
se aíslan sin deshacer ni convertir en error una acción clínica. La notificación persistida solo se
envía si se guardó correctamente. Redis se configura por variables de entorno; las pruebas usan la
capa de Channels en memoria.

## Identificación de camas

El código se recorta en los extremos y se convierte a mayúsculas; el resultado debe cumplir
`^[A-Z0-9][A-Z0-9-]{0,19}$`. El servicio valida el formato al crear una cama y cuando se cambia su
código. Editar otros campos no valida ni bloquea códigos antiguos que no cumplan la regla. La
validación equivalente mediante `CHECK` en la base de datos queda pendiente de una migración futura.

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
| Crear y suspender indicaciones médicas / crear solicitudes | X | X | | | | |
| Consultar indicaciones médicas | X | X | X | | | |
| Consultar resultados de laboratorio | X | X | | | | |
| Consultar estado de solicitudes de pacientes activos | X | X | X | | | |
| Registrar signos vitales y administraciones | | | X | | | |
| Consultar signos vitales, administraciones y checklist | X | X | X | | | |
| Egresar paciente | X | X | X | | | |
| Bandeja, toma de muestras y carga de resultados | | | | X | | |
| Marcar resultado como visto | | X | | | | |
| Consultar bandeja de limpieza | X | | | | X | |
| Iniciar/finalizar tarea de limpieza | | | | | X | |
| Consultar bandeja de mantenimiento | X | | | | | X |
| Iniciar/finalizar tarea de mantenimiento | | | | | | X |
| Reportes e indicadores | X | | | | | |

Esta matriz es la propuesta inicial; se ajusta conforme avanzan los sprints y la valida el Product Owner.
Los permisos finos (por ejemplo, qué transición puede hacer cada rol) se definen en cada HU.

## Pacientes internados, indicaciones y laboratorio
Un paciente internado activo es una entrada de `waitlist` en estado `asignado`, cuya cama sigue
`ocupada` y que representa la asignación más reciente de esa cama. Esta definición se obtiene mediante
una única función o queryset compartido por los módulos clínico y laboratorio. La ficha por cama
responde `404` si no existe un paciente activo.

Las indicaciones médicas se crean y suspenden explícitamente por administrador o médico; administrador,
médico y enfermería pueden consultarlas. Una indicación activa no puede repetir el mismo fármaco y vía
para el mismo paciente. El fármaco se normaliza para comparar recortando extremos, colapsando espacios
y convirtiendo a minúsculas; el valor de presentación conserva su escritura y espacios normalizados.
La vía es una lista fija y se compara sin distinguir mayúsculas ni espacios: oral, intravenosa,
intramuscular, subcutanea, sublingual, inhalatoria, enteral, topica y rectal. Fármaco: máximo 120
caracteres; dosis: 100; frecuencia: entero de 1 a 24 horas; motivo de suspensión: 200. Las
restricciones se validan en modelo y servicio, además del serializer.

Administrador y médico pueden crear solicitudes de laboratorio. Enfermería consulta el estado de
solicitudes de todos los pacientes activos, sin recibir texto de resultados. La solicitud usa exámenes
de una lista fija, prioridad `rutina` o `urgente` y notas de hasta 200 caracteres.

La bandeja `/api/lab/tray/` es exclusiva del rol laboratorio, incluye solicitudes de pacientes activos
y se ordena por urgencia y luego antigüedad. Presenta nombre, edad, código de cama, examen, prioridad y
notas; nunca documento ni motivo de ingreso. Solo laboratorio puede tomar muestras y cargar resultados;
administrador recibe `403` en ambas acciones aunque sea superusuario. No se puede tomar una muestra
cuando el paciente ya no está activo; sí se puede cargar el resultado de una muestra previamente tomada.
Las transiciones se bloquean y ejecutan transaccionalmente. Un resultado es obligatorio, recortado y de
hasta 2000 caracteres; una vez cargado no se edita. La cancelación de solicitudes pendientes corresponde
a administrador o médico y requiere motivo de hasta 200 caracteres.

La respuesta exitosa de `POST /api/lab/requests/{id}/result/` incluye `result_text` como confirmación
únicamente para el rol laboratorio que acaba de registrarlo. Laboratorio no puede consultar después el
resultado por bandeja, listado ni detalle. Enfermería nunca recibe `result_text`.

El campo `notes` de la solicitud, limitado a 200 caracteres, se muestra en la bandeja porque laboratorio
necesita indicaciones operativas para tomar la muestra. Es texto libre y no se sanea automáticamente;
el formulario del frontend debe mostrar una advertencia visible para no incluir nombres, documentos ni
notas clínicas.

El médico puede marcar un resultado como visto. `result_seen_at` es único por resultado: el primer médico
que lo marca elimina el indicador `has_new_result` para todos los usuarios que consultan ese registro.
Los listados de resultados de administrador y médico indican `has_new_result`.
Los eventos de laboratorio registran usuario, fecha y acción, pero nunca copian el texto del resultado
ni las notas clínicas.

## Enfermería: signos vitales y administración de medicamentos

La app `nursing` registra signos vitales y administraciones para pacientes internados activos. Solo
enfermería puede registrar; enfermería, médico y administrador pueden consultar. La autorización se
decide por `role`, nunca por `is_staff` ni `is_superuser`. Se reutiliza la definición compartida de
paciente activo de `waitlist`; una cama sin paciente activo responde `404` en la ficha de enfermería.

Los signos vitales son registros inmutables sin texto libre. Sistólica: 50–260; diastólica: 30–160 y
menor que la sistólica; frecuencia cardíaca: 20–250; frecuencia respiratoria: 4–80; saturación: 50–100;
temperatura: 30,0–43,0 °C. Son rangos de plausibilidad, no umbrales clínicos. Se validan en el servicio
y con restricciones `CHECK`; la hora la fija el servidor y el registro más reciente es el vigente.

Las dosis se calculan, no se almacenan, como `start_at + k * frequency_hours`, con `k` entero no
negativo. Una sola función `scheduled_doses(orden, inicio_ventana, fin_ventana)` obtiene el rango de
dosis por división entera, sin iterar desde el inicio de la indicación. Checklist y validación de
`scheduled_for` comparten esa función. Los instantes se comparan en UTC con precisión de segundos; el
checklist devuelve exactamente `scheduled_for` para evitar diferencias al registrar.

La administración es inmutable y única por indicación y `scheduled_for`. Solo se registra para una
indicación activa y un paciente activo, entre 60 minutos antes y 24 horas después de la dosis. La
omisión requiere `omit_reason` de hasta 200 caracteres; una administración tiene `omit_reason` vacío.
La base de datos refuerza la unicidad y la correspondencia del motivo con el estado. Las acciones usan
bloqueos y transacciones; un segundo registro concurrente de la misma dosis responde `400`, sin cambios
parciales.

Los estados de dosis son: `pendiente`, `atrasada`, `vencida`, `administrada a tiempo`,
`administrada con retraso` y `omitida`. Sin registro, queda pendiente hasta 30 minutos después de la
hora programada; luego atrasada hasta 24 horas; después vencida y ya no se registra. Una dosis registrada
es a tiempo si se registra antes o hasta 30 minutos después, con retraso si excede esos 30 minutos, u
omitida. La hora se fija en `recorded_at` al registrar y se presenta como hora de registro; por
limitación del modelo, esa hora se toma como hora de administración.

El checklist muestra el turno actual y un bloque de dosis atrasadas de turnos anteriores dentro de las
24 horas. Cada fila incluye el identificador (`bed_id`) y el código de la cama del paciente internado
activo, además de los datos de dosis permitidos; ambos identifican la misma cama y se obtienen de la
asignación activa ya cargada, sin consultas adicionales por fila. No se incluyen documento ni motivo de
ingreso. Los turnos usan `ZoneInfo("America/La_Paz")`: mañana 06:00–14:00, tarde 14:00–22:00 y noche
22:00–06:00 (cruza la medianoche). La configuración global permanece `TIME_ZONE = "UTC"` y `USE_TZ =
True`; la conversión local se realiza explícitamente. Las dosis vencidas no se muestran en el checklist,
pero permanecen en el historial para reportes futuros.

Una indicación suspendida deja de generar dosis desde la fecha de su evento `MedicationOrderLog` de
suspensión. No se agregan columnas a `clinical`. Para las dosis programadas antes de suspender, el
checklist muestra únicamente las que ya tienen registro; las administraciones existentes se conservan
y aparecen en la ficha.

## Estados de la cama y transiciones permitidas
Estados: `ocupada`, `en_limpieza`, `en_mantenimiento`, `disponible`, `reservada`.

| Desde | Hacia | Roles permitidos |
|-------|-------|------------------|
| disponible | reservada, ocupada | administrador, médico |
| disponible | en_mantenimiento | administrador, enfermería, mantenimiento |
| reservada | ocupada, disponible | administrador, médico |
| ocupada | en_limpieza | administrador, médico, enfermería; no disponible si hay paciente activo |
| en_limpieza | disponible, en_mantenimiento | limpieza |
| en_mantenimiento | disponible | mantenimiento |

Toda transición registra: cama, estado anterior, estado nuevo, usuario responsable y marca de tiempo.
Para asignar un paciente desde la lista de espera, la cama debe estar activa y en estado `disponible`;
las camas reservadas no se asignan mediante este flujo.

El servicio central de transición es el único punto que crea o cierra tareas operativas. La entrada a
`en_limpieza` crea una tarea de limpieza; la entrada a `en_mantenimiento` crea una tarea de
mantenimiento; salir de esos estados finaliza la tarea abierta correspondiente. Estas escrituras se
hacen en la misma transacción que el cambio de estado. El manejador de tareas se registra desde
`HousekeepingConfig.ready()` y es opcional para que beds pueda funcionar sin housekeeping. Los eventos
se envían por un único emisor después del commit mediante `transaction.on_commit`; 4A no implementa
WebSockets ni Channels.

Un cambio `ocupada -> en_limpieza` por el endpoint `change-status` se rechaza con `400` si hay un
paciente internado activo. La guardia se registra desde `WaitlistConfig.ready()` y solo afecta ese
endpoint. El egreso formal llama una vía interna del servicio central que omite la guardia; la
ocupación manual sin paciente activo todavía puede pasar a limpieza. `allowed_transitions` usa la misma
definición de paciente activo, anotada en bloque en el queryset de camas: no ofrece `en_limpieza` para
una cama ocupada con paciente activo y no añade consultas por cada cama.

El orden global de bloqueo es: entrada de lista de espera, cama y tarea. Las acciones de inicio y fin
de tarea conocen primero la cama de la tarea, luego bloquean cama y tarea y revalidan el estado; no
bloquean una entrada de paciente. El egreso y la asignación bloquean entrada antes que cama. Las
operaciones compuestas son atómicas y un segundo intento se rechaza sin dejar datos parciales.

## Egreso de pacientes y tareas operativas

El egreso es una acción explícita sobre una entrada asignada mediante
`POST /api/waitlist/{id}/discharge/`. Solo administrador, médico y enfermería pueden ejecutarla.
Requiere la categoría `alta`, `traslado` o `fallecimiento`; no acepta texto libre. En una transacción,
bloquea entrada y cama en ese orden, fija `discharged_at` y `discharged_by` en el servidor, cambia la
entrada a `egresado`, escribe el evento del historial y cambia la cama de ocupada a `en_limpieza`
mediante el servicio central. La entrada egresada conserva `assigned_bed`, `assigned_by` y
`assigned_at` como trazabilidad de la última asignación.

La consulta única `active_inpatient_entries()` reconoce solo entradas `asignado` cuya cama está
ocupada y cuya asignación es la más reciente. Por ello una entrada egresada deja de ser activa para
clínica, laboratorio y enfermería; no se cancelan automáticamente sus indicaciones ni solicitudes
pendientes. La lista acepta `?status=egresado` para administrador, médico y enfermería. Enfermería
recibe estado, categoría y fecha de egreso, sin `discharged_by` ni campos de asignación; administrador
y médico reciben los campos completos. Los permisos dependen de `role`, no de `is_staff` ni de
`is_superuser`.

`apps/housekeeping` registra tareas inmutables de cama, tipo `limpieza` o `mantenimiento` y estado
`pendiente`, `en_proceso` o `finalizada`. Hay como máximo una tarea abierta por cama y tipo,
garantizado por una restricción única condicional en base de datos. `requested_by` es quien provocó
la entrada al estado y solo puede ser nulo en tareas creadas por `sync_bed_tasks`. El comando es
manual e idempotente y crea pendientes para camas que ya estén en limpieza o mantenimiento.

Las tareas de limpieza guardan la categoría resumida `egreso` u `otro`; alta, traslado o fallecimiento
se mantienen solo en la entrada egresada y su historial. Transiciones manuales y tareas de
sincronización usan `otro`. La bandeja de limpieza no muestra notas de mantenimiento ni datos del
paciente. Las tareas de mantenimiento guardan en `reason` una nota libre de hasta 200 caracteres,
tomada del comentario de transición; mantenimiento y administrador pueden verla y limpieza no. Si no
hay nota, se presenta “Sin descripción”. La interfaz advierte no incluir nombres ni documentos.

La bandeja muestra por defecto tareas pendientes y en proceso, de la más antigua primero. Limpieza
solo ve tareas de limpieza, mantenimiento solo las de mantenimiento y administrador ambas; solo
administrador puede consultar `?status=finalizada` y solo consulta las tareas: no puede iniciarlas,
finalizarlas ni cerrar indirectamente una tarea con `change-status`. Las transiciones de salida de
limpieza y mantenimiento corresponden exclusivamente al rol operativo respectivo. Las tareas pendientes
muestran quién las solicitó (o “Sistema” si se generaron por sincronización); las que están en proceso
muestran quién las inició. Solo limpieza inicia/finaliza limpieza y solo mantenimiento inicia/finaliza
mantenimiento. Iniciar fija actor y hora del servidor. Al finalizar una tarea pendiente directamente
desde un cambio de cama, el manejador completa `started_by` y `started_at` con el usuario y hora del
cierre. Finalizar limpieza deja la cama disponible o, con `requires_maintenance=true`, la pasa a
mantenimiento y crea la tarea siguiente; finalizar mantenimiento deja la cama disponible. Cambios de
cama y tareas se realizan en una transacción con orden de bloqueos entrada, cama, tarea.

Al no existir una vía de forzado administrativo para cerrar tareas, una tarea operativa atascada puede
requerir intervención del rol de limpieza o mantenimiento correspondiente. Una futura excepción de
emergencia deberá exigir motivo, quedar auditada y limitarse a un permiso explícito; no se concede por
`is_staff` ni `is_superuser`.

## Lista de espera y priorización
La app `waitlist` gestiona entradas con los estados `en_espera`, `asignado`, `cancelado` y `egresado`. La hora de
ingreso es `created_at` de la entrada. El evento de historial `alta` identifica el registro de la entrada
en la lista; no debe confundirse con la categoría de egreso `alta`, que indica que el paciente es dado
de alta. El registro, cambio explícito de gravedad, asignación y cancelación
corresponden a administrador y médico; la consulta de la lista corresponde a administrador, médico y
enfermería. El historial de eventos solo puede consultarlo administrador. Los permisos se validan en
backend con el rol del usuario; `is_staff` y `is_superuser` no conceden permisos funcionales.

La gravedad es `critico`, `urgente` o `estable`. El servidor ordena por gravedad (crítico antes que
urgente antes que estable) y, dentro de la misma gravedad, por mayor tiempo de espera. Solo la primera
entrada en espera del orden calculado lleva `suggested: true`; es una sugerencia de apoyo, no vinculante.
La gravedad solo se cambia mediante su acción específica. El listado devuelve por defecto entradas en
espera y acepta el filtro `status` para `en_espera`, `asignado`, `cancelado` o `egresado`.

El documento se normaliza recortando extremos, colapsando espacios consecutivos y convirtiendo a
mayúsculas. Solo debe ser único entre entradas `en_espera`, con validación en el servicio y una
restricción única parcial en la base de datos. Una entrada cancelada no reserva su documento.

Las respuestas completas de lista, detalle y acciones corresponden a administrador y médico. Enfermería
recibe identificador, nombre, edad, motivo, gravedad, estado, categoría y fecha de egreso cuando
corresponda, sugerencia, tiempo de espera en segundos y posición de cola; el documento se enmascara
mostrando solo sus últimos tres caracteres (si tiene tres o menos, se enmascara completo). La respuesta
de enfermería no incluye motivo de cancelación, `discharged_by` ni campos de asignación.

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
