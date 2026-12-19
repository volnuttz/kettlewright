# El stack Python de Kettlewright: dónde se va el tiempo y qué alternativas hay

Fecha: 2026-12-19. Rama: `claude/wonderful-lovelace-p32suc` (solo en el fork). Sustituye a los experimentos con
Bun, que se descartaron.

**Pregunta:** dentro del ecosistema Python, ¿qué módulos o alternativas mejorarían Kettlewright, aunque haga
falta un refactor grande?

**Respuesta corta:** el stack (Flask + Jinja + HTMX + Alpine + Socket.IO/gevent + SQLAlchemy) **no es el cuello
de botella**:
- La base de datos tarda menos de 1 ms por página.
- Cambiar la versión de Python o el servidor WSGI no mejora nada medible.
- Cambiar de framework (Quart, Litestar, FastAPI, Django) costaría meses y no ataca la causa.

El tiempo se va en código de la app que corre durante el render: sanitizar HTML con **bleach** (un tercio de la
página de grupo), traducciones y algunas funciones de vista. Las ganancias grandes salen de cambios pequeños
dentro del stack actual:

| Cambio | Esfuerzo | Efecto medido |
|---|---|---|
| **nh3** en lugar de bleach, más caché del markdown | 1 día | −30 a −42 % del tiempo de servidor por página; los 1.865 tests pasan |
| **Import map + `modulepreload`** generados por Flask (JS versionado sin bundler) | 2-3 días | Visitas repetidas a 80 ms RTT: ~940 → ~300 ms. Con HTTP/2, también en frío: ~1050 → ~420-560 ms |
| **`WORKERS` ≥ 2** (hoy 1 por defecto) | configuración | Escala casi lineal con los núcleos (62 → 250 req/s con 4) |
| **WhiteNoise** para estáticos | 1 día | 4,7× más peticiones estáticas por worker |
| **Dart Sass** (`sass-embedded`, pip) en lugar de libsass (discontinuado) | 1-2 días + revisión visual | Compila todo sin errores; la salida cambia en detalles |

## 0. Implementado (commits en esta rama)

Cuatro commits, cada uno con sus tests. Pasan los 1.879 tests de Python, los 297 de JS, ruff y mypy:

| Commit | Cambio |
|---|---|
| `e02465d` | nh3 en lugar de bleach.clean, con la misma salida (saltos de línea por bloque quitado, enlaces sin dirección como texto, `example.com` sigue siendo enlace). Caché acotada del render (2048 textos < 8 KB) |
| `09fa277` | `known_entries` una vez por petición (en `g`), invalidado en flush, commit, rollback o UPDATE directo |
| `893e99b` | `generator_labels()` una vez por idioma, sistema y archivo del Marketplace (1,1 ms → 0,01 ms por página) |
| `90773a4` | Módulos JS versionados, con import map y `modulepreload` (0,2-0,3 ms y ~1,5 KB gzip por página) |

Comparé la salida de nh3 con la de bleach en 6.765 textos (base de datos de desarrollo y literales de los
tests). Solo cambia en HTML roto: una etiqueta sin cerrar al final del texto, que bleach mostraba como texto y nh3
quita, y `<template>`, cuyo contenido nh3 descarta.

Tiempo de servidor por página (cliente de test, base de desarrollo, ms):

| Página | Antes | Después |
|---|---|---|
| Grupo | 48,7 | 21-24 |
| Campaña | 35,5 | 20-22 |
| Mapa del grupo | 24,5 | 11-12 (36 → 23 consultas) |
| Personaje | 16,7 | 10-11 |

Proceso único, 320 vistas de página (8 páginas × 40 rondas): 11,2 s → **5,8 s**. RSS del worker: 148 → **138 MB**.

Navegador con 80 ms de latencia, HTTP/1.1, DOMContentLoaded en visitas repetidas (mediana de 3): grupo 1037 →
**316 ms**, campaña 946 → **306 ms**, mapa del grupo 952 → **300 ms**. Las primeras visitas no cambian en HTTP/1.1.

`smoke.py` comprueba en el navegador que cada módulo se pide una sola vez por documento, con su versión, y que
no hay errores de JS (12 páginas, dos usuarios, con `flask --debug` y con gunicorn+gevent).

Pendiente, sin código: `WORKERS` ≥ 2 con Redis, HTTP/2 en el proxy, WhiteNoise y Dart Sass.

---

## 1. Dónde se va el tiempo hoy

Medido con el cliente de pruebas de Flask, Python 3.13, base de datos sembrada (`profile_page.py`). SQL con
eventos de SQLAlchemy; Jinja descontando el SQL que se dispara dentro de las plantillas.

| Página | Total | SQL | Jinja | Resto (vista, Flask) |
|---|---|---|---|---|
| Personaje | 15,3 ms | 0,2 ms (5 consultas) | 13,0 ms | 2,1 ms |
| Grupo | 48,7 ms | 1,0 ms (46 consultas) | 28,7 ms | 19,0 ms |
| Campaña | 36,5 ms | 0,8 ms (33 consultas) | 20,1 ms | 15,5 ms |
| Mapa del grupo | 24,5 ms | 0,8 ms (37 consultas) | 9,5 ms | 14,3 ms |
| Lista de campañas | 10,8 ms | 0,4 ms (11 consultas) | 3,7 ms | 6,7 ms |
| Herramientas | 20,4 ms | 0,1 ms (3 consultas) | 9,7 ms | 10,7 ms |

La base sembrada es pequeña, así que con datos reales el SQL pesará más. Aun así, las 46 consultas de la página
de grupo no salen de las plantillas: no hay un N+1 evidente.

Qué hay dentro (cProfile, `cprof_app.py`; la página de grupo hace unas **220.000 llamadas a funciones**):
- **bleach**: 83 `clean` + 42 `linkify` por página. Cada uno parsea el HTML con html5lib. Además
  `render_content` crea un parser de mistune nuevo en cada llamada, y `render_inline` (nombres, campos cortos)
  pasa por markdown + 2 bleach + linkify aunque el texto sea "Torch". Es ~1/3 del tiempo de la página de grupo.
  bleach está deprecado por Mozilla desde 2023 (solo mantenimiento).
- **Flask-Babel**: ~850 `get_translations` y ~2.500 búsquedas de contexto por página. Estimado: 3-4 ms en la
  página de grupo.
- **`generator_labels()`** y el diccionario de etiquetas de `base.html` se recalculan en cada página.
- **Lógica de vistas**: `travel_choices`, `preload_entries`, `known_entries`, `map_projection`,
  `module_counts`. Es código propio y se optimiza caso por caso, no cambiando de stack.

## 2. Experimentos

### 2.1 nh3 en lugar de bleach (`patches/nh3-rich-content.patch`)

[nh3](https://pypi.org/project/nh3/) son los bindings de Python de *ammonia* (Rust): la misma lista blanca de
etiquetas y atributos, mucho más rápido. El parche:
- usa `nh3.clean` con el mismo filtro de atributos (y deja el texto de las etiquetas eliminadas, como bleach con
  `strip=True`);
- cachea `render_content` por (texto, referencias) con `lru_cache`, porque es una función pura;
- añade un atajo en `render_inline` para el texto sin sintaxis (la mayoría de los nombres);
- conserva `bleach.linkify` solo para el HTML heredado (`RICH_PREFIX`), porque en markdown el plugin `url` de
  mistune ya enlaza las URLs.

**Los 1.865 tests pasan** (`pytest -n 4`).

| Página | Actual | nh3 sin caché | nh3 + caché |
|---|---|---|---|
| Personaje | 16,7 ms | 12,6 ms (−25 %) | 11,7 ms (−30 %) |
| Grupo | 48,7 ms | 28,6 ms (−41 %) | 28,1 ms (−42 %) |
| Campaña | 35,5 ms | 25,4 ms (−28 %) | 23,3 ms (−34 %) |
| Mapa del grupo | 24,5 ms | 22,2 ms (−9 %) | 19,3 ms (−21 %) |

Con la caché de `generator_labels()` por idioma (`labels_cache.py`, se ahorra 1-2,5 ms) el total queda así:
grupo 47,6 → 27,4 ms (−42 %), campaña 35,9 → 21,5 (−40 %), mapa 25,0 → 17,6 (−30 %), personaje
16,6 → 10,5 (−37 %).

### 2.2 Versiones de Python

Mismas páginas y medición (media de 2 ejecuciones), con un entorno virtual por versión creado con
`uv sync --frozen`:

| Python | Grupo | Campaña | Mapa | Personaje |
|---|---|---|---|---|
| 3.11.18 | 45,9 | 33,6 | 23,9 | 17,6 |
| **3.13.18 (actual)** | 44,2 | 31,9 | 21,1 | 15,8 |
| 3.14.6 | 43,8 | 31,3 | 21,8 | 16,2 |
| 3.14.6 + JIT | 48,4 | 35,3 | 24,5 | 16,9 |
| 3.15.0b4 | 45,6 | 32,4 | 22,4 | 16,5 |
| 3.15.0b4 + JIT | 47,0 | 35,2 | 24,2 | 15,4 |

Todo está dentro del ruido (±10 %), y el JIT experimental es más lento. 3.13 está bien; subir de versión no da
nada.

### 2.3 Servidores de aplicación

autocannon con 32 conexiones, en la misma máquina de 4 núcleos (el generador de carga se lleva uno). Peticiones
por segundo:

| Servidor | Personaje | Grupo | JS estático |
|---|---|---|---|
| **gunicorn + gevent, 1 worker (actual)** | 62 | 24 | 1.400 |
| gunicorn + gevent, 4 workers | 250 | 49-69 | 4.000 |
| gunicorn gthread, 1×8 hilos | 47 | 14 | 600 |
| gunicorn gthread, 4×4 hilos | 250 | 50 | 1.000 |
| Granian (Rust) WSGI, 1 worker | 49 | 14 | 800 |
| Granian WSGI, 4 workers | 250 | 84 | 9.400 |

- Con un worker, gevent es lo mejor. El trabajo es CPU de Python, así que los hilos no ayudan.
- **Lo que escala es el número de workers**, y hoy `WORKERS` vale 1 por defecto. Con gevent y un solo worker,
  cualquier petición pesada en CPU (exportar PDF, procesar imágenes, importar una campaña) congela a todos los
  usuarios mientras dura. El cliente de Socket.IO usa solo `websocket`, así que varios workers con Redis ya
  funcionan sin sesiones *sticky*.
- Granian reparte mejor entre workers y sirve estáticos muy rápido, pero **no tiene WebSockets para apps
  WSGI**. Socket.IO dejaría de funcionar en vivo. Sirve solo si algún día se pasa a ASGI.

### 2.4 JavaScript versionado sin bundler (`patches/module-map.patch`)

Es la alternativa en Python a empaquetar con Bun. Al arrancar, Flask lee los imports de los 107 módulos de
`src/js`. En cada página HTML:
1. `url_for` versiona también los `.js` (`?v=hash`), que se cachean un año;
2. añade al import map de la página una entrada de la URL sin versión a la versionada, para cada módulo que la
   página importa directa o indirectamente. Así `./x.js` (desde otro módulo) y `url_for` acaban en la misma URL y
   el módulo se ejecuta una sola vez;
3. añade un `<link rel="modulepreload">` por cada import estático, para que el navegador pida todo el árbol a la
   vez en lugar de nivel por nivel (hoy hay hasta 7 niveles).

Coste: +8,8 KB de HTML por página (+1,3 KB comprimido). La prueba de humo pasa en 7 páginas con dos usuarios, y
`/tools/` funciona (el bundle de Bun rompía sus URLs relativas). Comprobé que ningún módulo se carga con dos URLs.
Queda fuera el iframe `maps/editor.html`, un HTML estático que no pasa por Flask.

DOMContentLoaded con 80 ms de RTT (mediana de 3), en ms, frío / caliente:

| Página | HTTP/1.1 actual | HTTP/1.1 + import map | HTTP/2 actual | HTTP/2 + import map |
|---|---|---|---|---|
| Personaje | 1050 / 941 | 1129 / **295** | 621 / 504 | **474 / 302** |
| Grupo | 1153 / 1035 | 1139 / **316** | 587 / 517 | **558 / 314** |
| Campaña | 1054 / 937 | 1071 / **302** | 970* / 504 | **816* / 303** |
| Mapa del grupo | 1056 / 940 | 1028 / **310** | 572 / 508 | **422 / 312** |

\* En esa ejecución la campaña tuvo ~490 ms de TTFB en el servidor, en ambas columnas.

Como referencia, el bundle de Bun (descartado) daba en HTTP/1.1 ~630-715 ms en frío y ~305-322 ms en caliente.

- **Las visitas repetidas**, lo más común en esta app, quedan igual que con un bundler: ~300 ms.
- En HTTP/1.1 la carga en frío no mejora, porque el navegador solo abre 6 conexiones y ese es el límite. **Con
  HTTP/2 el `modulepreload` sí funciona en frío** y mejora al bundle. HTTP/2 lo pone el proxy delante de
  gunicorn (Caddy, nginx, Cloudflare) o Granian; gunicorn solo habla HTTP/1.1.

### 2.5 WhiteNoise para estáticos

`WhiteNoise(app.wsgi_app, root='app/static', prefix='static/')` en el mismo worker gevent: JS de 1.667 a
**7.833 req/s** e icono de 1.833 a **8.000 req/s**. Dos ajustes necesarios:
- WhiteNoise sirve gzip/brotli solo si los `.gz`/`.br` ya existen: hay que precomprimir en el build de Docker
  (`python -m whitenoise.compress app/static`).
- Decide la caché inmutable por el nombre del archivo, y la app versiona con `?v=`. Hay que ajustar las cabeceras
  (o versionar en el nombre).

Con el import map quedan pocas peticiones estáticas por visita, así que esto pesa menos que 2.1 o 2.4.

### 2.6 Dart Sass en lugar de libsass

libsass está discontinuado (última versión en PyPI: 2024) y Flask-Assets no se publica desde 2023.
[`sass-embedded`](https://pypi.org/project/sass-embedded/) (pip, trae el binario de Dart Sass 1.99 en el wheel):
- compila los 13 SCSS **sin errores** (164 ms frente a 65 ms de libsass; solo pasa en el build);
- de 9.751 declaraciones comparadas, las diferencias son cosméticas (`.5` → `0.5`, hex → `hsl()`, comillas) y
  hay unas pocas reglas reagrupadas en 8 archivos. **Hace falta comparar capturas antes y después** para
  adoptarlo;
- es un paquete joven (0.1.5). La alternativa es descargar el binario oficial de Dart Sass en el Dockerfile.

## 3. Alternativas de refactor grande

| Alternativa | Qué cambia | Esfuerzo | ¿Mejora lo medido? | Veredicto |
|---|---|---|---|---|
| **Quart** (Flask async, ASGI) | `async def` en ~235 rutas; extensiones equivalentes | 1-2 meses | No: la app es CPU, no espera I/O (SQL < 1 ms) | No. Extensiones abandonadas: `quart-wtf` (2022), `quart-sqlalchemy` (2023), `quart_babel` (2024) |
| **Litestar / FastAPI** | Routing, auth, sesiones, CSRF, formularios; Jinja y SQLAlchemy se pueden quedar | 3-5 meses | No en velocidad; sí en tipado, validación y OpenAPI | Solo si se quisiera una API pública grande |
| **Django** | ORM (40 relaciones, 64 migraciones de Alembic), auth, formularios, admin | 6+ meses | No | No |
| **Datastar / SSE** en lugar de Socket.IO | 5 handlers, 12 `emit`, clientes JS | 1-3 semanas | No; quitaría gevent solo con ASGI | No por ahora |
| **minijinja** (Jinja en Rust) / **JinjaX** | Motor de plantillas / componentes | Alto / medio | minijinja: dudoso, porque el tiempo está en Python llamado desde las plantillas (filtros, `_()`, `url_for`) | No / opcional para ordenar plantillas |
| **SQLAlchemy 2.0 estilo `select()`** | 170 usos de `.query` | Gradual | No | Modernización opcional |

## 4. Propuesta

**Fase 1, rápida y de bajo riesgo (2-3 días):**
1. nh3 + caché en `rich_content.py` (parche listo; los tests pasan). Añadir `nh3` a `pyproject.toml`.
2. Cachear `generator_labels()` y las etiquetas de `base.html` por idioma.
3. Documentar `WORKERS` ≥ 2 con `USE_REDIS=True` para instancias con más de un núcleo. Tal vez cambiar el valor
   por defecto.
4. Arreglar dos bugs que salieron con Bun: `main/party_tools.html` carga `src/js/party_tools.js`, que no existe, y
   `main.scss:845` dice `var(-fg)`.

**Fase 2, entrega del frontend (3-5 días):**
5. Import map + `modulepreload` (parche de experimento; falta pulirlo y escribir tests).
6. HTTP/2 en el proxy de producción, si no está ya.
7. Traer a `static/vendor/` las librerías que hoy vienen de CDN (HTMX, Alpine, SweetAlert2, Socket.IO, Font
   Awesome), como ya se hace con marked y turndown. No hace falta build.
8. WhiteNoise con precompresión en el build de Docker.

**Fase 3, mantenimiento (1-2 semanas, cuando convenga):**
9. Dart Sass en lugar de Flask-Assets + libsass, con comparación de capturas.
10. Optimizar las funciones de vista más pesadas (`travel_choices`, `preload_entries`, `known_entries`).
11. Cachear la traducción por petición en Flask-Babel (~3-4 ms en la página de grupo).

**No recomiendo:** cambiar de framework, el JIT de Python, ni Granian mientras Socket.IO dependa de WebSockets
sobre WSGI.

Preguntas abiertas:
- ¿Qué hay delante de gunicorn en producción (HTTP/2, compresión, caché)?
- ¿Cuántos núcleos tiene el servidor?
- ¿Cuántos datos hay en la base real? Con datos reales conviene repetir el perfil de SQL.
- Todo esto va upstream como PRs pequeños e independientes; ninguno cambia el stack.

## 5. Cómo reproducir

```bash
# Desde la raíz del repo, con la base sembrada del dev site (kettlewright-dev) y sus variables de entorno
python experiments/python-stack/profile_page.py warden /users/warden/parties/twin-lakes/ /campaigns/1/
TOP=10 python experiments/python-stack/profile_page.py ann /users/ann/characters/ada-vell/   # consultas más repetidas
python experiments/python-stack/cprof_app.py warden /users/warden/parties/twin-lakes/ "/app/,bleach/__init__"
git apply experiments/python-stack/patches/nh3-rich-content.patch   # requiere: uv add nh3
LABELS_CACHE=1 python experiments/python-stack/profile_page.py ...  # con la caché de etiquetas
git apply experiments/python-stack/patches/module-map.patch && KW_MODULE_MAP=1 gunicorn -k gevent wsgi:application
# Carga del navegador: npm i en experiments/python-stack/cdn/ (htmx.org@2.0.3 alpinejs@3.17.4 socket.io-client@4.0.1
# sweetalert2@11 @fortawesome/fontawesome-free@6.4.2 github-fork-ribbon-css@0.2.3), luego:
python experiments/python-stack/measure.py --runs 3 --rtt 80 --base http://127.0.0.1:8000 /users/ann/characters/ada-vell/
# Servidores: gunicorn -k gthread --chdir experiments/python-stack wsgi_plain:application (USE_FLASK=True),
# granian --interface wsgi --working-dir experiments/python-stack wsgi_plain:application, y wsgi_whitenoise:application
```
