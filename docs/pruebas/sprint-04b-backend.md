# Evidencia de pruebas — Sprint 4B Backend (HU-20)

## Ejecuciones

- Primera ejecución solicitada: `..\.venv\Scripts\python.exe -m pytest -v`
- Entorno: Python 3.14.7, Django 5.2.19, PostgreSQL, capa Channels en memoria.
- Resultado inicial: **722 passed, 0 failed**, en 78,03 s; 2 advertencias deprecadas de Daphne/Python.
- Ejecución final tras ampliar cobertura: `..\.venv\Scripts\python.exe -m pytest -v`
- Resultado final: **765 passed, 1 failed, 0 skipped**, 766 casos recopilados, en 80,48 s; 2 advertencias deprecadas de Daphne/Python.
- Fallo conocido y no corregido por la restricción de no tocar producción: el registro del fallo de persistencia añade la operación (`persistence`) además del nombre del evento y el tipo de error. Véase el hallazgo al final.

## Matriz de criterios de aceptación

| Criterio 4B | Pruebas | Estado |
|---|---|---|
| API disponible a los seis roles; usuario inactivo y solicitud sin sesión rechazados. El ticket dura 30 s, se guarda como hash y solo se consume una vez, incluso ante conexiones simultáneas. | `test_all_roles_can_list_notifications_and_request_tickets`; `test_notification_endpoints_require_authentication`; `test_inactive_user_cannot_use_notification_api_or_ticket`; `test_ticket_record_contains_only_hash_user_expiry_and_used_at`; `test_ticket_is_stored_as_hash_and_consumed_once`; `test_ticket_cannot_be_consumed_after_expiration`; `test_two_simultaneous_websocket_connections_cannot_consume_same_ticket`; `test_websocket_rejects_missing_or_unknown_ticket`; `test_websocket_rejects_inactive_user_and_user_with_invalid_role` | Cubierto |
| Solo se aceptan conexiones con un `Origin` presente que coincida exactamente en esquema, host y puerto. | `test_websocket_accepts_only_exact_scheme_host_and_port`; `test_websocket_rejects_reused_ticket_and_invalid_origin` | Cubierto |
| El usuario se revalida cada cinco minutos y se desconecta si se inactiva o cambia de rol; conexión máxima 30 minutos y, por usuario, máximo tres conexiones con cierre de la más antigua al abrir la cuarta. | `test_websocket_revalidates_user_role`; `test_websocket_revalidates_inactive_user_and_closes_connection`; `test_websocket_closes_after_maximum_lifetime`; `test_fourth_websocket_closes_oldest_connection` | Cubierto en un proceso; parcial entre varios workers |
| Los mensajes se distribuyen en grupos separados por rol. Las notificaciones persistidas usan el destinatario y texto fijo acordados; las señales son efímeras, contienen solo tema y no generan registros propios. | `test_notification_contract_delivers_exact_text_only_to_expected_roles`; `test_role_group_delivery_matrix_isolated_for_all_six_roles`; `test_refresh_signal_contract_has_exact_topic_and_no_persisted_signal`; `test_task_event_only_sends_ephemeral_signal`; `test_housekeeping_task_change_never_creates_notification` | Cubierto |
| Persistencia y envío ocurren después del commit; rollback no produce filas ni mensajes. Fallos de handler, persistencia o Channels no revierten operaciones clínicas ni exponen payloads en logs. | `test_domain_notification_and_websocket_delivery_wait_for_commit_and_discard_rollback`; `test_domain_rollback_discards_notifications_and_websocket_messages`; `test_handler_failure_is_logged_without_stopping_dispatch`; `test_failed_core_handler_does_not_abort_clinical_order_and_logs_only_safe_fields`; `test_notification_persistence_failure_does_not_abort_clinical_operation`; `test_channel_layer_failure_does_not_abort_clinical_operation_or_log_payload` | Parcial: no propaga ni filtra payloads, pero el formato del log de notificaciones excede el requisito estricto |
| La API devuelve hasta 50 notificaciones del rol, contador de no leídas, acciones `read` y `read-all` idempotentes con conteos correctos; rechaza leer notificaciones de otro rol. Purga idempotente y retención de 30 días. | `test_list_returns_at_most_fifty_and_counts_unread_notifications`; `test_notification_list_has_role_scoped_read_status_and_unread_count`; `test_read_actions_are_idempotent_and_role_scoped`; `test_purge_notifications_retains_recent_rows_and_is_idempotent`; `test_notification_purge_is_idempotent_and_removes_expired_tickets` | Cubierto para operaciones secuenciales |
| Los siete eventos acordados tienen destinatarios, mensajes y destinos correctos; el payload serializado no contiene nombre, documento, motivo, resultado, notas ni indicaciones. Los productores emiten payloads mínimos y no importan `notifications`. | `test_notification_contract_delivers_exact_text_only_to_expected_roles` (8 variantes incluyendo solicitud urgente); `test_notification_producers_emit_safe_events_after_commit`; `test_apps_that_emit_events_do_not_import_notifications` | Cubierto |
| Las pantallas consultan la API tras eventos relevantes, conservan polling de respaldo y se recuperan sin recarga completa. | No corresponde a esta revisión backend; requiere pruebas frontend/manuales. | Sin cubrir aquí |

El límite de conexiones se guarda en memoria del proceso. Por tanto, las pruebas acreditan el máximo dentro de un worker, no un máximo global en un despliegue multiproceso.

## Casos ejecutados

| ID | Historia de usuario | Caso | Entrada | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|---|---|
| S4B-001 | HU-20 | Cama entra en limpieza | `bed.status_changed`, cama N-01, estado `en_limpieza` | Notificación fija a limpieza, ruta `/tasks` | Texto, destino y destinatario exactos | Pasó |
| S4B-002 | HU-20 | Cama entra en mantenimiento | `bed.status_changed`, cama N-01, estado `en_mantenimiento` | Notificación fija a mantenimiento, ruta `/tasks` | Texto, destino y destinatario exactos | Pasó |
| S4B-003 | HU-20 | Cama disponible | `bed.status_changed`, estado `disponible` | Una notificación por administrador, médico y enfermería; ruta `/beds` | Se crearon y enviaron las tres, con el mismo texto fijo | Pasó |
| S4B-004 | HU-20 | Solicitud de laboratorio rutinaria | Prioridad `rutina`, cama N-01 | Solo laboratorio, texto fijo, ruta `/lab` | Coincide con contrato | Pasó |
| S4B-005 | HU-20 | Solicitud de laboratorio urgente | Prioridad `urgente`, cama N-01 | Solo laboratorio; texto fijo indica urgencia | Coincide con contrato | Pasó |
| S4B-006 | HU-20 | Resultado cargado | `lab.result_recorded`, cama N-01 | Solo médico, ruta `/beds/{bed_id}/patient` | Coincide con contrato | Pasó |
| S4B-007 | HU-20 | Nueva indicación | `clinical.indication_created`, cama N-01 | Solo enfermería, ruta `/beds/{bed_id}/patient` | Coincide con contrato | Pasó |
| S4B-008 | HU-20 | Alta crítica en espera | Evento crítico sin cama | Médico y administrador reciben exactamente “Nuevo paciente crítico en lista de espera” en `/waitlist` | Dos registros sin cama y dos envíos exactos | Pasó |
| S4B-009 | HU-20 | Matriz de roles: administrador | Conexión en grupo de administrador | Recibe únicamente mensajes del grupo administrador | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-010 | HU-20 | Matriz de roles: médico | Conexión en grupo médico | Recibe únicamente mensajes del grupo médico | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-011 | HU-20 | Matriz de roles: enfermería | Conexión en grupo enfermería | Recibe únicamente mensajes del grupo enfermería | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-012 | HU-20 | Matriz de roles: laboratorio | Conexión en grupo laboratorio | Recibe únicamente mensajes del grupo laboratorio | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-013 | HU-20 | Matriz de roles: limpieza | Conexión en grupo limpieza | Recibe únicamente mensajes del grupo limpieza | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-014 | HU-20 | Matriz de roles: mantenimiento | Conexión en grupo mantenimiento | Recibe únicamente mensajes del grupo mantenimiento | No recibe mensajes dirigidos a otros grupos | Pasó |
| S4B-015 | HU-20 | Privacidad de avisos | Payload incluye campos señuelo de nombre, documento, motivo, resultado, notas e indicaciones | Ningún valor ni campo privado aparece en la serialización WebSocket completa | Valores y claves privadas ausentes | Pasó |
| S4B-016 | HU-20 | Señal `beds` | Cambio de cama a estado no notificable | Señal efímera solo con tema `beds` a los seis roles | Tema y roles exactos; sin persistencia | Pasó |
| S4B-017 | HU-20 | Señal `waitlist` | `waitlist.entry_changed` | Tema `waitlist` para administrador, médico y enfermería | Tema y roles exactos; sin notificación nueva | Pasó |
| S4B-018 | HU-20 | Señales al egresar | `patient.discharged` | Temas `waitlist` y `clinical` para roles clínicos | Ambos temas y destinatarios exactos | Pasó |
| S4B-019 | HU-20 | Señal `clinical` | Alta de indicación | Tema `clinical`; aviso persistido solo para enfermería | Señal correcta y un aviso de catálogo | Pasó |
| S4B-020 | HU-20 | Señal `tasks` | `housekeeping.task_changed` | Tema solo para limpieza, mantenimiento y administrador; sin aviso persistido propio | Tres señales, cero notificaciones | Pasó |
| S4B-021 | HU-20 | Señal `lab` | Nueva solicitud | Tema `lab` para laboratorio, médico y administrador | Tema y roles exactos | Pasó |
| S4B-022 | HU-20 | Señal `lab` de resultado | Resultado cargado | Tema `lab` para laboratorio, médico y administrador | Tema y roles exactos | Pasó |
| S4B-023 | HU-20 | Señal crítica de lista | Paciente crítico | Señal `waitlist` a roles clínicos y aviso persistido solo a médico/administrador | Coincide con ambos contratos | Pasó |
| S4B-024 | HU-20 | Commit | Registrar paciente crítico dentro de transacción | Ningún registro ni envío antes del commit; después, dos destinatarios | No había filas/envíos durante la transacción; ambos aparecieron al ejecutar callback | Pasó |
| S4B-025 | HU-20 | Rollback | Registrar paciente crítico y provocar rollback | No quedan entrada, notificaciones ni mensajes; callback descartado | Sin filas ni envíos; callback ausente | Pasó |
| S4B-026 | HU-20 | Falla de handler central | Crear indicación clínica con handler que lanza excepción con payload privado | Operación clínica conserva commit; se registra solo evento y tipo de error | La indicación quedó guardada; log seguro y continuación del despacho | Pasó |
| S4B-027 | HU-20 | Falla al persistir aviso | Forzar error al crear notificación durante alta de indicación | Operación clínica conserva commit; no se envía aviso; log sin payload | Operación conservada y aviso no enviado; el log añade `persistence` | Falló (hallazgo) |
| S4B-028 | HU-20 | Redis/Channels no disponible | `group_send` lanza `ConnectionError` durante operación clínica | Operación y persistencia no revierten; fallo no contiene payload | Operación y aviso conservados; no se propagó ni registró payload | Pasó |
| S4B-029 | HU-20 | Emisión de indicación | Crear orden clínica con campos señuelo | Evento post-commit contiene solo `bed_id` y `bed_code` | Payload mínimo exacto, observado tras callback | Pasó |
| S4B-030 | HU-20 | Emisión de solicitud | Crear solicitud urgente con notas señuelo | Evento post-commit contiene cama y prioridad, no notas | Payload mínimo exacto, observado tras callback | Pasó |
| S4B-031 | HU-20 | Emisión de resultado | Registrar resultado con texto señuelo | Evento post-commit contiene solo cama | Payload mínimo exacto, resultado ausente | Pasó |
| S4B-032 | HU-20 | Emisión de paciente crítico | Registrar entrada crítica con nombre/documento/motivo señuelo | Evento post-commit sin datos personales | Evento `waitlist.critical_registered` con payload vacío | Pasó |
| S4B-033 | HU-20 | Ticket de un solo uso | Consumir el mismo ticket dos veces | Primera conexión autorizada; segundo consumo rechazado | Un consumo exitoso y el siguiente rechazado | Pasó |
| S4B-034 | HU-20 | Ticket concurrente | Dos conexiones intentan consumir el mismo ticket a la vez | Exactamente una conexión autorizada | Una aceptada y otra rechazada | Pasó |
| S4B-035 | HU-20 | Ticket caducado/inexistente | Ticket vencido, ausente o aleatorio | Consumer rechaza conexión | Consumos rechazados; conexión no establecida | Pasó |
| S4B-036 | HU-20 | Hash y TTL | Solicitar ticket | Solo se almacena hash SHA-256; expiración a 30 s | Hash de 64 caracteres; token no aparece en registro; TTL verificado | Pasó |
| S4B-037 | HU-20 | Rol inválido/inactivo | Usuario inactivo o rol alterado a valor desconocido | Consumer rechaza la conexión | Rechazo en ambos casos | Pasó |
| S4B-038 | HU-20 | Origen autorizado | `Origin: http://localhost:5173` | Conexión aceptada | Aceptada | Pasó |
| S4B-039 | HU-20 | Origen sin esquema/host/puerto exactos | Variantes HTTPS, puerto, host o dominio distinto | Conexión rechazada | Todas las variantes no exactas rechazadas | Pasó |
| S4B-040 | HU-20 | Sin cabecera Origin | Ticket válido sin `Origin` | Conexión rechazada | Rechazada | Pasó |
| S4B-041 | HU-20 | Revalidación de rol | Cambiar rol después de conectar | Cerrar conexión en revalidación | Cerrada con código esperado | Pasó |
| S4B-042 | HU-20 | Revalidación de cuenta | Desactivar usuario después de conectar | Cerrar conexión en revalidación | Cerrada con código esperado | Pasó |
| S4B-043 | HU-20 | Vida máxima | Consumer con límite de 30 minutos | Cierre al alcanzar el límite | Temporizador y código de cierre probados con intervalo reducido | Pasó |
| S4B-044 | HU-20 | Cuarta conexión | Abrir cuatro sockets para el mismo usuario | Se cierra el socket más antiguo y quedan tres | Socket más antiguo cerrado; los otros tres se mantienen | Pasó |
| S4B-045 | HU-20 | API por los seis roles | GET notificaciones y POST ticket por cada rol | `200`/`201`; no hay `403` por rol | Los seis roles obtuvieron respuesta correcta | Pasó |
| S4B-046 | HU-20 | Sin autenticación | GET/POST en endpoints de notificación y ticket | `401` | `401` en rutas probadas | Pasó |
| S4B-047 | HU-20 | Usuario inactivo en API | JWT válido de usuario luego desactivado | `401` | `401` en listado y solicitud de ticket | Pasó |
| S4B-048 | HU-20 | Límite del listado | Crear 55 avisos sin leer | 50 resultados; contador refleja 55 no leídos | 50 resultados y contador 55 | Pasó |
| S4B-049 | HU-20 | Lectura por rol | Usuario intenta leer un aviso de otro rol | `404` o `403`, sin crear lectura | `404`; sin acceso cruzado | Pasó |
| S4B-050 | HU-20 | `read` idempotente | Repetir lectura del mismo aviso | Una sola fila de lectura | Una fila persistida | Pasó |
| S4B-051 | HU-20 | `read-all` idempotente | Marcar dos avisos y repetir | Conteos 1 y luego 0 en escenario secuencial | Conteos esperados | Pasó |
| S4B-052 | HU-20 | Purga y retención | Aviso de 31 días y otro de 29 días; ejecutar dos veces | El antiguo se elimina, el reciente permanece y segunda ejecución no repite borrados | Resultado idempotente y retención comprobada | Pasó |
| S4B-053 | HU-20 | CHECK de tipo de evento | Inserción SQL directa con tipo desconocido | Base de datos rechaza | `IntegrityError` | Pasó |
| S4B-054 | HU-20 | CHECK de rol | Inserción SQL directa con rol desconocido | Base de datos rechaza | `IntegrityError` | Pasó |
| S4B-055 | HU-20 | CHECK de mensaje no vacío | Inserción SQL directa con espacios | Base de datos rechaza | `IntegrityError` | Pasó |
| S4B-056 | HU-20 | Unicidad de lectura | Insertar dos lecturas del mismo usuario/aviso | Restricción única rechaza duplicado | `IntegrityError` | Pasó |
| S4B-057 | HU-20 | Métodos HTTP no permitidos | PUT, PATCH y DELETE en listado, ticket, lectura y read-all | `405` | `405` en todos los métodos/rutas probados | Pasó |
| S4B-058 | HU-20 | Registro del handler | Arranque de apps | Handler registrado exactamente una vez por `ready()` | Registro verificado | Pasó |
| S4B-059 | HU-20 | Desacoplamiento de emisores | AST de todas las apps clínica, lab y waitlist | No importan `apps.notifications` | Ninguna importación encontrada | Pasó |
| S4B-060 | HU-20 | Settings de pruebas | Comparar `settings_test` con settings base | Única diferencia: capa Channels en memoria | Solo cambia `CHANNEL_LAYERS` | Pasó |

## Pruebas preexistentes y fuerza conservada

- `backend/apps/core/tests/test_events.py`: `test_emit_event_dispatches_only_after_commit` y `test_emit_event_callback_is_discarded_on_rollback` permanecen sin cambios de lógica ni expectativas. Se añadió `test_handler_failure_is_logged_without_stopping_dispatch`.
- No hay cambios en pruebas de `clinical`, `lab` ni `waitlist` (`git diff` de esas carpetas vacío).
- En `backend/apps/notifications/tests/test_notifications.py` se quitó un decorador `django_db(transaction=True)` duplicado en `test_websocket_group_delivers_only_to_the_recipient_role`; la intención y aserciones se conservan.
- `backend/config/settings_test.py` importa la configuración común y solo reemplaza `CHANNEL_LAYERS` por `channels.layers.InMemoryChannelLayer`; se verifica campo por campo en `test_test_settings_only_override_the_channel_layer`.

## Hallazgos de producción (no corregidos)

### Bajo — El log del fallo incluye una tercera pieza

Reproducción: provocar una excepción al persistir una notificación mientras se crea una indicación clínica; ejecutar `test_notification_persistence_failure_does_not_abort_clinical_operation`. El cambio clínico sí se confirma y no se filtra el payload, pero el mensaje observado es `Notification event clinical.indication_created persistence failed: RuntimeError`, no solo evento y tipo de error. El formato se encuentra en `backend/apps/notifications/events.py`, función `_record_failure` (línea 27). No se modificó producción por la restricción de esta revisión.

### Pendiente de despliegue multiproceso — El contador de sockets es local al proceso

El máximo de tres se implementa en `ConnectionRegistry` en `backend/apps/notifications/consumers.py` (líneas 25–55). Reproducción: ejecutar dos workers ASGI y abrir tres conexiones del mismo usuario a cada worker; el registro local no comparte los seis sockets y ambos procesos aceptarán hasta tres. La limitación ya está anotada en `docs/seguridad-pendientes.md`; se requiere coordinación compartida antes de escalar.
