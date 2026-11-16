---
applyTo: "frontend/**"
---
# Reglas para el frontend (React)
- Componentes funcionales con hooks. Organización por módulo en `src/features/<modulo>/`.
- Todas las llamadas a la API pasan por un cliente Axios central en `src/api/` que adjunta el token JWT.
- El token se maneja en `src/auth/`; las rutas protegidas redirigen al login si no hay sesión.
- Mostrar u ocultar opciones según el rol es solo comodidad de interfaz; la seguridad real está en el backend.
- Códigos de color de estado de cama: disponible (verde), ocupada (rojo), en_limpieza (amarillo), en_mantenimiento (naranja), reservada (azul).
- Manejar siempre estados de carga y de error en las pantallas.
- Sin dependencias nuevas sin avisar.
