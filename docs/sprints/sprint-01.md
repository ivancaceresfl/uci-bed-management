# Sprint 1: Autenticación, roles y gestión de camas (2 semanas)

## Objetivo
Implementar la base de seguridad del sistema y el módulo de gestión de camas: autenticación de usuarios,
asignación de roles, registro de camas y visualización de su estado en un tablero interactivo.

## Historias de usuario
HU-01, HU-02, HU-03, HU-04, HU-05, HU-06 (ver `docs/backlog.md`).

## Sprint Backlog
- [x] T-01 Configurar el proyecto Django y crear la aplicación backend.
- [x] T-02 Configurar PostgreSQL y establecer la conexión con Django.
- [x] T-03 Crear los modelos de usuario, rol y permiso.
- [x] T-04 Implementar autenticación mediante JWT.
- [x] T-05 Implementar endpoints de gestión de usuarios y roles.
- [x] T-06 Crear el modelo de cama y sus estados.
- [x] T-07 Implementar endpoints para registrar, editar y consultar camas.
- [x] T-08 Implementar el historial de cambios de estado de cama.
- [x] T-09 Configurar el proyecto React.
- [x] T-10 Implementar el inicio de sesión y cierre de sesión.
- [x] T-11 Implementar el tablero de camas con códigos de color.
- [x] T-12 Implementar la actualización de estado de cama.
- [x] T-13 Realizar pruebas funcionales del módulo de camas.
- [x] T-14 Realizar pruebas de control de acceso por roles (usuarios y camas).
- [x] T-15 (adicional) Reactivación de usuarios (endpoint y botón en la interfaz).
- [x] T-16 (adicional) Rediseño visual "Centro de mando" del frontend (tokens, menú, cabecera, indicadores y pantallas existentes).

## Criterios de aceptación
- El usuario puede iniciar sesión con credenciales válidas.
- El sistema rechaza el acceso con credenciales incorrectas.
- Cada usuario tiene asignado un rol específico.
- El administrador puede crear, editar y desactivar usuarios.
- El administrador puede registrar y editar camas.
- El tablero muestra el estado actual de cada cama.
- El personal autorizado puede cambiar el estado de una cama.
- Cada cambio de estado registra usuario, fecha y hora.
- Un usuario sin permisos no puede acceder a funcionalidades restringidas.

## Incremento esperado
Autenticación JWT, gestión de usuarios y roles, RBAC, modelo de camas con sus 5 estados,
tablero interactivo, historial de cambios con trazabilidad y pruebas funcionales del módulo de camas.
