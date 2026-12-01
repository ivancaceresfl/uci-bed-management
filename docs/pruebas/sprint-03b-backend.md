# Evidencia de pruebas — Sprint 3B backend

Alcance: `apps/nursing` y la extensión de `load_example_clinical` para HU-13 y HU-14.
La cobertura previa sigue documentada abajo; se añadieron pruebas de regresión para los dos
hallazgos de seguridad, todavía pendientes de ejecución con la migración `nursing.0002`.

## Ejecución

- Comando: `python -m pytest -v` con el Python de `.venv`.
- Resultado final: **590 passed, 0 failed** en **30,50 s** (32,65 s de tiempo total medido).
- Primera ejecución: 542 pasaron y falló `test_checklist_uses_bounded_number_of_queries_and_hides_personal_fields`.
  La prueba fijaba `now` en noviembre, pero la hora de registro se generaba con la hora real; al
  ejecutarse el 1 de diciembre el registro aparecía retrasado. Se hizo determinista usando el mismo
  instante actual para el registro y la consulta; no era un fallo de producción.
- Las pruebas añadidas para endurecer el CHECK y el rechazo de fechas ingenuas están pendientes de
  ejecución hasta que se autorice generar y aplicar `nursing.0002`; la suite indicada arriba es la
  última ejecución completa anterior a estos cambios.
- Validación aislada sin base de datos: compilación de los archivos Python modificados y
  `test_nursing_time_functions_reject_naive_datetimes_and_accept_aware_values`: **1 passed**.

## Matriz de criterios de aceptación

| Criterio | Pruebas que lo verifican | Estado |
|---|---|---|
| Solo enfermería registra vitales y administraciones; administrador, médico y enfermería consultan; autorización basada en `role`, no en banderas de staff. | `test_vital_creation_role_matrix_uses_role_not_staff_flags`; `test_administration_creation_role_matrix_uses_role_not_staff_flags`; `test_nursing_read_role_matrix_uses_role_not_staff_flags` (cada una parametrizada con los seis roles y `is_staff=True`, `is_superuser=True`). | cubierto |
| Signos vitales dentro de rangos, diastólica menor que sistólica, validación en modelo/servicio y CHECK SQL; actor y hora de registro fijados por servidor; recursos no editables. | `test_vital_signs_model_enforces_plausibility_ranges`; `test_vital_signs_model_accepts_each_inclusive_boundary`; `test_vital_signs_database_checks_enforce_ranges_and_pressure_relation`; `test_vital_signs_database_checks_accept_inclusive_boundaries`; `test_vital_creation_role_matrix_uses_role_not_staff_flags`; `test_nursing_records_have_no_update_or_delete_api`. | cubierto |
| Motivo omitido no vacío tras recortar, incluso frente a escrituras que evaden `Model.clean()`; API rechaza motivo en blanco. | `test_database_rejects_whitespace_only_omission_reasons`; `test_database_accepts_non_whitespace_omission_reason`; `test_administration_api_rejects_blank_omission_reason`. | parcial: pendiente de ejecutar tras `nursing.0002` |
| Las funciones de tiempo rechazan fechas ingenuas explícitamente y mantienen los resultados para fechas conscientes de zona. | `test_nursing_time_functions_reject_naive_datetimes_and_accept_aware_values`; `test_administration_api_rejects_naive_scheduled_for`. | parcial: el test aislado pasó; la API está pendiente |
| La dosis corresponde a `start_at + k * frecuencia`, con `k >= 0`; hora validada en UTC a segundos y horas no alineadas rechazadas. | `test_scheduled_doses_uses_integer_window_bounds_without_scanning_from_start`; `test_scheduled_for_truncates_microseconds_but_rejects_unaligned_time`; `test_medication_administration_validates_schedule_active_order_and_patient`; `test_recording_vitals_and_administration_rejects_patient_who_is_no_longer_active`. | cubierto |
| Una administración por `(indicación, scheduled_for)`; duplicado secuencial y concurrente devuelve error sin filas parciales. | `test_medication_administration_database_checks_reason_and_unique_dose`; `test_administration_api_rejects_duplicate_and_invalid_scheduled_time`; `test_simultaneous_duplicate_administration_requests_return_400_without_partial_data`; `test_simultaneous_duplicate_administration_returns_validation_error_without_partial_data`. | cubierto |
| Checklist del turno local actual y atrasadas dentro de 24 horas; dosis vencidas fuera del resultado; sin N+1, documento ni motivo de ingreso. | `test_checklist_uses_bounded_number_of_queries_and_hides_personal_fields`; `test_checklist_shows_overdue_from_previous_shift_and_not_expired`; `test_checklist_response_omits_personal_document_and_reason`. | cubierto |
| Ventana de registro inclusiva: 60 minutos antes a 24 horas después; el registro del servidor determina puntualidad/retraso. | `test_medication_administration_registration_window_boundaries`; `test_dose_status_values_cover_all_defined_states`. | cubierto |
| Estados de dosis pendiente, atrasada, vencida, administrada a tiempo, administrada con retraso y omitida. | `test_dose_status_values_cover_all_defined_states`. | cubierto |
| Una indicación suspendida no admite nuevas dosis; el checklist conserva solo administraciones previas a la suspensión y estas permanecen visibles en la ficha. | `test_suspended_order_only_shows_registered_doses_scheduled_before_suspension`; `test_suspended_order_administrations_remain_visible_in_bed_history`; `test_medication_administration_validates_schedule_active_order_and_patient`. | cubierto |
| Comando idempotente, limitado a pacientes `EJ-`, crea dos vitales solo si el paciente no tiene ninguno y falla claramente sin enfermero activo. | `test_load_example_clinical_is_idempotent_in_test_database`; `test_load_example_clinical_does_not_add_records_to_non_example_patients`; `test_load_example_clinical_replaces_inactive_example_without_changing_history`; `test_load_example_clinical_does_not_add_vitals_to_example_with_existing_vitals`; `test_load_example_clinical_requires_active_nurse_before_writing`; `test_load_example_clinical_prevalidates_beds_without_partial_data`. | cubierto |
| La pantalla de ficha y el checklist funcionan y son accesibles. | No corresponde a esta revisión: se solicitó revisar solo backend y comando; no se añadieron pruebas frontend. | sin cubrir en este alcance |

## Casos de prueba

| ID | historia de usuario | caso | entrada | resultado esperado | resultado obtenido | estado |
|---|---|---|---|---|---|---|
| 3B-01 | HU-13 | Crear signos vitales como administrador | Rol administrador con `is_staff=True`, `is_superuser=True` | 403; sin registro | 403; no se creó registro | aprobado |
| 3B-02 | HU-13 | Crear signos vitales como médico | Rol médico con ambas banderas activas | 403; sin registro | 403; no se creó registro | aprobado |
| 3B-03 | HU-13 | Crear signos vitales como enfermería | Rol enfermería con ambas banderas activas | 201; actor y hora fijados por servidor | 201; actor correcto; se ignoró la hora/actor enviados | aprobado |
| 3B-04 | HU-13 | Crear signos vitales como laboratorio | Rol laboratorio con ambas banderas activas | 403; sin registro | 403; no se creó registro | aprobado |
| 3B-05 | HU-13 | Crear signos vitales como limpieza | Rol limpieza con ambas banderas activas | 403; sin registro | 403; no se creó registro | aprobado |
| 3B-06 | HU-13 | Crear signos vitales como mantenimiento | Rol mantenimiento con ambas banderas activas | 403; sin registro | 403; no se creó registro | aprobado |
| 3B-07 | HU-14 | Registrar administración como administrador | Rol administrador con ambas banderas activas | 403; sin administración | 403; no se creó administración | aprobado |
| 3B-08 | HU-14 | Registrar administración como médico | Rol médico con ambas banderas activas | 403; sin administración | 403; no se creó administración | aprobado |
| 3B-09 | HU-14 | Registrar administración como enfermería | Rol enfermería con ambas banderas activas y dosis válida | 201; una administración | 201; una administración | aprobado |
| 3B-10 | HU-14 | Registrar administración como laboratorio | Rol laboratorio con ambas banderas activas | 403; sin administración | 403; no se creó administración | aprobado |
| 3B-11 | HU-14 | Registrar administración como limpieza | Rol limpieza con ambas banderas activas | 403; sin administración | 403; no se creó administración | aprobado |
| 3B-12 | HU-14 | Registrar administración como mantenimiento | Rol mantenimiento con ambas banderas activas | 403; sin administración | 403; no se creó administración | aprobado |
| 3B-13 | HU-13/HU-14 | Consultar ficha y checklist como administrador | Rol administrador con ambas banderas activas | 200 en ambos endpoints | 200 en ambos endpoints | aprobado |
| 3B-14 | HU-13/HU-14 | Consultar ficha y checklist como médico | Rol médico con ambas banderas activas | 200 en ambos endpoints | 200 en ambos endpoints | aprobado |
| 3B-15 | HU-13/HU-14 | Consultar ficha y checklist como enfermería | Rol enfermería con ambas banderas activas | 200 en ambos endpoints | 200 en ambos endpoints | aprobado |
| 3B-16 | HU-13/HU-14 | Consultar ficha y checklist como laboratorio | Rol laboratorio con ambas banderas activas | 403 en ambos endpoints | 403 en ambos endpoints | aprobado |
| 3B-17 | HU-13/HU-14 | Consultar ficha y checklist como limpieza | Rol limpieza con ambas banderas activas | 403 en ambos endpoints | 403 en ambos endpoints | aprobado |
| 3B-18 | HU-13/HU-14 | Consultar ficha y checklist como mantenimiento | Rol mantenimiento con ambas banderas activas | 403 en ambos endpoints | 403 en ambos endpoints | aprobado |
| 3B-19 | HU-13 | Aceptar temperatura como texto decimal | `"36.5"` | 201, valor almacenado | 201, un registro | aprobado |
| 3B-20 | HU-13 | Aceptar temperatura JSON numérica | `36.5` | 201, valor almacenado | 201, un registro | aprobado |
| 3B-21 | HU-13 | Rechazar temperatura no numérica | `"not-a-number"` | 400, nunca 500 | 400, sin registro | aprobado |
| 3B-22 | HU-13 | Rechazar temperatura bajo rango | `"29.9"` | 400, sin registro | 400, sin registro | aprobado |
| 3B-23 | HU-13 | Rechazar temperatura sobre rango | `"43.1"` | 400, sin registro | 400, sin registro | aprobado |
| 3B-24 | HU-13 | Aceptar fronteras de plausibilidad | Mínimos y máximos inclusivos de cada signo vital, con diastólica menor que sistólica | `clean()` acepta los valores límite | Modelo acepta todos los límites parametrizados | aprobado |
| 3B-25 | HU-13 | Aplicar CHECK de signos vitales | Valores por debajo/encima del rango y diastólica igual o mayor que sistólica | La base rechaza cada fila inválida | `IntegrityError` para cada valor inválido | aprobado |
| 3B-26 | HU-14 | Rechazar dosis no alineada | Hora programada desplazada de la frecuencia | 400; sin datos adicionales | 400; una sola fila válida permanece | aprobado |
| 3B-27 | HU-14 | Truncar microsegundos de `scheduled_for` | Hora alineada con microsegundos | Persistir `scheduled_for` alineado a segundos | Microsegundos truncados; hora alineada guardada | aprobado |
| 3B-28 | HU-14 | Rechazar `scheduled_for` desalineado con microsegundos | Hora alineada + 1 segundo y microsegundos | 400; sin segunda fila | 400; una fila permanece | aprobado |
| 3B-29 | HU-14 | Aceptar inicio de ventana | 60 minutos antes de la dosis | Registro permitido | Registro creado | aprobado |
| 3B-30 | HU-14 | Rechazar antes de la ventana | 60 minutos y 1 segundo antes | 400; sin fila | 400; sin fila | aprobado |
| 3B-31 | HU-14 | Aceptar límite de puntualidad | 30 minutos después | Registro permitido y dosis a tiempo | Registro permitido; clasificada a tiempo | aprobado |
| 3B-32 | HU-14 | Aceptar límite de ventana tardía | 24 horas después | Registro permitido | Registro creado | aprobado |
| 3B-33 | HU-14 | Rechazar después de ventana tardía | 24 horas y 1 segundo después | 400; sin fila | 400; sin fila | aprobado |
| 3B-34 | HU-14 | Clasificar los seis estados de dosis | Instantes antes/después de 30 minutos y 24 horas; administrada puntual/tardía y omitida | Estado correspondiente en cada frontera | Los seis estados coinciden con lo esperado | aprobado |
| 3B-35 | HU-14 | Restringir motivo de omisión en servicio | Omitida sin motivo; administrada con motivo; motivo >200 | Rechazar; omisión con motivo válido y administración sin motivo son válidas | Validaciones rechazaron entradas inválidas y aceptaron válidas | aprobado |
| 3B-36 | HU-14 | Aplicar CHECK y unicidad SQL | Omitida sin motivo, administrada con motivo y duplicado de dosis | La base rechaza las tres filas inválidas | `IntegrityError` en cada restricción | aprobado |
| 3B-37 | HU-14 | Enviar misma dosis simultáneamente por API | Dos solicitudes concurrentes para la misma indicación y hora | Un 201, un 400, una sola fila | Un 201, un 400, una sola fila | aprobado |
| 3B-38 | HU-14 | Turno de mañana empieza a las 06:00 local | 10:00 UTC | Mañana, 10:00–18:00 UTC | Límites y turno correctos | aprobado |
| 3B-39 | HU-14 | Turno de tarde empieza a las 14:00 local | 18:00 UTC | Tarde, 18:00–02:00 UTC | Límites y turno correctos | aprobado |
| 3B-40 | HU-14 | Turno de noche empieza a las 22:00 local | 02:00 UTC | Noche, 02:00–10:00 UTC | Límites y turno correctos | aprobado |
| 3B-41 | HU-14 | Calcular turno nocturno cruzando medianoche | Hora local dentro del turno de noche | Inicio local 22:00 y fin local 06:00 del día siguiente | Zona `America/La_Paz` disponible; cruce correcto | aprobado |
| 3B-42 | HU-14 | Excluir dosis vencidas del checklist | Dosis programada hace más de 24 horas | No aparece en atrasadas ni en turno actual | Dosis vencida ausente; la dosis de 24 h sigue clasificada atrasada | aprobado |
| 3B-43 | HU-14 | Limitar consultas y campos del checklist | Checklist con indicación y administración | Cuatro consultas, sin documento ni motivo | Cuatro consultas; campos personales ausentes | aprobado |
| 3B-44 | HU-14 | Suspender indicación con dosis previa registrada | Dosis anterior registrada y próxima dosis posterior al evento | Conservar la anterior, mostrarla en checklist/ficha y rechazar la nueva | Registro conservado y visible; nueva dosis rechazada | aprobado |
| 3B-45 | HU-13/HU-14 | Rechazar paciente que deja de estar activo | Cama deja de estar ocupada mientras se intenta registrar | 400 en ambos registros; sin registro nuevo; ficha 404 | Ambos POST responden 400 sin crear filas; ficha devuelve 404 | aprobado |
| 3B-46 | HU-13/HU-14 | Impedir edición y borrado por API | PUT, PATCH y DELETE en recursos de vitales y administraciones | 405 en todos los métodos | 405 en los seis intentos | aprobado |
| 3B-47 | HU-13/HU-14 | Mantener administración suspendida en la ficha | Orden suspendida tras registrar dosis | La dosis existente sigue en historial de la cama | Administración existente devuelta por ficha | aprobado |
| 3B-48 | HU-13/HU-14 | Comando idempotente | Ejecutar `load_example_clinical` dos veces con usuarios y camas ficticios | Sin duplicar entradas, indicaciones, solicitudes ni vitales | Recuentos iguales tras ambas ejecuciones | aprobado |
| 3B-49 | HU-13/HU-14 | Limitar datos de ejemplo a `EJ-` | Pacientes activos con documentos no `EJ-` | No agregarles indicaciones, solicitudes ni vitales | No se agregaron registros a esos pacientes | aprobado |
| 3B-50 | HU-13/HU-14 | Reemplazar paciente `EJ-` inactivo | Entrada de ejemplo deja de estar activa | Crear reemplazo y conservar historial anterior | Reemplazo creado; historial previo sin cambios | aprobado |
| 3B-51 | HU-13 | No duplicar vitales si el ejemplo ya tiene registros | Paciente activo `EJ-` con un vital preexistente | Mantener uno; crear dos vitales para cada nuevo ejemplo sin registros | El existente permaneció; cada nuevo ejemplo recibió dos | aprobado |
| 3B-52 | HU-13 | Exigir usuario activo de enfermería para el comando | Sin ningún usuario activo con rol enfermería | Error claro antes de crear datos | `CommandError` informativo; cero datos parciales | aprobado |
| 3B-53 | HU-13/HU-14 | Prevalidar camas de ejemplo | Menos camas disponibles que pacientes nuevos requeridos | Error claro y operación sin datos parciales | Mensaje indica `load_example_beds`; no hubo escrituras | aprobado |
| 3B-54 | HU-14 | Rechazar dosis anterior al inicio | `scheduled_for = start_at - frecuencia` (`k = -1`) | 400; solo se admiten `k >= 0` | Servicio rechazó la dosis alineada anterior al inicio | aprobado |
| 3B-55 | HU-14 | Rechazar motivo omitido de espacios en base de datos | `omit_reason = "   "` y estado omitida, insertado sin `Model.clean()` | CHECK rechaza la fila | Pendiente: requiere aplicar `nursing.0002` | pendiente |
| 3B-56 | HU-14 | Rechazar motivo omitido de tabulaciones en base de datos | `omit_reason = "\t"` y estado omitida, insertado sin `Model.clean()` | CHECK rechaza la fila | Pendiente: requiere aplicar `nursing.0002` | pendiente |
| 3B-57 | HU-14 | Rechazar motivo omitido de saltos de línea en base de datos | `omit_reason = "\n"` y estado omitida, insertado sin `Model.clean()` | CHECK rechaza la fila | Pendiente: requiere aplicar `nursing.0002` | pendiente |
| 3B-58 | HU-14 | Aceptar motivo omitido con texto en base de datos | `omit_reason = "Motivo ficticio"` y estado omitida, insertado sin `Model.clean()` | CHECK acepta la fila | Pendiente: requiere aplicar `nursing.0002` | pendiente |
| 3B-59 | HU-14 | Rechazar motivo omitido vacío por API | `omit_reason = ""` | HTTP 400; sin administración | Pendiente de ejecución | pendiente |
| 3B-60 | HU-14 | Rechazar motivo omitido solo con espacios por API | `omit_reason = "   "` | HTTP 400; sin administración | Pendiente de ejecución | pendiente |
| 3B-61 | HU-14 | Rechazar motivo omitido solo con tabulación por API | `omit_reason = "\t"` | HTTP 400; sin administración | Pendiente de ejecución | pendiente |
| 3B-62 | HU-14 | Rechazar motivo omitido solo con salto de línea por API | `omit_reason = "\n"` | HTTP 400; sin administración | Pendiente de ejecución | pendiente |
| 3B-63 | HU-14 | Rechazar `scheduled_for` ingenuo por API | Fecha sin offset ni zona | HTTP 400; sin administración | Pendiente de ejecución | pendiente |
| 3B-64 | HU-14 | Rechazar datetime ingenuo en funciones de Nursing | `utc_seconds`, `current_shift_window`, `classify_dose`, `scheduled_doses` y checklist | `ValueError` explícito | Prueba aislada: `ValueError` en todos los helpers | aprobado |
| 3B-65 | HU-14 | Conservar el cálculo de turno con datetime consciente | Fecha consciente UTC en el límite de mañana | Turno mañana, inicio 10:00 y fin 18:00 UTC | Prueba aislada: turno mañana, 10:00–18:00 UTC | aprobado |
