---
applyTo: "frontend/**"
---
# Reglas para el frontend (React)
- Componentes funcionales con hooks. Organización por módulo en `src/features/<modulo>/`.
- Todas las llamadas a la API pasan por un cliente Axios central en `src/api/` que adjunta el token JWT.
- El token se maneja en `src/auth/`; las rutas protegidas redirigen al login si no hay sesión.
- Mostrar u ocultar opciones según el rol es solo comodidad de interfaz; la seguridad real está en el backend.
- Manejar siempre estados de carga y de error en las pantallas.
- Sin dependencias nuevas sin avisar.

## Estilo visual: "Centro de mando moderno" (tema oscuro con efecto vidrio)
- Los colores, fuentes, radios y superficies viven como variables CSS globales; no escribir colores sueltos en los componentes.
- Colores de estado de cama (variable --s): ocupada #60A5FA (azul), disponible #34D399 (verde), en_limpieza #FBBF24 (amarillo), reservada #A78BFA (violeta), en_mantenimiento #F87171 (rojo). Etiquetas en pantalla: Ocupada, Libre, Limpieza, Reservada, Mantenimiento. Los colores y etiquetas se definen solo en `bedPresentation.js`.
- El estado siempre se muestra también con texto, nunca solo con color.
- Superficies de vidrio con la clase `.glass`; si el navegador no soporta `backdrop-filter`, usar fondo sólido #111B2E.
- Botón primario con degradado de acento (#3B82F6 a #06B6D4), alto mínimo 44px.
- Accesibilidad: contraste suficiente sobre fondo oscuro, objetivos táctiles de al menos 44px, foco visible, navegación por teclado y respetar `prefers-reduced-motion`.
- No cargar fuentes, íconos ni scripts desde internet (sin CDN). Fuente: Inter si está instalada, con respaldo Arial.
- Las acciones de cambio de estado salen de `allowed_transitions` del backend; el frontend no tiene su propia tabla de transiciones.
