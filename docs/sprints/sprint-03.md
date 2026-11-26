# Sprint 3: Atención clínica y laboratorio (2 semanas)

## Objetivo
Implementar indicaciones médicas y solicitudes de laboratorio para pacientes internados activos,
permitir al laboratorio gestionar muestras y resultados, y habilitar a enfermería para consultar
indicaciones y estados de solicitudes. La entrega 3A cubre HU-11, HU-12, HU-16 y HU-17; la entrega 3B
cubre HU-13 y HU-14.

## Historias de usuario
- **Entrega 3A:** HU-11, HU-12, HU-16 y HU-17 (ver `docs/backlog.md`).
- **Entrega 3B:** HU-13 y HU-14 (ver `docs/backlog.md`).

## Sprint Backlog

### Entrega 3A — Backend
- [x] S3-01 Definir y probar una consulta común de internados activos: entrada asignada, cama ocupada
  y asignación más reciente.
- [x] S3-02 Crear `apps/clinical`, choices de vías, modelo MedicationOrder e historial inmutable.
- [x] S3-03 Implementar alta, consulta, suspensión explícita, validaciones y permisos clínicos.
- [x] S3-04 Implementar `GET /api/clinical/beds/{bed_id}/`, con `404` si no hay paciente activo,
  serializer de paciente por rol, indicaciones, solicitudes y recuento de resultados sin ver.
- [x] S3-05 Crear `apps/lab`, choices de exámenes, modelo LabRequest e historial inmutable.
- [x] S3-06 Implementar solicitud, bandeja, toma de muestra, resultado, cancelación y marcado visto.
- [x] S3-07 Aplicar permisos por acción y serializers por rol; excluir documento y motivo de ingreso
  de la bandeja, y `result_text` para enfermería.
- [x] S3-08 Crear `load_example_clinical` idempotente usando servicios existentes y datos ficticios.
- [x] S3-09 Añadir pruebas de modelos, servicios, permisos, privacidad, concurrencia, transiciones y comando.
- [x] S3-10 Registrar apps y rutas; generar migraciones iniciales de clinical y lab.

### Entrega 3A — Frontend
- [x] S3-11 Añadir enlace a la ficha clínica desde la tarjeta de cama ocupada.
- [x] S3-12 Implementar ficha por cama con indicaciones, estados de solicitudes y resultados permitidos.
- [x] S3-13 Implementar formularios de indicación y solicitud con validación y errores por campo.
- [x] S3-14 Implementar ruta `/lab`, bandeja por prioridad y formularios de toma/resultados.
- [x] S3-15 Añadir indicador de resultados nuevos y acción de marcar visto para médico.
- [x] S3-16 Verificar roles, carga, error, vacío, accesibilidad y actualización sin WebSockets.

### Entrega 3B
- [ ] S3-17 Definir el modelo, campos, validaciones y permisos de signos vitales (HU-13).
- [ ] S3-18 Implementar registro y consulta de signos vitales con trazabilidad.
- [ ] S3-19 Definir e implementar administración de medicamentos asociada a una indicación (HU-14).
- [ ] S3-20 Añadir formularios y vistas de enfermería para signos vitales y administración.
- [ ] S3-21 Cubrir validaciones, permisos, historial y flujos completos con pruebas.

## Criterios de aceptación — Entrega 3A
- Los registros clínicos nuevos requieren paciente internado activo; en caso contrario, el backend
  responde `400`.
- La ficha por cama responde `404` si no hay paciente activo y reutiliza el serializer de paciente
  de `waitlist` elegido por rol. Enfermería recibe documento enmascarado y sin datos de asignación.
- Admin y médico crean solicitudes e indicaciones y pueden suspender indicaciones. Admin, médico y
  enfermería consultan indicaciones.
- No se permite más de una indicación activa del mismo paciente, fármaco normalizado y vía.
- Los campos respetan longitudes en modelo y servicio: fármaco 120, dosis 100, frecuencia 1–24,
  notas 200, motivos de suspensión/cancelación 200 y resultado obligatorio recortado de hasta 2000.
- Enfermería consulta estados de solicitudes de todos los pacientes activos y nunca recibe
  `result_text`. Admin y médico pueden consultar resultados.
- La bandeja es exclusiva del rol laboratorio, contiene solicitudes de pacientes activos, se ordena
  urgente primero y después por antigüedad, y nunca incluye documento ni motivo de ingreso.
- Solo laboratorio toma muestras y carga resultados; admin recibe `403` en ambas acciones incluso con
  `is_superuser=True`.
- No se toma una muestra si el paciente ya no está activo; se permite completar el resultado de una
  muestra ya tomada aunque el paciente deje de estar activo.
- Las transiciones inválidas y segundos intentos responden `400`; el resultado cargado no se edita.
- Médico marca resultados vistos. `result_seen_at` es único: el primer médico que marca visto apaga
  `has_new_result` para todos.
- Los eventos inmutables de laboratorio guardan usuario, fecha y acción, sin copiar resultados ni
  notas clínicas.
- `load_example_clinical` asegura tres internados activos, crea dos indicaciones y dos solicitudes por
  paciente, usa solo datos ficticios y es idempotente. Si faltan camas, indica ejecutar
  `load_example_beds`.
- La interfaz respeta permisos y estados de carga/error; no utiliza WebSockets en este sprint.

## Criterios de aceptación — Entrega 3B
- Enfermería registra signos vitales asociados a pacientes activos con validación y trazabilidad.
- Enfermería registra administración de medicamentos asociada a una indicación válida.
- Se rechazan registros inválidos y accesos de roles no autorizados.
- Las pantallas se integran en la ficha del paciente y cuentan con pruebas funcionales.

## Fuera de alcance
Diagnóstico, notas de evolución, alta formal y notificaciones por WebSockets.
