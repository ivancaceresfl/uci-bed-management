# Pendientes de seguridad

Resultado de la revisión de seguridad del backend de HU-01 y HU-02 (Sprint 1).
Estos puntos se difieren de forma consciente; no son errores abiertos del sprint.

## Mejoras pendientes en el sistema

| Pendiente | Gravedad | Descripción | Cuándo |
|---|---|---|---|
| Limitación de intentos de login | Media | El login acepta intentos ilimitados. Aplicar rate limiting por IP y cuenta, y registrar los intentos fallidos sin guardar contraseñas. | Sprint 5 o antes de exponer el sistema a una red no confiable |
| Auditoría de operaciones de usuario | Media | No se registra quién creó, editó, cambió el rol o desactivó una cuenta, ni los valores anterior y nuevo. Crear un historial con actor, usuario afectado, operación, cambios y fecha. | Por decidir: Sprint 5 o trabajo futuro |
| Política explícita de JWT | Media | Se usan los valores por defecto de SimpleJWT: acceso de 5 minutos, refresh de 1 día, sin rotación ni lista negra. Definir duraciones y valorar rotación del refresh con lista negra. | Antes de producción |
| Notas y motivos como texto libre | Media | Las notas de solicitudes y `omit_reason`, así como los motivos de suspensión/cancelación, son texto libre sin saneamiento automático; valorar catálogos de indicaciones y motivos categorizados para reducir la inclusión accidental de datos personales o clínicos. | Antes de producción |
| Nota libre de mantenimiento | Media | La bandeja de mantenimiento muestra una nota libre de hasta 200 caracteres procedente del comentario de transición. La interfaz advierte que no se incluyan nombres ni documentos y la bandeja de limpieza no recibe esta nota; valorar sustituirla por categorías de falla para reducir la exposición accidental de datos personales o clínicos. | Antes de producción |
| Datos operativos tras el egreso | Media | Las indicaciones activas y solicitudes de laboratorio pendientes no se cancelan automáticamente al egresar al paciente. Los endpoints de datos clínicos deben seguir filtrando por paciente internado activo; definir en una historia futura su cierre/cancelación explícita y su tratamiento histórico. | Sprint 5 o antes de producción |
| Forzado administrativo de tareas | Media | El administrador solo consulta tareas y no puede cerrar tareas de limpieza o mantenimiento mediante `change-status`. Si producción necesita una excepción de emergencia, diseñar una acción separada que exija justificación, autorización explícita y auditoría del actor, motivo, tarea y estados anterior/nuevo; nunca concederla por `is_staff` o `is_superuser`. | Antes de producción |
| Coherencia de estado y asignación en waitlist | Media | Los CHECK de waitlist no expresan toda la coherencia entre el estado de la entrada y sus campos de asignación. Preparar una migración futura que admita correctamente entradas egresadas con su asignación histórica y valide los demás estados, tras revisar datos existentes. | Antes de producción |
| Cierre operativo al egresar | Media | El egreso no cancela indicaciones activas ni solicitudes de laboratorio pendientes. Definir cierre explícito y trazable de ambos tipos, conservando el historial y evitando que vuelvan a mostrarse como trabajo pendiente. | Antes de producción |
| Alertas clínicas programadas | Media | Las alertas por dosis atrasadas y signos vitales fuera de rango no forman parte de HU-20. Requieren definir reglas clínicas validadas y un planificador fiable, con trazabilidad y manejo de fallos antes de habilitarlas. | Historia futura; antes de producción si se requieren |
| Notificaciones fuera de la aplicación | Media | HU-20 solo notifica dentro de la aplicación mediante WebSocket y API. Correo, SMS, móvil u otros canales requieren un diseño separado de privacidad, consentimiento, seguridad y disponibilidad. | Fuera de alcance; reevaluar antes de producción |
| Preferencias de notificación por usuario | Baja | Los destinatarios se determinan por rol y no existen preferencias individuales de eventos o canales. Añadir preferencias requiere definir valores seguros por defecto y no debe silenciar alertas operativas obligatorias. | Futuro |
| Límite de conexiones WebSocket entre procesos | Media | El máximo de tres conexiones por usuario se gestiona en el proceso que acepta las conexiones; con varios workers, el límite no es global. Para despliegues multiproceso se requiere un almacén compartido y actualización atómica de cupos. | Antes de escalar a varios workers |
| Ticket WebSocket en la URL | Media | El ticket de un solo uso aparece en el query string y podría registrarse en proxies o balanceadores. Usar WSS, redactar el parámetro `ticket` en esos registros y valorar su traslado a un subprotocolo WebSocket compatible. | Antes de producción |
| Purga de notificaciones y tickets | Media | `purge_notifications` es manual; sin operación programada las notificaciones y tickets pueden acumularse indefinidamente. Programar su ejecución periódica y supervisar su resultado. | Antes de producción |
| Formato de código de cama en base de datos | Baja | El formato `^[A-Z0-9][A-Z0-9-]{0,19}$` se valida en los servicios, pero no existe una restricción `CHECK` equivalente en la base. Añadirla con una migración después de revisar/corregir códigos históricos. | Migración futura |
| Advertencias de Daphne y Python 3.14 | Baja | La versión instalada de Daphne usa políticas y configuración del bucle de eventos de asyncio que Python 3.14 marca como deprecadas. Revisar y actualizar Daphne cuando haya una versión compatible que elimine estas advertencias; no ocultarlas globalmente. | Al actualizar Daphne o antes de adoptar Python 3.16 |
| Reutilización de cama en notificaciones de ficha | Media | Las notificaciones de resultado e indicación enlazan a la ficha por `bed_id`. Si la cama se reutiliza antes de abrir el enlace, la ficha muestra al paciente actual, no necesariamente al relacionado con el evento. El mensaje solo incluye código de cama y no datos personales; revisar una ruta segura de contexto antes de producción. | Revisar antes de producción |
| Fechas ingenuas en helpers de fecha/hora | Baja | `current_shift_window` y las funciones de tiempo de `nursing` rechazan explícitamente datetimes ingenuos. Auditar los helpers restantes del proyecto y extender la misma regla de forma consistente. | Antes de producción |
| Eco del resultado en respuesta de carga | Baja | La respuesta de carga devuelve `result_text` al rol laboratorio como confirmación, aunque ese rol no puede consultarlo luego. Valorar quitar el texto de la respuesta y devolver solo estado/identificador. | Antes de producción |
| Validadores de contraseña fuera de la API | Baja | El manager no aplica los validadores de contraseña al crear usuarios fuera del flujo de la API (por ejemplo, desde la consola). | Opcional |
| Reglas de cama a nivel de modelo | Baja | `Bed.save()` y las actualizaciones masivas del ORM pueden saltarse el servicio central; mitigado porque la API y los servicios son el único camino previsto. Valorar una protección en el modelo si el proyecto crece. | Si el proyecto crece |

## Ajustes pendientes para producción

El proyecto se ejecuta en un entorno de desarrollo local. Antes de un despliegue real hay que cambiar:

- Configurar explícitamente `DEBUG = False` y `ALLOWED_HOSTS` con los dominios reales antes de
  desplegar; los valores actuales son solo para desarrollo.
- Servir todo por HTTPS: redirección a HTTPS, HSTS y cookies `Secure` (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`).
- CORS: reemplazar `http://localhost:5173` por los orígenes HTTPS exactos del frontend, sin comodines.
- Generar una `DJANGO_SECRET_KEY` única por entorno y no reutilizar la de desarrollo.
- Ejecutar `python manage.py check --deploy` y corregir sus advertencias.
- Usar un servidor de producción (ASGI/WSGI) en lugar de `runserver`.

## Corregido en el Sprint 1

- Panel `/admin/` de Django retirado: no aplicaba el RBAC por rol.
- Errores del refresh de token unificados: ya no distinguen entre usuario inexistente e inactivo.
- Clave secreta de la plantilla `.env.example` reemplazada por un texto de ejemplo y rotada en `.env`.