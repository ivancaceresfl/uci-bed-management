# Evidencia de pruebas — Sprint 4A Backend

## Ejecución

- Comando (desde `backend`): `..\.venv\Scripts\python.exe -m pytest -q`
- Entorno: Python 3.14.7, Django 5.2.19, PostgreSQL.
- Resultado final: **692 passed, 0 failed**, en 49,93 s.

## Cobertura de criterios de aceptación

| Criterio de aceptación 4A | Pruebas existentes | Estado |
|---|---|---|
| Solo administrador, médico y enfermería egresan; la categoría es cerrada y el servidor registra la hora y usuario. | `test_discharge_endpoint_role_matrix_uses_role_not_staff_flags`; `test_discharge_api_requires_valid_category_active_assignment_and_single_use`; `test_discharge_preserves_assignment_and_updates_bed_and_histories` | Cubierto |
| Entrada, historial y cama se actualizan atómicamente; ante fallo se revierte todo. | `test_discharge_rolls_back_entry_bed_task_and_logs_when_transition_fails`; `test_events_are_not_dispatched_when_bed_transition_rolls_back` | Cubierto |
| Egresados dejan de ser pacientes activos para clínica, laboratorio y enfermería. | `test_egressed_patient_is_excluded_from_clinical_bed_profile`; `test_lab_tray_has_minimized_fields_and_server_priority_order`; `test_request_create_rejects_inactive_patient_and_overlong_notes`; `test_sampling_requires_active_patient_but_result_can_follow_patient_inactivation`; `test_egressed_patient_is_excluded_from_nursing_bed_and_checklist` | Cubierto |
| `?status=egresado` funciona para los tres roles de consulta, con salida de enfermería sin datos de asignación ni `discharged_by`. | `test_discharge_and_egresado_filter_use_role_specific_fields` | Cubierto |
| La guardia bloquea el cambio directo con paciente activo; permite la ocupación manual sin paciente; egreso usa la vía interna. | `test_direct_occupied_to_cleaning_is_blocked_for_active_patient`; `test_manual_occupied_to_cleaning_without_active_patient_remains_allowed`; `test_discharge_preserves_assignment_and_updates_bed_and_histories` | Cubierto |
| Tareas se crean al entrar a limpieza/mantenimiento y se cierran al salir, en la misma transacción. | `test_manual_occupied_bed_can_enter_cleaning_without_active_patient`; `test_cleaning_can_require_maintenance_then_finish_maintenance`; `test_closing_pending_task_sets_start_and_finish_to_closing_actor_and_time`; `test_events_are_not_dispatched_when_bed_transition_rolls_back` | Cubierto |
| Máximo una tarea abierta por cama/tipo y CHECKs de estado/fechas, tipo de motivo, origen del solicitante y orden temporal. | `test_only_one_open_task_per_bed_and_type_is_enforced_by_database`; `test_bed_task_database_checks_enforce_state_and_requester_source`; `test_bed_task_database_check_rejects_finish_before_start`; `test_discharge_database_check_requires_discharge_and_assignment_data` | Cubierto |
| `sync_bed_tasks` es manual e idempotente; tareas sincronizadas no tienen solicitante y se muestran como “Sistema”. | `test_sync_bed_tasks_is_idempotent_and_marks_system_requester`; `test_sync_bed_task_uses_system_label_in_pending_tray` | Cubierto |
| Bandeja filtrada por rol, privacidad y datos permitidos; solo administración consulta finalizadas y no opera tareas. | `test_task_tray_role_matrix_filters_task_types_and_staff_flags`; `test_finished_filter_is_forbidden_to_operational_roles`; `test_task_actions_and_read_only_finalized_filter`; `test_maintenance_note_limit_and_role_visibility` | Cubierto |
| Tareas pendientes muestran solicitante y en proceso iniciador; inicio/fin fijan actor/hora, y doble intento se rechaza. | `test_sync_bed_task_uses_system_label_in_pending_tray`; `test_task_actions_and_read_only_finalized_filter`; `test_closing_pending_task_sets_start_and_finish_to_closing_actor_and_time` | Cubierto |
| Eventos usan el emisor común, se difieren al commit, desaparecen al rollback y no incluyen datos personales. | `test_emit_event_dispatches_only_after_commit`; `test_emit_event_callback_is_discarded_on_rollback`; `test_events_are_dispatched_from_captured_on_commit_callbacks`; `test_events_are_not_dispatched_when_bed_transition_rolls_back`; `test_discharge_events_are_post_commit_and_exclude_personal_data` | Cubierto |
| Transiciones/acciones de tarea no admiten PUT, PATCH ni DELETE. | `test_task_endpoints_reject_put_patch_and_delete`; `test_generic_entry_put_patch_and_delete_are_rejected` | Cubierto |
| El administrador no puede cerrar tareas por `change-status`, incluso con flags elevados; el rol operativo correspondiente sí puede y las tareas se actualizan de forma coherente. | `test_only_operational_role_can_close_task_through_change_status` (tres transiciones) | Cubierto |
| El administrador no tiene transiciones para cerrar limpieza o mantenimiento. | `test_administrator_cannot_close_cleaning_or_maintenance_transitions` | Cubierto |
| `allowed_transitions` no ofrece `en_limpieza` para camas ocupadas con paciente activo, sí lo ofrece para ocupación manual a roles autorizados y no añade consultas por cama. | `test_active_patient_hides_cleaning_transition_without_per_bed_queries` (seis roles; una consulta de listado) | Cubierto |

## Casos ejecutados

Cada fila representa un escenario probado; los casos parametrizados se desglosan por rol/tipo/acción.
`HU-15` corresponde a egreso; `HU-18/19`, a tareas y bandejas.

| ID | Historia de usuario | Caso | Entrada | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|---|---|
| S4A-001 | HU-15 | Egreso como administrador | Rol administrador con flags staff/superuser; entrada asignada; categoría traslado | 200; estado egresado y cama en limpieza | 200 y cambios esperados | Pasó |
| S4A-002 | HU-15 | Egreso como médico | Rol médico con flags staff/superuser; entrada asignada; categoría traslado | 200; estado egresado y cama en limpieza | 200 y cambios esperados | Pasó |
| S4A-003 | HU-15 | Egreso como enfermería | Rol enfermería con flags staff/superuser; entrada asignada; categoría traslado | 200; estado egresado y cama en limpieza | 200 y cambios esperados | Pasó |
| S4A-004 | HU-15 | Egreso prohibido a laboratorio | Rol laboratorio con flags staff/superuser; entrada asignada | 403; sin cambios en entrada ni cama | 403; sin cambios | Pasó |
| S4A-005 | HU-15 | Egreso prohibido a limpieza | Rol limpieza con flags staff/superuser; entrada asignada | 403; sin cambios en entrada ni cama | 403; sin cambios | Pasó |
| S4A-006 | HU-15 | Egreso prohibido a mantenimiento | Rol mantenimiento con flags staff/superuser; entrada asignada | 403; sin cambios en entrada ni cama | 403; sin cambios | Pasó |
| S4A-007 | HU-15 | Categoría obligatoria | POST sin `discharge_reason` | 400; entrada y cama intactas | 400 | Pasó |
| S4A-008 | HU-15 | Categoría vacía | `discharge_reason: ""` | 400 | 400 | Pasó |
| S4A-009 | HU-15 | Categoría fuera del catálogo | `discharge_reason: "otro"` | 400 | 400 | Pasó |
| S4A-010 | HU-15 | Entrada en espera no egresable | Entrada `en_espera`; categoría válida | 400; no se registra egreso | 400; sin egreso | Pasó |
| S4A-011 | HU-15 | Asignación sin paciente activo | Entrada asignada a cama disponible; categoría alta | 400; no se cambia entrada ni cama | 400 | Pasó |
| S4A-012 | HU-15 | Segundo egreso | Repetir egreso para la misma entrada ya egresada | 400; un solo evento de egreso | 400; exactamente un evento | Pasó |
| S4A-013 | HU-15 | Rollback al fallar manejador de cama | Fallo inyectado durante egreso | Entrada, cama, logs y tareas revierten | Datos conservados; sin cambios parciales | Pasó |
| S4A-014 | HU-15 | Filtro de egresados para administrador | `GET ?status=egresado` | 200; campos completos | 200; incluye egreso y asignación | Pasó |
| S4A-015 | HU-15 | Filtro de egresados para médico | `GET ?status=egresado` | 200; campos completos | 200; incluye egreso y asignación | Pasó |
| S4A-016 | HU-15 | Filtro de egresados para enfermería | `GET ?status=egresado` | 200; categoría/fecha; sin usuario ni asignación | 200; campos privados ausentes | Pasó |
| S4A-017 | HU-15 | Exclusión en ficha clínica | Egresar paciente y consultar ficha por cama | 404; paciente no activo | 404 | Pasó |
| S4A-018 | HU-15 | Exclusión de bandeja laboratorio | Crear solicitud y egresar paciente; consultar bandeja | Solicitud del egresado no aparece | No aparece; orden/prioridad conservados | Pasó |
| S4A-019 | HU-15 | Exclusión en enfermería | Crear indicación, egresar y consultar ficha/checklist | Ficha 404; dosis del egresado ausentes | 404; dosis ausentes | Pasó |
| S4A-020 | HU-15 | Guardia en cambio directo | Cama ocupada con paciente activo; `ocupada -> en_limpieza` | 400; cama permanece ocupada | 400; cama y entrada intactas | Pasó |
| S4A-021 | HU-15 | Ocupación manual sin paciente | Cama ocupada manualmente; transición a limpieza | Transición permitida | Permitida | Pasó |
| S4A-022 | HU-15 | Registro de guardia y manejador | Inicialización de apps | Ambos hooks registrados | Ambos registrados | Pasó |
| S4A-023 | HU-15 | Beds sin manejador housekeeping | Desregistrar manejador; transición permitida | Cambio de cama funciona; no crea tarea | Cambio funciona; tarea ausente | Pasó |
| S4A-024 | HU-18/19 | Bandeja de administrador | GET bandeja con limpieza y mantenimiento | 200; ambos tipos | 200; ambos tipos | Pasó |
| S4A-025 | HU-18/19 | Bandeja de médico | GET bandeja | 403 | 403 | Pasó |
| S4A-026 | HU-18/19 | Bandeja de enfermería | GET bandeja | 403 | 403 | Pasó |
| S4A-027 | HU-18/19 | Bandeja de laboratorio | GET bandeja | 403 | 403 | Pasó |
| S4A-028 | HU-18/19 | Bandeja de limpieza | GET bandeja con dos tipos | 200; solo limpieza | 200; solo limpieza | Pasó |
| S4A-029 | HU-18/19 | Bandeja de mantenimiento | GET bandeja con dos tipos | 200; solo mantenimiento | 200; solo mantenimiento | Pasó |
| S4A-030 | HU-18/19 | Filas de bandeja sin datos del paciente | Respuesta de tareas abiertas | Sin campos personales ni datos clínicos | Campos personales ausentes | Pasó |
| S4A-031 | HU-18/19 | Filtro finalizadas operativo | `?status=finalizada` como mantenimiento | 403 | 403 | Pasó |
| S4A-032 | HU-18/19 | Filtro finalizadas administrador | `?status=finalizada` como administrador | 200; solo lectura | 200; consulta permitida | Pasó |
| S4A-033 | HU-18/19 | Iniciar limpieza como limpieza | Tarea pendiente; rol limpieza | 200; actor y hora de inicio guardados | 200; tarea en proceso | Pasó |
| S4A-034 | HU-18/19 | Iniciar limpieza como médico | Tarea pendiente; rol médico con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-035 | HU-18/19 | Iniciar limpieza como administrador | Tarea pendiente; rol administrador con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-036 | HU-18/19 | Iniciar limpieza como enfermería | Tarea pendiente; rol enfermería con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-037 | HU-18/19 | Iniciar limpieza como laboratorio | Tarea pendiente; rol laboratorio con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-038 | HU-18/19 | Iniciar limpieza como mantenimiento | Tarea pendiente; rol mantenimiento | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-039 | HU-18/19 | Finalizar limpieza como limpieza | Tarea en proceso; rol limpieza; `requires_maintenance=false` | 200; finalizada y cama disponible | 200; finalizada y cama disponible | Pasó |
| S4A-040 | HU-18/19 | Finalizar limpieza como médico | Tarea en proceso; rol médico con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-041 | HU-18/19 | Finalizar limpieza como administrador | Tarea en proceso; rol administrador con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-042 | HU-18/19 | Finalizar limpieza como enfermería | Tarea en proceso; rol enfermería con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-043 | HU-18/19 | Finalizar limpieza como laboratorio | Tarea en proceso; rol laboratorio con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-044 | HU-18/19 | Finalizar limpieza como mantenimiento | Tarea en proceso; rol mantenimiento | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-045 | HU-18/19 | Iniciar mantenimiento como mantenimiento | Tarea pendiente; rol mantenimiento | 200; actor y hora de inicio guardados | 200; tarea en proceso | Pasó |
| S4A-046 | HU-18/19 | Iniciar mantenimiento como administrador | Tarea pendiente; rol administrador con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-047 | HU-18/19 | Iniciar mantenimiento como médico | Tarea pendiente; rol médico con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-048 | HU-18/19 | Iniciar mantenimiento como enfermería | Tarea pendiente; rol enfermería con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-049 | HU-18/19 | Iniciar mantenimiento como laboratorio | Tarea pendiente; rol laboratorio con flags elevados | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-050 | HU-18/19 | Iniciar mantenimiento como limpieza | Tarea pendiente; rol limpieza | 403; sigue pendiente | 403; sigue pendiente | Pasó |
| S4A-051 | HU-18/19 | Finalizar mantenimiento como mantenimiento | Tarea en proceso; rol mantenimiento | 200; cama disponible | 200; cama disponible | Pasó |
| S4A-052 | HU-18/19 | Finalizar mantenimiento como administrador | Tarea en proceso; rol administrador con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-053 | HU-18/19 | Finalizar mantenimiento como médico | Tarea en proceso; rol médico con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-054 | HU-18/19 | Finalizar mantenimiento como enfermería | Tarea en proceso; rol enfermería con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-055 | HU-18/19 | Finalizar mantenimiento como laboratorio | Tarea en proceso; rol laboratorio con flags elevados | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-056 | HU-18/19 | Finalizar mantenimiento como limpieza | Tarea en proceso; rol limpieza | 403; sigue en proceso | 403; sigue en proceso | Pasó |
| S4A-057 | HU-18/19 | Limpieza que requiere mantenimiento | Finalizar tarea de limpieza con `true` | Limpieza finalizada; crea tarea mantenimiento | Flujo completo hasta cama disponible | Pasó |
| S4A-058 | HU-18/19 | Cierre de tarea aún pendiente | Transición directa de cama a disponible | Inicio y fin se fijan al actor/hora de cierre | Actor y marcas iguales a hora de cierre | Pasó |
| S4A-059 | HU-18/19 | Unicidad de tarea abierta | Insertar segunda tarea abierta del mismo tipo/cama | La base rechaza la fila | `IntegrityError` | Pasó |
| S4A-060 | HU-18/19 | CHECK de estado/fechas | Estado en proceso sin `started_at` | La base rechaza la fila | `IntegrityError` | Pasó |
| S4A-061 | HU-18/19 | CHECK de categoría limpieza | Tarea limpieza con motivo mantenimiento | La base rechaza la fila | `IntegrityError` | Pasó |
| S4A-062 | HU-18/19 | CHECK de solicitante sistema | Tarea de sistema con solicitante o tarea manual sin solicitante | La base rechaza la fila inválida | `IntegrityError` | Pasó |
| S4A-063 | HU-18/19 | CHECK de orden temporal | `finished_at` anterior a `started_at` | La base rechaza la actualización | `IntegrityError` | Pasó |
| S4A-064 | HU-18/19 | Comentario de mantenimiento en máximo | Comentario de 200 caracteres | Se almacena completo, sin truncar | Nota de 200 caracteres exacta | Pasó |
| S4A-065 | HU-18/19 | Comentario de mantenimiento excedido | Comentario de 201 caracteres | 400; cama no cambia | 400; estado intacto | Pasó |
| S4A-066 | HU-18/19 | Visibilidad de nota para mantenimiento | Tarea de mantenimiento con nota | Nota visible | Nota íntegra visible | Pasó |
| S4A-067 | HU-18/19 | Visibilidad de nota para administrador | Tarea de mantenimiento con nota | Nota visible | Nota íntegra visible | Pasó |
| S4A-068 | HU-18/19 | Nota de mantenimiento no visible a limpieza | GET bandeja rol limpieza | No recibe nota ni tarea de mantenimiento | Lista vacía; nota ausente | Pasó |
| S4A-069 | HU-18/19 | Sincronización idempotente | Ejecutar `sync_bed_tasks` dos veces | Crea tareas una vez; solicitante nulo | 2 creadas y luego 0 | Pasó |
| S4A-070 | HU-18/19 | Etiqueta de solicitante de sistema | Tarea sincronizada pendiente | Bandeja muestra “Sistema” | Se muestra “Sistema” | Pasó |
| S4A-071 | HU-18/19 | Emisor después del commit | Emitir evento bajo captura pytest-django | No se despacha antes; callback lo despacha al commit | Un callback; evento despachado al commit | Pasó |
| S4A-072 | HU-18/19 | Emisor ante rollback | Emitir dentro de transacción revertida | Callback descartado; no se despacha | Sin callback capturado ni evento | Pasó |
| S4A-073 | HU-15 / HU-18/19 | Payloads de eventos sin datos personales | Egreso con nombre/documento/motivo ficticios distintivos | Payloads no los contienen | Datos sensibles ausentes | Pasó |
| S4A-074 | HU-18/19 | Concurrencia cama-tarea | Iniciar tarea concurrentemente con cambio de estado de cama | Sin deadlock ni tarea parcialmente abierta | Cama y tarea terminan coherentes | Pasó |
| S4A-075 | HU-18/19 | PUT, PATCH y DELETE de bandeja/tarea/acción | Enviar los tres métodos a listado, detalle y acción | 405 en todos | 405 en todos | Pasó |
| S4A-076 | HU-18/19 | Administrador intenta cerrar tarea de limpieza | Admin con is_staff/is_superuser y tarea pendiente; limpieza a disponible | 403; cama y tarea sin cambios | 403; cama, tarea e historial intactos | Pasó |
| S4A-077 | HU-18/19 | Administrador intenta derivar limpieza a mantenimiento | Admin con flags elevados; tarea de limpieza pendiente | 403; no cierra ni crea tareas | 403; tarea e historial intactos | Pasó |
| S4A-078 | HU-18/19 | Administrador intenta cerrar mantenimiento | Admin con flags elevados; tarea de mantenimiento pendiente | 403; cama y tarea sin cambios | 403; cama, tarea e historial intactos | Pasó |
| S4A-079 | HU-18/19 | Roles operativos cierran tareas | Limpieza o mantenimiento ejecuta su transición asignada | 200; cama y tareas coherentes | 200; tarea anterior finalizada y tarea siguiente creada cuando aplica | Pasó |
| S4A-080 | HU-18/19 | Visibilidad de transición ocupada con paciente activo | Listado con cama activa y cama ocupada manual; seis roles | Una consulta; `en_limpieza` ausente en cama activa y disponible solo según matriz para la manual | Una consulta para todo el listado; resultados correctos para los seis roles | Pasó |
| S4A-081 | HU-18/19 | Transiciones de cierre del administrador | Evaluar `allowed_transitions` desde limpieza y mantenimiento | Sin transiciones de cierre | No ofrece ninguna salida de limpieza ni disponible desde mantenimiento | Pasó |

## Revisión de pruebas preexistentes modificadas

Los cambios revisados en `clinical`, `lab`, `waitlist` y `beds` no quitaron aserciones del
comportamiento original:

- `clinical/tests/test_api.py::test_order_can_be_suspended_after_patient_becomes_inactive`: sustituye
  el cambio directo de cama por `discharge_entry`; sigue verificando que se puede suspender la
  indicación luego de perder actividad.
- `clinical/tests/test_api.py::test_active_patient_is_latest_assignment_for_an_occupied_bed`: ahora
  egresa formalmente la primera asignación antes de volver a asignar la cama; conserva la comprobación
  de que la asignación más reciente es la que devuelve la ficha.
- `lab/tests/test_api.py::test_request_create_rejects_inactive_patient_and_overlong_notes`: usa egreso
  formal para comprobar rechazo de una solicitud al paciente inactivo; mantiene la prueba de notas
  sobrelímite.
- `lab/tests/test_api.py::test_lab_tray_has_minimized_fields_and_server_priority_order`: egresa la
  solicitud que debe excluirse; conserva prioridades, orden, campos reducidos y exclusión.
- `lab/tests/test_api.py::test_sampling_requires_active_patient_but_result_can_follow_patient_inactivation`:
  egresa formalmente antes de verificar que muestreo se rechaza y que un resultado ya muestreado sí se
  puede registrar.
- `waitlist/tests/test_api.py::test_nursing_responses_mask_document_and_omit_private_fields`: amplía
  los campos esperados con categoría/fecha de egreso; mantiene las aserciones de enmascaramiento y
  privacidad. Las pruebas nuevas de autorización y serialización son aditivas.
- `beds/tests/test_api.py` y `beds/tests/test_services.py`: el diff añade casos de guardia,
  integración, gravedad de ocupante y límite de comentario; no reemplaza ni debilita pruebas
  preexistentes. Se añadieron además comprobaciones de permisos de salida de tareas y de transiciones
  permitidas para camas con/sin paciente activo.
- `clinical/tests/test_api.py::test_active_patient_is_latest_assignment_for_an_occupied_bed`:
  mantiene la secuencia de egresar, liberar la cama y asignarla al siguiente paciente; el actor que
  libera la cama ahora es limpieza, que es el único rol autorizado para esa transición.

No se detectó una prueba preexistente debilitada que requiriera restauración.
