# infancia-digital-segura
Proyecto Deva -Infancia Digital Segura Proyecto educativo con guías claras, señales de alerta y recursos prácticos para ayudar a familias a prevenir riesgos digitales.

## Validaciones

El proyecto incluye validaciones para el sitio estático y pruebas aisladas del
chatbot. No requieren servicios externos, no ejecutan Umami y no modifican los
archivos del sitio.

### Requisitos

- Python 3.
- Node.js 18 o posterior, para `node:test` y la comprobación de sintaxis.

### Ejecutar todas las pruebas

Desde la raíz del repositorio:

```bash
python3 tests/run_tests.py
```

La suite comprueba enlaces y recursos locales, IDs duplicados, SEO básico,
canonicals, sitemap, `robots.txt`, navegación activa, atributos básicos de
accesibilidad y sintaxis JavaScript. Las pruebas nativas de Node cubren las
intenciones del chatbot, entradas vacías, mensajes no reconocidos, variantes
de mayúsculas y acentos, ambigüedad y renderizado seguro del texto del usuario.

GitHub Actions ejecuta el mismo comando en cada `push` y `pull_request` desde
`.github/workflows/validate.yml`.
