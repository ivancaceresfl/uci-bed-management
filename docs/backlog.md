# Product Backlog

Prioridad: Alta / Media. Los sprints están en `docs/sprints/`.

| ID | Historia de usuario | Prioridad | Módulo | Sprint |
|----|---------------------|-----------|--------|--------|
| HU-01 | Como administrador, quiero registrar, editar y desactivar usuarios para controlar el acceso al sistema. | Alta | Seguridad | 1 |
| HU-02 | Como administrador, quiero asignar roles a los usuarios para restringir las funcionalidades disponibles según su responsabilidad. | Alta | Seguridad | 1 |
| HU-03 | Como administrador, quiero registrar y editar camas de UCI para mantener actualizada la disponibilidad del servicio. | Alta | Gestión de camas | 1 |
| HU-04 | Como personal autorizado, quiero visualizar un tablero de camas para identificar rápidamente su estado actual. | Alta | Gestión de camas | 1 |
| HU-05 | Como personal autorizado, quiero actualizar el estado de una cama para reflejar su disponibilidad real. | Alta | Gestión de camas | 1 |
| HU-06 | Como administrador, quiero consultar el historial de cambios de una cama para conocer quién realizó cada actualización y cuándo. | Alta | Gestión de camas | 1 |
| HU-07 | Como personal de admisión o médico, quiero registrar pacientes en lista de espera para gestionar su ingreso a UCI. | Alta | Lista de espera | 2 |
| HU-08 | Como personal de salud, quiero clasificar a los pacientes en espera según su gravedad para priorizar su atención. | Alta | Lista de espera | 2 |
| HU-09 | Como personal de salud, quiero que la lista de espera se ordene automáticamente por gravedad y tiempo de espera. | Alta | Lista de espera | 2 |
| HU-10 | Como médico, quiero asignar una cama disponible a un paciente en espera para formalizar su ingreso a UCI. | Alta | Gestión de camas | 2 |
| HU-11 | Como médico, quiero registrar indicaciones médicas para que el personal de enfermería conozca el tratamiento del paciente. | Alta | Módulo médico | 3 |
| HU-12 | Como médico, quiero solicitar exámenes de laboratorio para el diagnóstico y seguimiento del paciente. | Alta | Laboratorio | 3 |
| HU-13 | Como personal de enfermería, quiero registrar signos vitales para mantener un seguimiento del estado del paciente. | Alta | Enfermería | 3 |
| HU-14 | Como personal de enfermería, quiero registrar la administración de medicamentos para dar cumplimiento a las indicaciones médicas. | Alta | Enfermería | 3 |
| HU-15 | Como personal de enfermería, quiero solicitar la limpieza de una cama cuando el paciente sea dado de alta o trasladado. | Alta | Limpieza | 4 |
| HU-16 | Como personal de laboratorio, quiero visualizar las solicitudes de exámenes pendientes para gestionar su atención. | Alta | Laboratorio | 3 |
| HU-17 | Como personal de laboratorio, quiero registrar la toma de muestra y cargar los resultados para informar al médico tratante. | Alta | Laboratorio | 3 |
| HU-18 | Como personal de limpieza o mantenimiento, quiero visualizar las camas pendientes de limpieza o mantenimiento. | Alta | Limpieza y mantenimiento | 4 |
| HU-19 | Como personal de limpieza o mantenimiento, quiero actualizar el estado de una cama al finalizar la limpieza o reparación. | Alta | Limpieza y mantenimiento | 4 |
| HU-20 | Como usuario del sistema, quiero recibir notificaciones en tiempo real sobre eventos relevantes para mi rol. | Alta | Notificaciones | 4 |
| HU-21 | Como administrador, quiero visualizar indicadores de ocupación, tiempos de espera y respuesta operativa. | Media | Reportes | 5 |
| HU-22 | Como administrador, quiero generar reportes de gestión para apoyar la toma de decisiones operativas. | Media | Reportes | 5 |

## Definition of Done
- Implementada en backend y frontend e integrada con la API REST.
- Acceso restringido según el rol del usuario.
- Probada mediante casos de prueba funcionales y errores corregidos.
- Verificada en el entorno de desarrollo y código registrado en Git.
- Genera o actualiza correctamente la información en la base de datos.
- Revisada y aceptada por el Product Owner.
