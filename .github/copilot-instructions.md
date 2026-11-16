# Proyecto: Sistema Web de Gestión Operativa y Control de Flujo de Pacientes en UCI

Proyecto de grado (UMSS). Un solo desarrollador; el tutor es el Product Owner.
Metodología: Scrum, 5 sprints de 2 semanas. La fuente de verdad está en `docs/`:
- `docs/backlog.md` (historias de usuario HU-01 a HU-22)
- `docs/sprints/sprint-XX.md` (objetivo, tareas y criterios de aceptación)
- `docs/arquitectura.md` (decisiones técnicas, roles, estados, reglas de negocio)

## Stack
- Backend: Python 3.13, Django 5.2 LTS, Django REST Framework, SimpleJWT, Django Channels + Redis (WebSockets), PostgreSQL 16.
- Frontend: React (Vite, JavaScript), React Router, Axios.
- Entorno: Docker Compose (PostgreSQL y Redis). Variables en `.env` (nunca se sube a Git).

## Estructura
- `backend/config/` configuración de Django; `backend/apps/<modulo>/` una app por módulo
  (core, accounts, beds, waitlist, clinical, lab, housekeeping, notifications, reports).
- `frontend/src/` con `api/`, `auth/`, `components/`, `features/<modulo>/`, `routes/`.

## Reglas obligatorias
1. Los permisos (RBAC) se validan SIEMPRE en el backend con clases de permisos de DRF. Ocultar botones en React no es seguridad.
2. Roles: administrador, medico, enfermeria, laboratorio, limpieza, mantenimiento.
3. Todo cambio de estado de cama se registra con usuario, estado anterior, estado nuevo y marca de tiempo.
4. Solo se permiten las transiciones de estado definidas en `docs/arquitectura.md`.
5. La clasificación de gravedad y la sugerencia del siguiente paciente son de apoyo y NO vinculantes: la decisión final es del personal de salud.
6. Solo datos ficticios (Faker). Nunca incluir datos de pacientes reales.
7. Nunca escribir secretos en el código ni en el repositorio: usar variables de entorno.
8. Trabajar una historia de usuario a la vez, con cambios pequeños y pruebas. No instalar dependencias nuevas sin avisar.
9. Código y nombres técnicos en inglés o español de forma consistente con lo existente; comentarios y mensajes de commit en español.
10. Antes de escribir código, leer los documentos de `docs/` relevantes a la tarea.
