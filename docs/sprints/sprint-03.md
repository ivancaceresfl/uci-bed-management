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
- [ ] S3-11 Añadir enlace a la ficha clínica desde la tarjeta de cama ocupada.
- [ ] S3-12 Implementar ficha por cama con indicaciones, estados de solicitudes y resultados permitidos.
- [ ] S3-13 Implementar formularios de indicación y solicitud con validación y errores por campo.
- [ ] S3-14 Implementar ruta `/lab`, bandeja por prioridad y formularios de toma/resultados.
- [ ] S3-15 Añadir indicador de resultados nuevos y acción de marcar visto para médico.
- [ ] S3-16 Verificar roles, carga, error, vacío, accesibilidad y actualización sin WebSockets.

### Entrega 3B
- [ ] S3-17 Crear `apps/nursing` y los modelos inmutables de signos vitales y administración.
- [ ] S3-18 Añadir restricciones de base de datos, validaciones de servicio y permisos por rol.
- [ ] S3-19 Implementar consulta de vitales e historial para ficha, con serializer por rol.
- [ ] S3-20 Implementar cálculo de dosis y checklist de turno con `America/La_Paz`.
- [ ] S3-21 Implementar administración/omisión transaccional, concurrencia e idempotencia por dosis.
- [ ] S3-22 Registrar la app, rutas y migración inicial de `nursing`.
- [ ] S3-23 Extender `load_example_clinical` con vitales idempotentes solo para pacientes `EJ-`.
- [ ] S3-24 Cubrir permisos, límites/modelo/SQL, ventanas, turnos, rollback, concurrencia y comando.
- [ ] S3-25 Integrar sección de signos vitales e historial en la ficha; captura solo para enfermería.
- [ ] S3-26 Crear la vista protegida del checklist con el turno actual y dosis atrasadas.
- [ ] S3-27 Añadir administración y omisión desde ficha o checklist, con validación y estados de envío.
- [ ] S3-28 Verificar permisos visuales, carga/error/vacío, accesibilidad y ancho tablet.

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
- Solo enfermería registra; enfermería, médico y administrador consultan. Los permisos dependen de
  `role`, no de `is_staff` ni de `is_superuser`.
- Los signos vitales cumplen límites y coherencia en servicio y base de datos; la fecha/hora la fija
  el servidor y los registros son inmutables.
- Una administración solo corresponde a una dosis calculada de una indicación activa y paciente
  activo. La dosis se calcula desde `start_at + k * frequency_hours`, con `k >= 0`.
- Cada dosis tiene una única administración por indicación y `scheduled_for`. Un intento simultáneo
  duplicado responde `400` y no deja cambios parciales.
- El checklist muestra el turno actual en `America/La_Paz` y las dosis atrasadas de turnos anteriores
  dentro de las 24 horas; no muestra vencidas.
- La hora límite para registrar es desde 60 minutos antes hasta 24 horas después de `scheduled_for`.
  La hora de registro se usa como hora de administración.
- Estados de dosis: pendiente, atrasada, vencida, administrada a tiempo, administrada con retraso y
  omitida. Dosis no registradas: pendiente hasta 30 minutos después; atrasada hasta 24 horas;
  vencida después de ese límite.
- Al suspender una indicación, deja de generar dosis desde la fecha del evento de suspensión. Para
  dosis previas a la suspensión, el checklist solo muestra las ya registradas; se conservan en ficha.
- El comando de ejemplo es idempotente, usa solo pacientes con prefijo `EJ-` y crea dos registros de
  signos vitales por paciente `EJ-` que aún no tenga ninguno; no crea administraciones.
- Las pantallas se integran en la ficha y el checklist, con pruebas funcionales y accesibles.

## Fuera de alcance
Diagnóstico, notas de evolución, alta formal y notificaciones por WebSockets.
