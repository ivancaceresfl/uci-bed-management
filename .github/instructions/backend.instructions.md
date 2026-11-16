---
applyTo: "backend/**"
---
# Reglas para el backend (Django / DRF)
- Una app por módulo dentro de `backend/apps/`. Registrar cada app en `INSTALLED_APPS`.
- Modelos con campos `created_at` y `updated_at` (heredar del modelo base de `apps/core`).
- Vistas con `ModelViewSet` o `APIView` de DRF; serializers separados por lectura y escritura cuando haga falta.
- Cada vista declara `permission_classes` explícitas basadas en rol. Nunca dejar una vista sin permisos.
- Las reglas de negocio (transiciones de cama, priorización) viven en servicios o métodos del modelo, no en las vistas.
- Operaciones que cambian varios registros (asignar cama a paciente) dentro de `transaction.atomic()`.
- Pruebas con pytest-django en `backend/apps/<modulo>/tests/`. Cada criterio de aceptación = al menos una prueba.
- Configuración sensible solo desde variables de entorno (`os.getenv`).
