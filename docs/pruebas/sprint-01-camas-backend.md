# Evidencia de pruebas backend — HU-03 a HU-06 (camas)

## Ejecución

- Comando: `python -m pytest -v` con el Python de `.venv`, ejecutado desde `backend`.
- Resultado inicial: 256 pruebas aprobadas en 8,23 s.
- Resultado final tras ampliar la cobertura: 261 pruebas aprobadas, 0 fallidas en 10,36 s.
- Pruebas focalizadas de camas tras los cambios: 209 aprobadas en 7,32 s.
- Se agregaron cinco casos ejecutados: dos casos de PUT, dos de desactivación permitida y uno de acceso sin autenticación.
- No se detectaron errores de producción durante esta revisión.

## Matriz de criterios de aceptación

| Criterio | Pruebas que lo cubren | Estado |
|---|---|---|
| HU-03 / Sprint 1: el administrador registra y edita camas | `test_admin_can_create_edit_and_deactivate_beds`; `test_initial_log_allows_null_previous_status` | Cubierto |
| HU-03: código normalizado, sala y código obligatorios, código único sin distinguir mayúsculas | `test_bed_normalizes_code_and_ward_and_defaults_to_available`; `test_bed_rejects_blank_code_or_ward`; `test_bed_code_is_unique_without_case_sensitivity`; `test_duplicate_bed_code_is_case_insensitive` | Cubierto |
| HU-03: solo administrador gestiona y desactiva; no hay borrado físico | `test_non_admin_roles_cannot_manage_beds[role]`; `test_delete_bed_is_not_allowed` | Cubierto |
| HU-03: desactivación permitida en `disponible` y `en_mantenimiento`, rechazada en otros estados | `test_deactivation_is_allowed_only_for_deactivatable_statuses[bed_status]`; `test_deactivation_rejects_non_deactivatable_statuses[bed_status]` | Cubierto |
| HU-03: reactivación administrativa idempotente | `test_activate_is_admin_only_idempotent_and_does_not_add_status_log`; `test_non_admin_roles_cannot_manage_beds[role]` | Cubierto |
| HU-04 / Sprint 1: todos los roles autenticados ven el estado actual del tablero | `test_all_authenticated_roles_can_view_active_beds[role]` | Cubierto |
| HU-04: los roles no administradores no reciben camas inactivas; administrador filtra con `is_active` | `test_all_authenticated_roles_can_view_active_beds[role]`; `test_admin_can_list_inactive_beds_and_filter` | Cubierto |
| HU-04: el acceso no autenticado al tablero se rechaza | `test_bed_endpoints_require_authentication` | Cubierto |
| HU-04: `allowed_transitions` refleja estado, rol y cama activa/inactiva | `test_allowed_transitions_are_filtered_by_role[role]`; `test_inactive_bed_has_no_allowed_transitions`; `test_admin_can_list_inactive_beds_and_filter` | Cubierto |
| HU-05 / Sprint 1: las nueve transiciones válidas se permiten o responden 403 según rol | `test_complete_api_transition_role_matrix[role]` | Cubierto |
| HU-05: combinaciones de estados inexistentes y cambio al mismo estado responden 400 sin agregar historial | `test_complete_api_transition_role_matrix[role]`; `test_same_status_and_unknown_transition_return_400_without_new_log` | Cubierto |
| HU-05: cama inactiva rechaza el cambio sin modificar estado ni historial y expone transiciones vacías | `test_inactive_bed_rejects_status_change`; `test_inactive_bed_has_no_allowed_transitions`; `test_admin_can_list_inactive_beds_and_filter` | Cubierto |
| HU-05: PUT/PATCH no modifican `status` ni `is_active` | `test_generic_bed_write_rejects_status_and_activation_fields[method,field]` | Cubierto |
| HU-05 / Sprint 1: cada cambio registra estado anterior/nuevo, usuario y fecha/hora | `test_status_change_records_actor_time_and_comment`; `test_initial_log_allows_null_previous_status` | Cubierto |
| HU-06 / Sprint 1: solo el administrador consulta el historial; la respuesta incluye actor y fecha | `test_history_is_admin_only[role]`; `test_bed_endpoints_require_authentication` | Cubierto |
| Sprint 1: roles sin permiso no acceden a operaciones restringidas | `test_non_admin_roles_cannot_manage_beds[role]`; `test_history_is_admin_only[role]`; `test_role_forbidden_transition_returns_403`; `test_bed_endpoints_require_authentication` | Cubierto |

## Casos ejecutados

Cada fila corresponde a un caso pytest; las filas parametrizadas indican el valor probado.

| ID | historia de usuario | caso de prueba | entrada | resultado esperado | resultado obtenido | estado |
|---|---|---|---|---|---|---|
| HU03-01 | HU-03 | `test_admin_can_create_edit_and_deactivate_beds` | Administrador crea cama con código/sala; edita sala y desactiva cama disponible | 201 al crear; cambios persistidos; 200 al desactivar sin borrar | Pasó: respuestas y campos verificados | PASÓ |
| HU03-02 | HU-03 | `test_initial_log_allows_null_previous_status` | Registro de cama mediante API como administrador | Log inicial con estado anterior nulo, estado nuevo disponible y usuario responsable | Pasó: campos del log verificados | PASÓ |
| HU03-03 | HU-03 | `test_bed_normalizes_code_and_ward_and_defaults_to_available` | Código con minúsculas/espacios y sala con espacios | Código sin espacios y en mayúsculas; sala recortada; estado disponible | Pasó: valores normalizados verificados | PASÓ |
| HU03-04 | HU-03 | `test_bed_rejects_blank_code_or_ward[code-   ]` | Código solo espacios | Rechazo del código vacío | Pasó: entrada rechazada | PASÓ |
| HU03-05 | HU-03 | `test_bed_rejects_blank_code_or_ward[ward-  ]` | Sala solo espacios | Rechazo de la sala vacía | Pasó: entrada rechazada | PASÓ |
| HU03-06 | HU-03 | `test_bed_code_is_unique_without_case_sensitivity` | Crear `uci-01` y luego `UCI-01` | La segunda inserción viola unicidad | Pasó: `IntegrityError` esperado | PASÓ |
| HU03-07 | HU-03 | `test_duplicate_bed_code_is_case_insensitive` | POST de código equivalente en mayúsculas/minúsculas | HTTP 400; no se crea duplicado | Pasó: HTTP 400 | PASÓ |
| HU03-08 | HU-03 | `test_non_admin_roles_cannot_manage_beds[medico]` | Médico intenta crear, editar, desactivar y reactivar | HTTP 403 en las cuatro acciones | Pasó: cuatro respuestas 403 | PASÓ |
| HU03-09 | HU-03 | `test_non_admin_roles_cannot_manage_beds[enfermeria]` | Enfermería intenta crear, editar, desactivar y reactivar | HTTP 403 en las cuatro acciones | Pasó: cuatro respuestas 403 | PASÓ |
| HU03-10 | HU-03 | `test_non_admin_roles_cannot_manage_beds[laboratorio]` | Laboratorio intenta crear, editar, desactivar y reactivar | HTTP 403 en las cuatro acciones | Pasó: cuatro respuestas 403 | PASÓ |
| HU03-11 | HU-03 | `test_non_admin_roles_cannot_manage_beds[limpieza]` | Limpieza intenta crear, editar, desactivar y reactivar | HTTP 403 en las cuatro acciones | Pasó: cuatro respuestas 403 | PASÓ |
| HU03-12 | HU-03 | `test_non_admin_roles_cannot_manage_beds[mantenimiento]` | Mantenimiento intenta crear, editar, desactivar y reactivar | HTTP 403 en las cuatro acciones | Pasó: cuatro respuestas 403 | PASÓ |
| HU03-13 | HU-03 | `test_deactivation_is_allowed_only_for_deactivatable_statuses[disponible]` | Desactivar cama disponible como administrador | HTTP 200; cama inactiva; estado y logs de estado sin cambios | Pasó: condición verificada | PASÓ |
| HU03-14 | HU-03 | `test_deactivation_is_allowed_only_for_deactivatable_statuses[en_mantenimiento]` | Desactivar cama en mantenimiento como administrador | HTTP 200; cama inactiva; estado y logs de estado sin cambios | Pasó: condición verificada | PASÓ |
| HU03-15 | HU-03 | `test_deactivation_rejects_non_deactivatable_statuses[ocupada]` | Desactivar cama ocupada | HTTP 400; cama permanece activa | Pasó: HTTP 400 y estado activo | PASÓ |
| HU03-16 | HU-03 | `test_deactivation_rejects_non_deactivatable_statuses[en_limpieza]` | Desactivar cama en limpieza | HTTP 400; cama permanece activa | Pasó: HTTP 400 y estado activo | PASÓ |
| HU03-17 | HU-03 | `test_deactivation_rejects_non_deactivatable_statuses[reservada]` | Desactivar cama reservada | HTTP 400; cama permanece activa | Pasó: HTTP 400 y estado activo | PASÓ |
| HU03-18 | HU-03 | `test_activate_is_admin_only_idempotent_and_does_not_add_status_log` | Administrador activa dos veces una cama inactiva | Ambas solicitudes responden 200; queda activa; no cambia el historial de estado | Pasó: respuestas y persistencia verificadas | PASÓ |
| HU03-19 | HU-03 | `test_delete_bed_is_not_allowed` | Administrador envía DELETE al detalle | HTTP 405; no se borra físicamente | Pasó: HTTP 405 | PASÓ |
| HU04-01 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[administrador]` | Administrador solicita `is_active=false` | Devuelve cama inactiva y `allowed_transitions=[]` | Pasó: contenido verificado | PASÓ |
| HU04-02 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[medico]` | Médico solicita `is_active=false` | Solo cama activa; estado actual y transiciones del rol | Pasó: contenido verificado | PASÓ |
| HU04-03 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[enfermeria]` | Enfermería solicita `is_active=false` | Solo cama activa; estado actual y transiciones del rol | Pasó: contenido verificado | PASÓ |
| HU04-04 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[laboratorio]` | Laboratorio solicita `is_active=false` | Solo cama activa; estado actual y transiciones del rol | Pasó: contenido verificado | PASÓ |
| HU04-05 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[limpieza]` | Limpieza solicita `is_active=false` | Solo cama activa; estado actual y transiciones del rol | Pasó: contenido verificado | PASÓ |
| HU04-06 | HU-04 | `test_all_authenticated_roles_can_view_active_beds[mantenimiento]` | Mantenimiento solicita `is_active=false` | Solo cama activa; estado actual y transiciones del rol | Pasó: contenido verificado | PASÓ |
| HU04-07 | HU-04 | `test_admin_can_list_inactive_beds_and_filter` | Administrador solicita lista general, `is_active=false` y `is_active=true` | Lista general incluye ambas; cada filtro devuelve su subconjunto | Pasó: IDs y transiciones vacías verificados | PASÓ |
| HU04-08 | HU-04 | `test_bed_endpoints_require_authentication` | Sin token: GET tablero, POST cambio de estado y GET historial | HTTP 401 en los tres endpoints | Pasó: tres respuestas 401 | PASÓ |
| HU04-09 | HU-04 | `test_allowed_transitions_are_filtered_by_role[administrador]` | Administrador, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU04-10 | HU-04 | `test_allowed_transitions_are_filtered_by_role[medico]` | Médico, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU04-11 | HU-04 | `test_allowed_transitions_are_filtered_by_role[enfermeria]` | Enfermería, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU04-12 | HU-04 | `test_allowed_transitions_are_filtered_by_role[laboratorio]` | Laboratorio, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU04-13 | HU-04 | `test_allowed_transitions_are_filtered_by_role[limpieza]` | Limpieza, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU04-14 | HU-04 | `test_allowed_transitions_are_filtered_by_role[mantenimiento]` | Mantenimiento, cinco estados | Lista coincide con tabla central del servicio | Pasó: lista verificada | PASÓ |
| HU05-01 | HU-05 | `test_complete_api_transition_role_matrix[administrador]` | Administrador: 25 pares origen/destino | Nueve transiciones válidas 200; 16 pares inexistentes/incluido mismo estado 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-02 | HU-05 | `test_complete_api_transition_role_matrix[medico]` | Médico: 25 pares origen/destino | Cinco permitidas 200, cuatro válidas no autorizadas 403 y 16 inválidas 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-03 | HU-05 | `test_complete_api_transition_role_matrix[enfermeria]` | Enfermería: 25 pares origen/destino | Dos permitidas 200, siete válidas no autorizadas 403 y 16 inválidas 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-04 | HU-05 | `test_complete_api_transition_role_matrix[laboratorio]` | Laboratorio: 25 pares origen/destino | Nueve válidas no autorizadas 403 y 16 inválidas 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-05 | HU-05 | `test_complete_api_transition_role_matrix[limpieza]` | Limpieza: 25 pares origen/destino | Dos permitidas 200, siete válidas no autorizadas 403 y 16 inválidas 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-06 | HU-05 | `test_complete_api_transition_role_matrix[mantenimiento]` | Mantenimiento: 25 pares origen/destino | Dos permitidas 200, siete válidas no autorizadas 403 y 16 inválidas 400 | Pasó: 25 respuestas coincidieron | PASÓ |
| HU05-07 | HU-05 | `test_same_status_and_unknown_transition_return_400_without_new_log` | Estado disponible a disponible y disponible a en limpieza | HTTP 400 en ambos; sin nuevos logs | Pasó: códigos, estado y conteo verificados | PASÓ |
| HU05-08 | HU-05 | `test_inactive_bed_rejects_status_change` | Cama inactiva, solicitud de pasar a ocupada | HTTP 400; cama permanece inactiva y con el estado original; sin log | Pasó: respuesta y persistencia verificadas | PASÓ |
| HU05-09 | HU-05 | `test_generic_bed_write_rejects_status_and_activation_fields[status-put]` | PUT administrativo incluyendo `status` | HTTP 400; estado no cambia | Pasó: HTTP 400 y estado verificado | PASÓ |
| HU05-10 | HU-05 | `test_generic_bed_write_rejects_status_and_activation_fields[is_active-put]` | PUT administrativo incluyendo `is_active` | HTTP 400; activación no cambia | Pasó: HTTP 400 y activación verificada | PASÓ |
| HU05-11 | HU-05 | `test_generic_bed_write_rejects_status_and_activation_fields[status-patch]` | PATCH administrativo incluyendo `status` | HTTP 400; estado no cambia | Pasó: HTTP 400 y estado verificado | PASÓ |
| HU05-12 | HU-05 | `test_generic_bed_write_rejects_status_and_activation_fields[is_active-patch]` | PATCH administrativo incluyendo `is_active` | HTTP 400; activación no cambia | Pasó: HTTP 400 y activación verificada | PASÓ |
| HU05-13 | HU-05 | `test_status_change_records_actor_time_and_comment` | Administrador cambia disponible a ocupada; enfermería cambia ocupada a limpieza | Dos logs con estados, actor, comentario y fecha/hora correspondientes | Pasó: ambos logs verificados | PASÓ |
| HU05-14 | HU-05 | `test_role_forbidden_transition_returns_403` | Enfermería intenta disponible a reservada | HTTP 403; sin log | Pasó: HTTP 403 y sin log | PASÓ |
| HU06-01 | HU-06 | `test_history_is_admin_only[administrador]` | Administrador consulta historial con un registro | HTTP 200; actor y fecha aparecen en respuesta | Pasó: contenido verificado | PASÓ |
| HU06-02 | HU-06 | `test_history_is_admin_only[medico]` | Médico consulta historial | HTTP 403 | Pasó: HTTP 403 | PASÓ |
| HU06-03 | HU-06 | `test_history_is_admin_only[enfermeria]` | Enfermería consulta historial | HTTP 403 | Pasó: HTTP 403 | PASÓ |
| HU06-04 | HU-06 | `test_history_is_admin_only[laboratorio]` | Laboratorio consulta historial | HTTP 403 | Pasó: HTTP 403 | PASÓ |
| HU06-05 | HU-06 | `test_history_is_admin_only[limpieza]` | Limpieza consulta historial | HTTP 403 | Pasó: HTTP 403 | PASÓ |
| HU06-06 | HU-06 | `test_history_is_admin_only[mantenimiento]` | Mantenimiento consulta historial | HTTP 403 | Pasó: HTTP 403 | PASÓ |
