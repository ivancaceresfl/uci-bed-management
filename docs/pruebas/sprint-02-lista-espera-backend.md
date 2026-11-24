# Evidencia de pruebas backend — HU-07 a HU-10

## Ejecución

- Comando: `python -m pytest -v`, usando `backend\.venv\Scripts\python.exe`, desde `backend`.
- Línea base antes de ampliar pruebas: 329 aprobadas en 9,04 s.
- Resultado final tras correcciones de minimización por rol y cancelación: 375 aprobados, 0 fallidos y 0 `XFAIL`, en 12,43 s.
- Los casos usan entradas y personas ficticias. La prueba del comando de ejemplo invoca `load_example_waitlist` solo dentro de la base aislada de pytest; el comando no se ejecutó sobre la base de desarrollo.

## Matriz de criterios de aceptación

| Criterio (backlog y `sprint-02.md`) | Pruebas | Estado |
|---|---|---|
| HU-07: administrador y médico registran; los demás roles reciben 403. El permiso depende de `role`, no de `is_staff` ni `is_superuser`. | `test_complete_write_action_role_matrix[role-create]`; `test_admin_and_doctor_can_register_with_normalized_document`; `test_only_admin_and_doctor_can_create_or_mutate` | Cubierto |
| HU-07: registro de nombre, documento, edad, motivo y gravedad; se normaliza el documento recortando, colapsando espacios y convirtiendo a mayúsculas. | `test_admin_and_doctor_can_register_with_normalized_document`; `test_document_number_normalization_collapses_spaces_and_uppercases`; `test_waitlist_entry_normalizes_document_and_name` | Cubierto |
| HU-07: documento único entre entradas `en_espera`; una entrada cancelada o asignada permite reutilizarlo. | `test_document_is_unique_only_while_entry_is_waiting`; `test_duplicate_waiting_document_returns_400_but_cancelled_document_can_recur`; `test_document_can_be_reused_after_assignment` | Cubierto |
| HU-07: alta registrada en historial con usuario, fecha y detalle. | `test_admin_and_doctor_can_register_with_normalized_document`; `test_registration_normalizes_document_and_records_creation` | Cubierto |
| HU-08: administrador y médico cambian gravedad con acción explícita; otros roles reciben 403. | `test_complete_write_action_role_matrix[role-change-severity]`; `test_service_permissions_use_role_not_staff_flags` | Cubierto |
| HU-08: gravedad no editable mediante PUT/PATCH genérico; solo se puede cambiar si está en espera. | `test_generic_entry_put_patch_and_delete_are_rejected`; `test_non_waiting_entries_reject_all_state_mutations[estado-acción]` | Cubierto |
| HU-08: el cambio de gravedad conserva evento, usuario, fecha y detalle. | `test_severity_cancel_and_assignment_actions_validate_and_log`; `test_severity_change_is_explicit_and_logged` | Cubierto |
| HU-09: administrador, médico y enfermería ven la lista; otros roles reciben 403 y los indicadores de superusuario/staff no alteran el acceso. | `test_list_role_matrix_and_staff_flags_do_not_grant_access`; `test_waitlist_endpoints_require_authentication` | Cubierto |
| HU-09: por defecto solo se listan entradas `en_espera`; los tres estados se pueden filtrar desde cada rol lector. | `test_default_list_orders_pending_entries_and_marks_only_first_suggested`; `test_status_filter_accepts_all_statuses_for_every_reader_role` | Cubierto |
| HU-09: orden por gravedad y luego mayor espera; solo la primera de la lista queda sugerida. | `test_waitlist_order_uses_severity_then_oldest_first`; `test_default_list_orders_pending_entries_and_marks_only_first_suggested`; `test_non_first_entry_is_not_suggested_in_create_response`; `test_non_first_entry_is_not_suggested_in_detail_response`; `test_status_filter_accepts_all_statuses_for_every_reader_role` | Cubierto: alta y detalle obtienen la primera entrada desde `ordered_waitlist`; la lista conserva el rango anotado y no añade consultas por entrada. |
| HU-10: administrador y médico asignan; roles restantes reciben 403. | `test_complete_write_action_role_matrix[role-assign]`; `test_only_admin_and_doctor_can_create_or_mutate` | Cubierto |
| HU-10: asignación solo para entrada en espera y cama activa disponible; entrada terminal, reservada, ocupada, en limpieza, en mantenimiento o inactiva responde 400 sin cambios. | `test_non_waiting_entries_reject_all_state_mutations[status-operation]`; `test_assignment_api_rejects_every_non_assignable_bed[bed_status-is_active]`; `test_assignment_rejects_bed_not_active_and_available` | Cubierto |
| HU-10: cama y entrada cambian en una sola transacción; repetir la asignación o intentar usar la misma cama no deja registros parciales. | `test_assignment_updates_entry_bed_and_both_histories`; `test_assignment_rolls_back_bed_transition_if_later_step_fails`; `test_second_assignment_to_same_bed_is_rejected_without_partial_changes`; `test_concurrent_assignments_to_one_bed_leave_only_one_entry_assigned`; `test_severity_cancel_and_assignment_actions_validate_and_log` | Cubierto; incluye competición concurrente ejecutada contra PostgreSQL. |
| HU-10: transición a `ocupada` incluida en el historial de camas con estado previo/nuevo, actor, fecha y comentario. | `test_severity_cancel_and_assignment_actions_validate_and_log`; `test_status_change_records_actor_time_and_comment` | Cubierto |
| Transversal: cancelar requiere motivo, conserva la entrada y registra evento; solo administrador y médico pueden hacerlo. | `test_complete_write_action_role_matrix[role-cancel]`; `test_cancel_requires_reason_and_keeps_entry`; `test_severity_cancel_and_assignment_actions_validate_and_log` | Cubierto |
| Transversal: historial de lista solo para administrador; lectura permitida, edición/borrado bloqueados; roles y flags privilegiados no amplían acceso. | `test_only_administrator_can_read_history_and_api_is_read_only`; `test_waitlist_endpoints_require_authentication` | Cubierto |
| Transversal: `occupant_severity` solo a administrador, médico y enfermería, solo en camas ocupadas, desde asignación más reciente y sin información personal. | `test_bed_board_exposes_only_latest_occupant_severity_to_allowed_roles` | Cubierto |
| Privacidad: enfermería recibe campos reducidos, documento enmascarado y ningún dato de asignación o cancelación; administrador y médico mantienen la respuesta completa. | `test_nursing_responses_mask_document_and_omit_private_fields`; `test_nursing_document_mask_hides_short_document_entirely`; `test_admin_and_doctor_receive_full_data_in_read_and_action_responses` | Cubierto |
| Cancelación: motivo obligatorio, recortado y limitado a 200 caracteres; un motivo vacío o largo se rechaza sin transición. | `test_cancel_reason_is_trimmed_and_limited_to_200_characters`; `test_cancel_requires_reason_and_keeps_entry` | Cubierto |
| Privacidad: representaciones textuales de entrada e historial no contienen datos personales. | `test_entry_and_log_string_representations_do_not_include_personal_data` | Cubierto |
| Sprint 2: ejemplos ficticios e idempotencia del comando de carga. | `test_load_example_waitlist_is_idempotent` | Cubierto |
| Sprint 2: pills, tiempos de espera, formularios, KPI y consulta periódica en la interfaz. | No corresponde a pruebas pytest-django; el alcance de esta revisión excluye frontend. | Parcial / fuera del alcance backend |

## Casos de prueba ejecutados

| ID | Historia de usuario | Caso | Entrada | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|---|---|
| WL-01 | HU-07 | `test_complete_write_action_role_matrix` — alta | Cada rol de `UserRole`, con `is_staff=True` e `is_superuser=True` | Admin/médico 201; resto 403 | Respuestas coinciden por rol | PASÓ |
| WL-02 | HU-09 | `test_list_role_matrix_and_staff_flags_do_not_grant_access` | Cada rol de `UserRole`, con flags privilegiados | Admin/médico/enfermería 200; resto 403 | Respuestas coinciden por rol | PASÓ |
| WL-03 | HU-08 | `test_complete_write_action_role_matrix` — cambio de gravedad | Cada rol; entrada ficticia en espera | Admin/médico 200; resto 403 | Respuestas coinciden por rol | PASÓ |
| WL-04 | HU-10 | `test_complete_write_action_role_matrix` — asignación | Cada rol; entrada en espera y cama disponible | Admin/médico 200; resto 403 | Respuestas coinciden por rol | PASÓ |
| WL-05 | HU-07/08 | `test_complete_write_action_role_matrix` — cancelación | Cada rol; motivo ficticio | Admin/médico 200; resto 403 | Respuestas coinciden por rol | PASÓ |
| WL-06 | HU-09 | `test_status_filter_accepts_all_statuses_for_every_reader_role` | Tres roles lectores y cada valor de `status` | 200 con el subconjunto filtrado; filtro inválido 400 | Coincide; parámetro cubre los tres roles lectores | PASÓ |
| WL-07 | HU-07/09 | `test_admin_and_doctor_can_register_with_normalized_document` | Documento `"  ab   123 "` y campos ficticios válidos | 201, documento `AB 123`, datos y log persistidos | 201; normalización y alta comprobadas | PASÓ |
| WL-08 | HU-07 | `test_document_is_unique_only_while_entry_is_waiting` y `test_document_can_be_reused_after_assignment` | Documento duplicado en espera; después entrada terminal asignada/cancelada | Primer duplicado rechazado; reingreso permitido | Restricción y flujos API verificados | PASÓ |
| WL-09 | HU-08 | `test_generic_entry_put_patch_and_delete_are_rejected` | PUT, PATCH y DELETE sobre entrada | 405 y gravedad sin cambios | 405; estado preservado | PASÓ |
| WL-10 | HU-09 | `test_default_list_orders_pending_entries_and_marks_only_first_suggested` | Crítico, urgente y estable con tiempos distintos, más entradas terminales | Lista solo en espera; gravedad/antigüedad; una sugerencia | Orden e indicador correctos en lista | PASÓ |
| WL-11 | HU-08/10 | `test_non_waiting_entries_reject_all_state_mutations` | Entradas asignadas/canceladas; cambiar gravedad, asignar y cancelar | Cada acción 400 | Todas las combinaciones responden 400 | PASÓ |
| WL-12 | HU-10 | `test_assignment_api_rejects_every_non_assignable_bed` | Reservada, ocupada, limpieza, mantenimiento e inactiva | 400, sin alterar entrada, cama ni logs | Cinco estados rechazados sin cambios | PASÓ |
| WL-13 | HU-10 | `test_assignment_rolls_back_bed_transition_if_later_step_fails` | Error forzado tras transición de cama | Rollback total, sin logs parciales | Cama y entrada volvieron al estado original | PASÓ |
| WL-14 | HU-10 | `test_second_assignment_to_same_bed_is_rejected_without_partial_changes` | Dos entradas consecutivas intentan la misma cama | Segunda 400; no asignación parcial | Segunda operación rechazada; registros coherentes | PASÓ |
| WL-15 | HU-10 | `test_concurrent_assignments_to_one_bed_leave_only_one_entry_assigned` | Dos transacciones concurrentes asignan entradas distintas a la misma cama | Una asignación exitosa; otra rechazada; sin logs parciales | Una entrada asignada, una pendiente y un único cambio de cama | PASÓ |
| WL-16 | HU-10 | `test_severity_cancel_and_assignment_actions_validate_and_log` | Asignación disponible y consulta historial de cama | Cama ocupada con log desde disponible, actor, fecha y comentario | Respuesta, log y endpoint de historial verificados | PASÓ |
| WL-17 | HU-10 | `test_bed_board_exposes_only_latest_occupant_severity_to_allowed_roles` | Dos asignaciones históricas con distinta gravedad; seis roles | Última gravedad solo para admin/médico/enfermería y cama ocupada; sin PII | Respuesta coincide en los seis roles; cama libre no expone gravedad | PASÓ |
| WL-18 | Transversal | `test_only_administrator_can_read_history_and_api_is_read_only` | GET/PUT/PATCH/DELETE del historial bajo cada rol | GET 200 solo admin; escrituras 405 | Matriz y métodos coinciden | PASÓ |
| WL-19 | Transversal | `test_waitlist_endpoints_require_authentication` | Sin sesión en lista, alta y acciones | 401 | Todos los endpoints probados respondieron 401 | PASÓ |
| WL-20 | HU-09 | `test_non_first_entry_is_not_suggested_in_create_response` | Alta de entrada estable con otra crítica en espera | `suggested: false` | La API devuelve `false` | PASÓ |
| WL-21 | HU-09 | `test_non_first_entry_is_not_suggested_in_detail_response` | GET de una entrada no prioritaria | `suggested: false` | La API devuelve `false` | PASÓ |
| WL-22 | Sprint 2 | `test_load_example_waitlist_is_idempotent` | Ejecutar dos veces el comando en la DB de pytest con un admin | Primera ejecución crea 3; segunda 0; sin duplicados ni logs nuevos | Recuentos 3/3 estables en la segunda ejecución | PASÓ |
| WL-23 | HU-09 | `test_nursing_responses_mask_document_and_omit_private_fields` | Enfermería consulta entradas en espera, asignadas y canceladas en lista/detalle y prueba acciones | Documento enmascarado; omisión de asignación y cancelación; mutaciones siguen 403 | Campos de lista/detalle verificados; acciones no autorizadas responden 403 sin datos | PASÓ |
| WL-24 | HU-07/08/10 | `test_admin_and_doctor_receive_full_data_in_read_and_action_responses` | Admin y médico consultan y ejecutan cambio, asignación y cancelación | Datos completos en lectura y respuestas de acciones | Campos completos y datos originales presentes | PASÓ |
| WL-25 | HU-09 | `test_nursing_document_mask_hides_short_document_entirely` | Documentos ficticios de 1, 2 y 3 caracteres | Todo el documento sustituido por asteriscos | Todos los casos enmascarados completos | PASÓ |
| WL-26 | HU-10 | `test_cancel_reason_is_trimmed_and_limited_to_200_characters` | Motivo de 200 caracteres con espacios externos y motivo de 201 | 200 aceptado y recortado; 201 responde 400 y no cancela | Entrada persistida/log recortados; motivo largo rechazado | PASÓ |
| WL-27 | Transversal | `test_entry_and_log_string_representations_do_not_include_personal_data` | Entrada/log con nombre y documento ficticios | Representaciones solo con ID | Ningún dato personal en `str()` | PASÓ |

Las filas parametrizadas ejecutan un caso por valor indicado. Todos los datos de paciente de estos casos son ficticios.

En las respuestas de enfermería, la posición y el tiempo de espera se calculan sin campos de asignación ni
cancelación; el serializer de camas permanece sin cambios y sus pruebas de `occupant_severity` continúan
formando parte de la suite.

Se agregaron 8 casos parametrizados/concretos para privacidad por rol, enmascaramiento de documentos
cortos, longitud/recorte del motivo y representaciones textuales. La suite completa incluye la prueba del
serializer de camas para confirmar que `occupant_severity` conserva su comportamiento.

## Defecto de `suggested`: corregido

Se corrigió `WaitlistEntryReadSerializer.get_suggested`: usa el `queue_position` anotado por el queryset del listado y, para una entrada individual, compara su ID con el primero de `ordered_waitlist()`, sin filtrar antes por ID ni añadir consultas por cada resultado listado.
