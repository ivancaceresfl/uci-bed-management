# Evidencia de pruebas backend — Sprint 1 (HU-01 y HU-02)

## Resultado de ejecución

- Ejecución inicial: 24 pruebas aprobadas, 0 fallidas.
- Ejecución después de ampliar la cobertura: 33 pruebas aprobadas, 0 fallidas.
- Se agregaron 5 funciones de prueba (10 casos ejecutados al expandir la parametrización).
- No se modificó código de producción ni se detectaron errores de producción en los casos revisados.
- Los criterios de Sprint 1 relativos a camas quedan fuera del alcance de esta evidencia.

## Matriz de criterios de aceptación

| Criterio | Prueba(s) que lo cubren | Estado |
|---|---|---|
| HU-01 (backlog): registrar, editar y desactivar usuarios | `test_admin_can_create_user_with_required_role_and_hashed_password`; `test_admin_can_edit_user_details_through_put_and_patch`; `test_admin_can_deactivate_another_user` | Cubierto |
| HU-02 (backlog): asignar roles y restringir funcionalidades según el rol | `test_admin_can_assign_another_users_role_through_generic_edit[put]`; `test_admin_cannot_assign_unknown_role`; `test_role_choices_are_authenticated_and_use_shared_enum`; `test_non_admin_roles_cannot_manage_users[*]`; `test_superuser_with_non_admin_role_is_forbidden` | Cubierto |
| Sprint 1: iniciar sesión con credenciales válidas | `test_deactivated_user_cannot_login_or_use_previously_issued_tokens`; `test_access_token_stops_working_after_user_is_deactivated_via_api` | Cubierto |
| Sprint 1: rechazar credenciales incorrectas | `test_login_rejects_invalid_password` | Cubierto |
| Sprint 1: cada usuario tiene un rol específico | `test_admin_can_create_user_with_required_role_and_hashed_password`; `test_create_user_requires_valid_role`; `test_admin_cannot_create_user_without_role`; `test_admin_cannot_create_user_with_invalid_role` | Cubierto |
| Sprint 1: el administrador puede crear, editar y desactivar usuarios | `test_admin_can_create_user_with_required_role_and_hashed_password`; `test_admin_can_edit_user_details_through_put_and_patch`; `test_admin_can_deactivate_another_user` | Cubierto |
| Sprint 1: un usuario sin permisos no accede a funciones restringidas | `test_non_admin_roles_cannot_manage_users[*]`; `test_unauthenticated_user_cannot_access_user_management_operations[*]`; `test_superuser_with_non_admin_role_is_forbidden` | Cubierto |

## Casos de prueba

| ID | historia de usuario | caso de prueba | entrada | resultado esperado | resultado obtenido | estado |
|---|---|---|---|---|---|---|
| HU01-01 | HU-01 | `test_admin_can_create_user_with_required_role_and_hashed_password` | Administrador no superusuario; POST de usuario con contraseña y rol `enfermeria` | 201; usuario creado, rol asignado, contraseña con hash y sin campo `password` en respuesta | 201; hash verificado, campo no expuesto | PASÓ |
| HU01-02 | HU-01 | `test_admin_cannot_create_user_without_role` | POST con `username` y `password`, sin `role` | 400; usuario no creado | 400; usuario no creado | PASÓ |
| HU01-03 | HU-01 | `test_admin_cannot_create_user_with_invalid_role` | POST con `role: "unknown"` | 400; usuario no creado | 400; usuario no creado | PASÓ |
| HU01-04 | HU-01 | `test_non_admin_roles_cannot_manage_users[medico]` | Rol `medico`; listar, crear, ver, editar con PUT/PATCH y desactivar | 403 en las seis operaciones | Seis respuestas 403 | PASÓ |
| HU01-05 | HU-01 | `test_non_admin_roles_cannot_manage_users[enfermeria]` | Rol `enfermeria`; listar, crear, ver, editar con PUT/PATCH y desactivar | 403 en las seis operaciones | Seis respuestas 403 | PASÓ |
| HU01-06 | HU-01 | `test_non_admin_roles_cannot_manage_users[laboratorio]` | Rol `laboratorio`; listar, crear, ver, editar con PUT/PATCH y desactivar | 403 en las seis operaciones | Seis respuestas 403 | PASÓ |
| HU01-07 | HU-01 | `test_non_admin_roles_cannot_manage_users[limpieza]` | Rol `limpieza`; listar, crear, ver, editar con PUT/PATCH y desactivar | 403 en las seis operaciones | Seis respuestas 403 | PASÓ |
| HU01-08 | HU-01 | `test_non_admin_roles_cannot_manage_users[mantenimiento]` | Rol `mantenimiento`; listar, crear, ver, editar con PUT/PATCH y desactivar | 403 en las seis operaciones | Seis respuestas 403 | PASÓ |
| HU01-09 | HU-01 | `test_superuser_with_non_admin_role_is_forbidden` | `is_superuser=True`, rol `medico`; listar usuarios | 403 | 403 | PASÓ |
| HU01-10 | HU-01 | `test_unauthenticated_user_cannot_manage_users` | Sin autenticación; listar usuarios | 401 | 401 | PASÓ |
| HU01-11 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[get-list]` | Sin autenticación; GET colección | 401 | 401 | PASÓ |
| HU01-12 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[post-create]` | Sin autenticación; POST colección | 401 | 401 | PASÓ |
| HU01-13 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[get-view]` | Sin autenticación; GET detalle | 401 | 401 | PASÓ |
| HU01-14 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[put-edit]` | Sin autenticación; PUT detalle | 401 | 401 | PASÓ |
| HU01-15 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[patch-edit]` | Sin autenticación; PATCH detalle | 401 | 401 | PASÓ |
| HU01-16 | HU-01 | `test_unauthenticated_user_cannot_access_user_management_operations[post-deactivate]` | Sin autenticación; POST acción `deactivate` | 401 | 401 | PASÓ |
| HU01-17 | HU-01 | `test_password_is_not_returned_by_user_management_responses` | Crear, obtener/renovar token, listar, ver, editar con PUT/PATCH y desactivar; contraseña ficticia | Contraseña almacenada con hash; ninguna respuesta expone el campo ni el texto de la contraseña | Hash verificado; respuestas de usuarios y tokens verificadas, no expuesta | PASÓ |
| HU01-18 | HU-01 | `test_user_cannot_deactivate_self` | Administrador solicita desactivar su propia cuenta | 400; cuenta continúa activa | 400; cuenta activa | PASÓ |
| HU01-19 | HU-01 | `test_admin_can_deactivate_another_user` | Administrador desactiva otro usuario | 200; cuenta queda inactiva, permanece en base de datos y no expone contraseña | 200; cuenta inactiva y persistente | PASÓ |
| HU01-20 | HU-01 | `test_user_cannot_be_deleted` | Administrador envía DELETE al detalle | 405; registro permanece | 405; registro permanece | PASÓ |
| HU01-21 | HU-01 | `test_deactivated_user_cannot_login_or_use_previously_issued_tokens` | Obtener token y luego marcar al usuario inactivo | Token, refresh y nuevo login rechazados | 401 en las tres operaciones tras desactivar | PASÓ |
| HU01-22 | HU-01 | `test_access_token_stops_working_after_user_is_deactivated_via_api` | Obtener token, desactivar por endpoint y reutilizar el token | Token funciona antes; tras desactivación, endpoint autenticado responde 401; usuario no se borra | 200 antes, 200 al desactivar, 401 después; registro persiste | PASÓ |
| HU01-23 | HU-01 | `test_login_rejects_invalid_password` | Usuario existente y contraseña incorrecta | 401 | 401 | PASÓ |
| HU01-24 | HU-01 | `test_admin_can_edit_user_details_through_put_and_patch` | PUT actualiza nombre, apellido y correo; PATCH cambia el nombre | 200 en ambos métodos; cambios persisten | 200 en ambos; campos verificados después de guardar | PASÓ |
| HU02-01 | HU-02 | `test_admin_cannot_demote_self_through_generic_edit[patch]` | Administrador intenta cambiar su rol con PATCH | 400; conserva rol administrador | 400; conserva rol administrador | PASÓ |
| HU02-02 | HU-02 | `test_admin_cannot_demote_self_through_generic_edit[put]` | Administrador intenta cambiar su rol con PUT | 400; conserva rol administrador | 400; conserva rol administrador | PASÓ |
| HU02-03 | HU-02 | `test_admin_can_assign_another_users_role_through_generic_edit[patch]` | Administrador asigna `limpieza` a otro usuario con PATCH | 200; rol actualizado | 200; rol `limpieza` | PASÓ |
| HU02-04 | HU-02 | `test_admin_can_assign_another_users_role_through_generic_edit[put]` | Administrador asigna `limpieza` a otro usuario con PUT | 200; rol actualizado | 200; rol `limpieza` | PASÓ |
| HU02-05 | HU-02 | `test_admin_cannot_assign_unknown_role` | Administrador intenta asignar `unknown` con PATCH | 400; rol no cambia | 400; rol no cambia | PASÓ |
| HU02-06 | HU-02 | `test_role_choices_are_authenticated_and_use_shared_enum` | GET `/roles/` sin sesión y luego autenticado | 401 sin sesión; 200 autenticado con los seis valores válidos | 401 y luego 200; valores coinciden con `UserRole` | PASÓ |
| HU02-07 | HU-02 | `test_create_user_requires_valid_role` | `create_user` sin rol y con rol `unknown` | Ambas entradas rechazadas con `ValueError` | Ambas rechazadas | PASÓ |
| HU02-08 | HU-02 | `test_create_superuser_always_uses_administrator_role` | `createsuperuser` sin indicar rol | Usuario queda con rol `administrador` y banderas de superusuario/staff activas | Rol y banderas verificados | PASÓ |
| HU02-09 | HU-02 | `test_create_superuser_rejects_non_administrator_role` | `createsuperuser` con rol `medico` | Rechazo con `ValueError` | Rechazado con `ValueError` | PASÓ |
| S1-01 | Sprint 1 (infraestructura) | `test_cors_allows_vite_origin` | OPTIONS desde `http://localhost:5173` | Se permite el origen configurado | Cabecera CORS verificada | PASÓ |
