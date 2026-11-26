# Evidencia de pruebas — Sprint 3A (backend)

Alcance: HU-11, HU-12, HU-16 y HU-17, además de la consulta compartida de pacientes
internados activos. No incluye validación del frontend.

## Ejecución

- Línea base antes de ampliar cobertura: `468 passed` en `22.80 s`.
- Ejecución actual con `python -m pytest -v`: `489 passed`, `0 failed` en `26.53 s`
  (29.86 s medidos para el proceso completo).
- Entorno: Python 3.14.7 de `.venv`, pytest-django y PostgreSQL.
- Se añadieron 21 casos parametrizados o independientes respecto a la línea base. La prueba
  `test_result_text_length_is_enforced_by_database_constraint` comprueba directamente que
  PostgreSQL rechaza un resultado de 2001 caracteres.

## Matriz de criterios de aceptación

| Criterio de aceptación — entrega 3A | Pruebas existentes | Estado |
|---|---|---|
| Registros clínicos y solicitudes nuevas requieren un paciente activo; en caso contrario responden 400. | `test_order_cannot_be_created_for_inactive_patient`; `test_request_create_rejects_inactive_patient_and_overlong_notes`; `test_sampling_requires_active_patient_but_result_can_follow_patient_inactivation` | Cubierto |
| La ficha por cama devuelve 404 sin paciente activo; utiliza el serializer de waitlist por rol, incluye indicaciones/solicitudes y el recuento de resultados sin ver. | `test_bed_patient_endpoint_returns_404_without_active_patient`; `test_active_patient_is_latest_assignment_for_an_occupied_bed`; `test_bed_patient_endpoint_reuses_waitlist_role_serializer`; `test_bed_patient_profile_includes_orders_and_request_states`; `test_doctor_and_admin_can_see_results_and_new_result_count` | Cubierto |
| Admin y médico crean y suspenden indicaciones; admin, médico y enfermería consultan indicaciones. | `test_order_create_role_matrix_uses_role_not_staff_flags`; `test_suspend_role_matrix_uses_role_not_staff_flags`; `test_order_read_role_matrix`; `test_nurse_can_read_orders_but_cannot_write_or_see_nonactive_patients` | Cubierto |
| No se permite más de una indicación activa por paciente, fármaco normalizado y vía; se puede reutilizar después de suspender. | `test_order_create_normalizes_drug_and_route_and_rejects_duplicate`; `test_suspended_order_releases_unique_active_drug_route`; `test_model_enforces_order_limits_and_active_partial_uniqueness` | Cubierto |
| Límites de fármaco, dosis, frecuencia, notas, motivos y resultado se validan en servicio/modelo y base de datos; resultado obligatorio, recortado y máximo 2000. | `test_order_service_validates_fields_beyond_serializer`; `test_model_enforces_order_limits_and_active_partial_uniqueness`; `test_order_varchar_limits_are_enforced_by_database`; `test_suspend_service_rejects_blank_and_overlong_reason`; `test_service_and_model_enforce_laboratory_text_limits`; `test_result_text_length_is_enforced_by_database_constraint`; `test_varchar_limits_are_enforced_by_database`; `test_lab_transitions_reject_second_attempt_and_validate_result`; `test_lab_cancellation_is_locked_and_reason_is_trimmed_and_limited` | Cubierto |
| Enfermería consulta estados de solicitudes de todos los pacientes activos y nunca recibe `result_text`; admin y médico pueden consultar resultados. | `test_request_read_role_matrix_uses_role_not_staff_flags`; `test_nurse_request_list_never_includes_result_text`; `test_nurse_never_receives_result_text_in_detail_or_action_responses`; `test_bed_patient_nurse_serializer_never_contains_result_text`; `test_doctor_and_admin_can_see_results_and_new_result_count` | Cubierto |
| La bandeja es exclusiva de laboratorio, solo muestra pacientes activos, ordena urgentes primero y no expone documento ni motivo de ingreso. | `test_lab_tray_is_laboratory_only`; `test_lab_tray_has_minimized_fields_and_server_priority_order` | Cubierto |
| Laboratorio no consulta `result_text` por bandeja, listado ni detalle; el texto solo se devuelve como confirmación al registrarlo. | `test_laboratory_cannot_read_result_text_from_tray_list_or_detail`; `test_result_role_matrix_uses_role_not_superuser` | Cubierto |
| Solo laboratorio toma muestras y carga resultados; otros roles, incluido admin superusuario, reciben 403. | `test_take_sample_role_matrix_uses_role_not_superuser`; `test_result_role_matrix_uses_role_not_superuser`; `test_administrator_cannot_take_sample_or_record_result_even_as_superuser` | Cubierto |
| Si el paciente deja de estar activo, no se toma una muestra; sí se puede crear el resultado de una muestra ya tomada. | `test_sampling_requires_active_patient_but_result_can_follow_patient_inactivation` | Cubierto |
| Transiciones inválidas y segundos intentos responden 400; el resultado cargado no puede editarse. | `test_lab_transitions_reject_second_attempt_and_validate_result`; `test_request_api_rejects_generic_update_and_delete` | Cubierto |
| Solo médico marca resultados vistos; el indicador y el recuento son globales por solicitud. | `test_mark_seen_api_role_matrix_uses_role_not_superuser`; `test_only_doctor_marks_results_seen_and_timestamp_is_global` | Cubierto |
| Eventos guardan usuario, fecha y acción sin copiar resultados ni notas clínicas. | `test_lab_transitions_reject_second_attempt_and_validate_result`; `test_lab_cancellation_is_locked_and_reason_is_trimmed_and_limited` | Cubierto |
| `load_example_clinical` asegura tres internados EJ-, reutiliza solo pacientes EJ- activos, crea dos indicaciones y dos solicitudes por paciente, es idempotente y avisa si faltan camas antes de escribir. | `test_load_example_clinical_is_idempotent_in_test_database`; `test_load_example_clinical_does_not_add_records_to_non_example_patients`; `test_load_example_clinical_replaces_inactive_example_without_changing_history`; `test_load_example_clinical_prevalidates_beds_without_partial_data` | Cubierto |
| Interfaz sin WebSockets, con estados de carga/error y permisos apropiados. | No corresponde a esta suite backend; no se ejecutaron pruebas frontend. | Sin cubrir en este alcance |

## Matriz de permisos por acción

En las matrices parametrizadas, cada rol enumerado en `UserRole` se prueba con
`is_staff=True` e `is_superuser=True` para comprobar que la decisión depende del rol.

| Acción | Roles permitidos | Prueba de matriz |
|---|---|---|
| Crear indicación | administrador, médico | `test_order_create_role_matrix_uses_role_not_staff_flags` |
| Suspender indicación | administrador, médico | `test_suspend_role_matrix_uses_role_not_staff_flags` |
| Consultar indicaciones (lista y detalle) | administrador, médico, enfermería | `test_order_read_role_matrix` |
| Crear solicitud de laboratorio | administrador, médico | `test_request_create_role_matrix_uses_role_not_staff_flags` |
| Consultar solicitudes (lista y detalle) | administrador, médico, enfermería | `test_request_read_role_matrix_uses_role_not_staff_flags` |
| Tomar muestra | laboratorio | `test_take_sample_role_matrix_uses_role_not_superuser` |
| Cargar resultado | laboratorio | `test_result_role_matrix_uses_role_not_superuser` |
| Cancelar solicitud | administrador, médico | `test_cancel_api_role_matrix_uses_role_not_superuser` |
| Marcar resultado visto | médico | `test_mark_seen_api_role_matrix_uses_role_not_superuser` |
| Consultar bandeja | laboratorio | `test_lab_tray_is_laboratory_only` |
| Consultar ficha por cama | administrador, médico, enfermería | `test_bed_patient_endpoint_reuses_waitlist_role_serializer`; `test_bed_patient_endpoint_denies_unapproved_roles` |

## Casos de prueba como evidencia

| ID | Historia de usuario | Caso | Entrada | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|---|---|
| S3A-BE-01 | HU-11, HU-12 | Crear indicación o solicitud con paciente inactivo | Entrada en espera o cama del paciente en limpieza | HTTP 400, sin registro nuevo | Rechazo 400; aprobado en suite | Cubierto |
| S3A-BE-02 | HU-11 | Normalizar duplicado y permitir reutilización tras suspensión | Fármaco/vía con variaciones de mayúsculas y espacios; suspender y volver a crear | Duplicado activo 400; nuevo registro tras suspender 201 | Resultados esperados; aprobado | Cubierto |
| S3A-BE-03 | HU-11, HU-12, HU-17 | Aplicar límites en servicios, modelos y columnas SQL | Textos en límite y sobre límite | Rechazo sobre límite; CHECK de resultado impide 2001 caracteres | CHECK PostgreSQL probado directamente; aprobado | Cubierto |
| S3A-BE-04 | HU-11 | Matriz de creación, suspensión y lectura de indicaciones | Todos los roles, incluidos superusuarios con rol no permitido | 201/200 solo para roles autorizados; los demás 403 | Matrices completas aprobadas | Cubierto |
| S3A-BE-05 | HU-11 | Ficha por cama y paciente activo más reciente | Cama ocupada con reasignación previa y cama sin paciente activo | Mostrar asignación más reciente; 404 cuando no hay paciente activo | Resultados esperados; aprobado | Cubierto |
| S3A-BE-06 | HU-11 | Contenido de ficha clínica | Paciente activo con indicación, solicitudes pendientes y completadas | Incluir registros y recuento sin ver | Incluye los datos esperados; aprobado | Cubierto |
| S3A-BE-07 | HU-12, HU-17 | Matriz de creación y lectura de solicitudes | Todos los roles; solicitud con resultado | Crear solo admin/médico; leer resultados admin/médico; enfermería sin resultado | Matrices y privacidad aprobadas | Cubierto |
| S3A-BE-08 | HU-12, HU-16 | Minimización y orden de la bandeja | Solicitudes urgentes/rutina y solicitud de paciente inactivo | Urgentes primero, antiguas antes; sin documento/motivo; solo pacientes activos | Resultado esperado; aprobado | Cubierto |
| S3A-BE-09 | HU-17 | Matrices de toma de muestra y carga de resultados | Todos los roles con `is_superuser=True` | Solo laboratorio recibe éxito; demás 403 | Matrices aprobadas; admin superusuario 403 | Cubierto |
| S3A-BE-10 | HU-17 | Paciente deja de estar activo después de tomar muestra | Intentar nueva toma y completar muestra existente | Nueva toma 400; resultado de muestra tomada aceptado | Ambos resultados esperados; aprobado | Cubierto |
| S3A-BE-11 | HU-17 | Rechazar transiciones repetidas y edición genérica | Segunda toma/resultado; PUT, PATCH y DELETE | 400 para transición repetida; 405 métodos genéricos | Resultado esperado; aprobado | Cubierto |
| S3A-BE-12 | HU-17 | Permisos de cancelación y marcado visto | Todos los roles, superusuario incluido | Solo admin/médico cancelan; solo médico marca visto | Matrices completas aprobadas | Cubierto |
| S3A-BE-13 | HU-17 | Resultado visto globalmente | Un médico marca visto; otro médico consulta | `has_new_result=false` y recuento sin ver en cero para todos | Resultado esperado; aprobado | Cubierto |
| S3A-BE-14 | HU-17 | Trazabilidad y privacidad de eventos | Crear, tomar, completar y cancelar | Usuario/fecha/acción registrados; sin texto de resultado ni notas | Eventos comprobados; aprobado | Cubierto |
| S3A-BE-15 | HU-11, HU-12 | Idempotencia y ausencia de camas de ejemplo | Ejecutar dos veces en base de pruebas; repetir sin camas | Tres pacientes, seis indicaciones y seis solicitudes sin duplicar; error claro si faltan camas | Ambos escenarios aprobados | Cubierto |
| S3A-BE-16 | HU-11, HU-12, HU-16, HU-17 | Atomicidad y concurrencia | Fallo al escribir evento; dos tomas o asignaciones concurrentes | Rollback sin estado parcial; una única transición aceptada | Pruebas de rollback y concurrencia aprobadas | Cubierto |
| S3A-BE-17 | HU-11, HU-12, HU-16, HU-17 | Verificación de interfaz | Frontend del Sprint 3A | Pruebas UI y accesibilidad | No ejecutado; fuera del alcance backend | Sin cubrir en este alcance |
| S3A-BE-18 | HU-17 | Privacidad de resultados para laboratorio | Solicitud completada con resultado; GET a bandeja, listado y detalle como laboratorio | Bandeja sin `result_text`; listado y detalle deniegan lectura sin repetir el contenido | Todas las rutas verificadas; prueba aprobada | Cubierto |
| S3A-BE-19 | HU-11, HU-12 | Aislamiento de pacientes de ejemplo | Tres pacientes no EJ- activos y camas disponibles | El comando crea/reutiliza tres pacientes EJ- y no añade indicaciones ni solicitudes a los otros pacientes | Se verifica que los registros clínicos de los no EJ- siguen vacíos; prueba aprobada | Cubierto |
| S3A-BE-20 | HU-11, HU-12 | Reemplazo de paciente EJ- inactivo | Un EJ- deja de estar activo y hay una cama disponible | Crear otro EJ- con el siguiente documento libre; conservar entrada, indicaciones, solicitudes e historial anteriores | EJ- inactivo preservado y reemplazado; prueba aprobada | Cubierto |
| S3A-BE-21 | HU-11, HU-12 | Prevalidación de camas sin escrituras parciales | Internado no EJ- y camas disponibles insuficientes | Error claro que pide `load_example_beds`; no crear entradas ni registros parciales | Conteos e historial sin cambios; prueba aprobada | Cubierto |

## Observaciones de producción

La suite y las pruebas añadidas no revelaron defectos de producción en el alcance revisado.
No se modificó código de producción.
