# Sprint 2: Lista de espera y asignación de pacientes (2 semanas)

## Objetivo
Implementar el registro y la priorización de pacientes ficticios en lista de espera, y permitir asignar
una cama disponible de forma segura y trazable. La sugerencia de prioridad es solo de apoyo; la decisión
final corresponde al personal de salud.

## Historias de usuario
HU-07, HU-08, HU-09 y HU-10 (ver `docs/backlog.md`).

## Sprint Backlog
- [x] T-01 Crear la aplicación `waitlist`, los modelos de entradas e historial y sus migraciones.
- [x] T-02 Implementar permisos por rol para consultar, registrar, clasificar, asignar, cancelar y consultar historial.
- [x] T-03 Implementar servicios y endpoints de lista, alta, cambio explícito de gravedad, asignación y cancelación.
- [x] T-04 Ordenar en el servidor por gravedad y antigüedad, e identificar la primera entrada en espera como sugerida.
- [x] T-05 Asignar camas disponibles con bloqueo de entrada y cama, transacción atómica y uso del servicio central de camas.
- [x] T-06 Registrar un historial inmutable por API de altas, cambios de gravedad, asignaciones y cancelaciones.
- [x] T-07 Crear un comando idempotente para cargar datos de ejemplo exclusivamente ficticios.
- [x] T-08 Cubrir modelos, servicios, endpoints, permisos, concurrencia y errores con pruebas funcionales.
- [x] T-09 Implementar la pantalla de lista de espera con orden del servidor, gravedad, tiempo de espera y consulta periódica.
- [x] T-10 Añadir alta, cambio explícito de gravedad, cancelación con motivo y asignación de cama desde la interfaz.
- [x] T-11 Integrar el indicador de pacientes en espera en el tablero y verificar los flujos completos.

## Criterios de aceptación
- Administrador y médico pueden registrar y clasificar entradas; administrador, médico y enfermería pueden consultar la lista; los demás roles reciben 403. El historial es solo para administrador. Los permisos se determinan por `role`, no por `is_staff` ni `is_superuser`.
- Una entrada registra nombre, documento normalizado, edad, motivo y gravedad. El documento es único entre entradas en estado `en_espera`; una entrada cancelada no impide un nuevo registro con el mismo documento.
- Cambiar la gravedad es una acción explícita y solo se permite para entradas en espera.
- El listado devuelve por defecto entradas en espera y permite filtrar por `status=asignado`, `status=cancelado` o `status=en_espera`.
- El servidor ordena las entradas en espera por gravedad (crítico, urgente, estable) y luego por mayor tiempo de espera. Solo la primera se marca `suggested: true`; la sugerencia no es vinculante.
- La asignación solo se permite sobre una entrada en espera y una cama activa en estado disponible. Cama inactiva, cama en otro estado o entrada en otro estado se rechazan con 400.
- La asignación bloquea la entrada y la cama en un orden consistente, cambia la cama a ocupada mediante el servicio central de transiciones y actualiza la entrada dentro de una transacción atómica. Ante un error, no quedan cambios parciales. Cada transición de cama conserva su historial.
- Cancelar requiere un motivo, conserva la entrada y genera un evento de historial.
- El historial registra usuario, fecha y detalle para altas, cambios de gravedad, asignaciones y cancelaciones; no se puede editar ni borrar mediante la API.
- El serializer de camas solo incluye `occupant_severity` para administrador, médico y enfermería, únicamente en camas ocupadas y tomando la asignación más reciente; no expone datos personales.
- La interfaz muestra pills de gravedad con texto y colores (Crítico `#FB7185`, Urgente `#FB923C`, Estable `#2DD4BF`), tiempo de espera, formulario de alta, acciones de cambio/cancelación/asignación, camas disponibles e indicador de espera; actualiza mediante consulta periódica y no usa WebSockets en este sprint.
- Las pruebas y los datos de ejemplo usan exclusivamente datos ficticios; el comando de carga es idempotente.
