# Bun + framework de frontend en Kettlewright: experimentos y propuesta

Fecha: 2026-12-19. Rama: `claude/wonderful-lovelace-p32suc` (solo en el fork, no va a upstream).

**Pregunta:** ¿mejoraría algo usar Bun con un framework de frontend en lugar de dejar que Flask sirva
directamente las plantillas y los archivos estáticos? ¿Cuánto costaría migrar?

**Respuesta corta:** la mejora grande y barata viene de usar Bun como **herramienta de build** (empaquetar el
JS que ya existe, compilar el SCSS y traer las librerías de CDN al bundle). Eso baja la carga de página entre
un 40 y un 67 % con latencia real, sin tocar el código fuente. Migrar a un SPA (Bun + Preact/React/Svelte
+ API JSON) sería un proyecto de **4 a 8 meses** de una persona. No mejora lo que más pesa en el servidor,
que es Python, y rompe las ~540 aserciones sobre HTML de los tests y el modelo de plantillas por sistema de
juego. Recomiendo la opción A ya. Si algún día hace falta un framework, que sea en "islas" (componentes
sueltos dentro de las páginas Jinja), no como reescritura completa.

---

## 1. Qué hay hoy

| Pieza | Tamaño |
|---|---|
| Plantillas Jinja | 168 archivos, ~11.000 líneas (+25 por sistema de juego en `system/`) |
| HTMX | 52 plantillas, ~530 atributos `hx-*` (171 `hx-target`, 118 `hx-post`, 75 `hx-get`) |
| Alpine | 27 plantillas con `x-data`, 11 componentes |
| JavaScript | ~110 módulos ES, ~17.500 líneas, **sin build** (se sirven tal cual) |
| Librerías por CDN en tiempo de ejecución | HTMX (unpkg), Alpine y SweetAlert2 (jsDelivr), Socket.IO y Font Awesome (cdnjs), Excalidraw + React/Preact (esm.sh) |
| SCSS | ~6.350 líneas, compiladas por Flask-Assets con **libsass** (proyecto descontinuado) |
| Rutas Flask | 235; casi todas devuelven HTML o fragmentos HTMX. Solo 9 rutas de API JSON |
| i18n | Flask-Babel, 8.464 cadenas, 6 idiomas, filtros propios (`tr`) |
| Tests | 122 archivos pytest (~28.000 líneas, ~540 aserciones sobre HTML), 51 tests JS con `node --test` |

## 2. Línea base (gunicorn + gevent, 1 worker, sin debug)

Medido con Chrome (Playwright). Las librerías de CDN se sirvieron desde copias npm locales para no medir la
red del sandbox (`measure.py`).

- Cada página carga **55-60 módulos JS propios** (63-74 recursos de primera parte).
- La cascada de imports llega a **7 niveles**: `alpine/index.js` arrastra 31 módulos, y el navegador solo
  descubre cada nivel al terminar de bajar el anterior (`depth.py`). Con latencia, son 7 viajes de ida y
  vuelta seguidos antes de que arranque Alpine.
- En cada visita repetida hay **~60 revalidaciones 304**, porque los `.js` no llevan versión
  (`app/static_cache.py` lo explica: un módulo con `?v=` se ejecutaría dos veces).
- En el servidor, cada 304 cuesta ~0,45 ms de un worker Python (2.200 req/s). 60 por vista suman **~27 ms de
  CPU por página**, más de lo que tarda en renderizarse la hoja de personaje (17 ms).

## 3. Experimento A: Bun como empaquetador del JS que ya existe

`bun-build.ts` empaqueta las 26 entradas de módulo que nombran las plantillas, con `splitting`
(chunks compartidos), minificado y nombres con hash. Un cambio de 17 líneas en `app/static_cache.py`
(activado con `KW_BUNDLE=1`) hace que `url_for('static', filename='src/js/x.js')` devuelva el bundle y lo
cachea un año (`immutable`). **El código fuente JS no se tocó.**

Build: 26 entradas + 17 chunks, 344 KB minificado, **16 ms** (Bun 1.4.4 y 1.5.0 dan lo mismo; la primera
ejecución en frío tardó 77 ms).

DOMContentLoaded en ms, mediana de 3 ejecuciones (sin bundle → con bundle):

| Página | 0 ms RTT, frío | 0 ms RTT, caliente | 80 ms RTT, frío | 80 ms RTT, caliente |
|---|---|---|---|---|
| Personaje | 190 → 162 | 134 → 82 | 1064 → **631** | 949 → **310** |
| Grupo | 252 → 201 | 185 → 124 | 1142 → **715** | 1037 → **322** |
| Campaña | 218 → 187 | 154 → 88 | 1064 → **632** | 951 → **305** |
| Mapa del grupo | 216 → 174 | 144 → 89 | 1058 → **642** | 949 → **313** |

- Peticiones JS por página: 56 → 26. Revalidaciones en visita repetida: 59 → 7.
- Transferencia en frío (primera parte): 262 → 197 KB (personaje), 329 → 263 KB (grupo).
- Prueba de humo (`smoke.py`, 7 páginas, dos usuarios): mismos componentes Alpine inicializados, HTMX
  presente y ningún error nuevo, salvo uno (abajo).

Lo que encontró el bundling (todo fácil de arreglar):
1. Tres módulos construyen URLs relativas a su propia ubicación (`new URL('../../…', import.meta.url)` en
   `dice3d.js`, `monster-picker.js` y `maps/libraries.js`). Al moverse a `dist/` apuntan mal: hay un 404 en
   `/tools/`. Hay que pasarlas a rutas absolutas `/static/…`.
2. `main/party_tools.html` carga `src/js/party_tools.js`, que **no existe** (bug actual, 404 en producción).
3. `main.scss:845` tiene `color: var(-fg);` (le falta un guion). El parser CSS de Bun lo rechaza; los
   navegadores lo ignoran en silencio (bug visual actual).
4. **dart-sass** compila los 13 SCSS sin cambios y sin avisos, así que se puede abandonar libsass.

## 4. Experimento B: Bun como servidor delante de Flask

`bun-front.ts` sirve `/static/*` desde disco (gzip en memoria) y reenvía todo lo demás a gunicorn.

| Prueba (autocannon, misma máquina de 4 núcleos) | gunicorn + gevent | Bun |
|---|---|---|
| JS estático con gzip | 1.750 req/s | **9.700 req/s** (5,5×) |
| Página de personaje con sesión | 65 req/s | 60 req/s por el proxy (−7 %) |

Con Bun 1.5.0 probé también las variantes compiladas del mismo servidor:

| Variante | Arranque | Estáticos | Página por el proxy | RAM | Binario |
|---|---|---|---|---|---|
| `bun run` 1.4.4 | 9 ms | ~9.700 req/s | ~60 req/s | 32 MB | (runtime) |
| `bun run` 1.5.0 | 17 ms | ~9.800 req/s | ~67 req/s | 31 MB | (runtime) |
| `--compile` | 8 ms | ~10.000 req/s | ~61 req/s | 32 MB | 161 MB |
| `--compile --bytecode` | 6 ms | ~10.000 req/s | ~62 req/s | 32 MB | 161 MB |
| `--compile --aot` (experimental) | 6 ms | ~9.800 req/s | ~65 req/s | 26 MB | 72 MB |

Conclusiones:
- Bun sirve estáticos muy rápido, pero es lo mismo que haría Caddy o nginx. Y después del experimento A casi
  no quedan peticiones estáticas: los bundles se cachean un año.
- La página dinámica sigue limitada por Python. El proxy no la acelera, le añade un 7 %.
- `--compile`/`--aot` no cambian el rendimiento; solo dan un binario único (útil para desplegar, no para
  la velocidad). Proxiar el WebSocket de Socket.IO necesita código extra: en la prueba el upgrade falló y el
  cliente cayó a long-polling.

## 5. Experimento C: una página como SPA (Preact + Bun)

`spa-proto/` es la hoja de personaje en modo solo lectura en Preact + signals. Usa el endpoint JSON que ya
existe (`/api/users/<u>/characters/<c>/`) y los catálogos `.po` convertidos a JSON (`po2json.ts`). El
servidor de desarrollo es `Bun.serve` con importación de HTML (bundling al vuelo y recarga en caliente), y
reenvía a Flask el login, la API y los estáticos.

- ~170 líneas de TSX/TS; bundle de **24,5 KB JS (9,6 KB gzip)**; build en 63 ms; el CSS del sitio
  (compilado con dart-sass) entra en el bundle.
- `bun build server.ts --compile` (y `--aot`) produce **un solo binario** con el frontend embebido que sirve
  el SPA y reenvía la API. Funciona.
- Capturas: `shots/flask.png` (página actual) y `shots/spa-es.png` (prototipo, en español).

Lo que el prototipo dejó al descubierto:
- **Falta casi todo lo que hace útil la página:** edición inline (39 rutas de `charedit` + HTMX),
  tiradas y dados 3D, inventario con slots y diálogos, tienda, mascotas, actualizaciones en vivo por
  Socket.IO, navegación, fuentes, markdown, avisos, modo oscuro y accesibilidad. Solo esta página tiene
  54 + 1.107 líneas de plantilla y ~1.700 líneas de JS.
- **El sistema de juego no tiene API.** Las estadísticas, condiciones y secciones vienen del sistema
  (`kettlewright.web`, `system_template`) y hoy se resuelven en el servidor. El prototipo tuvo que fijar
  las de Cairn en el código. Un SPA necesita una API del sistema y un mecanismo de plugins en el frontend.
- **La API actual no está pensada para un cliente:** `items` y `containers` llegan como texto JSON dentro
  del JSON.
- **i18n:** el catálogo completo en español ocupa 600 KB (220 KB gzip). Habría que extraer solo las cadenas
  del frontend por ruta. Además, algunas cadenas tienen un formato propio (por ejemplo `gold` →
  `mo|oro|de oro`, que resuelve el filtro `tr`) y habría que reimplementarlo en JS.
- **Dónde se va el tiempo de Python:** el render de Jinja es el 40-85 % de cada petición (17-47 ms). Esa
  cifra incluye las consultas perezosas que disparan las plantillas. Un SPA movería el render al navegador,
  pero se gana algo parecido optimizando esas consultas en Python, sin migrar.

## 6. Opciones y esfuerzo

| | Qué es | Esfuerzo | Ganancia | Riesgo |
|---|---|---|---|---|
| **A. Bun como build** | Bundle del JS actual + dart-sass + librerías de CDN en el bundle; Flask sigue sirviendo y renderizando | **2-4 días** | −40 % carga en frío y −67 % en caliente (80 ms RTT); ~50 peticiones menos por página; sin dependencias de CDN en runtime; adiós a libsass | Bajo, reversible |
| B. Bun como servidor frontal | Bun sirve estáticos y reenvía a gunicorn | ~1 día + mantenimiento | Pequeña después de A; Caddy/nginx hacen lo mismo | Medio: proxy de WebSocket, un proceso más |
| C. SPA completo | Bun + framework + API JSON para todo | **4-8 meses** de una persona | Navegación de cliente; menos render en el servidor | Alto: ~200 endpoints nuevos, reescribir ~11k líneas de plantillas y ~17k de JS, i18n, CSRF/sesión para la API, plugins del sistema de juego, ~540 aserciones de tests |
| C'. Islas | Componentes Preact empaquetados por Bun dentro de páginas Jinja, solo donde hay mucha interactividad (inventario, tableros de mapa) | Por componente | Código más mantenible donde Alpine se queda corto | Bajo-medio |

Además, los PRs van a `yochaigal/kettlewright`. Cualquier cambio de stack, y sobre todo C, lo tendría que
aceptar el mantenedor. A es un PR pequeño y fácil de revisar.

## 7. Propuesta concreta (opción A)

1. `package.json`: añadir `scripts.build` que ejecute el bundle (`Bun.build`) y `sass` (dart-sass). Las
   librerías que hoy vienen de CDN (HTMX, Alpine, SweetAlert2, Socket.IO client, Font Awesome) pasan a ser
   dependencias npm con versión fija y entran en el bundle.
2. Arreglar las 3 URLs con `import.meta.url`, `party_tools.js` y `var(-fg)`.
3. `static_cache.py`: leer `dist/manifest.json` y mapear `src/js/x.js` al bundle con hash (como en este
   experimento), con caché de un año. En modo debug seguir sirviendo los módulos fuente, sin build.
4. Opcional: una entrada `base.js` que agrupe los módulos que carga `base.html` en todas las páginas (quedaría
   en ~5-8 peticiones JS por página).
5. Dockerfile multi-etapa: una etapa `oven/bun` hace el build y la imagen final sigue siendo
   `python:3.13-slim` sin Bun. En producción no hay un runtime nuevo.
6. CI: ejecutar el build en el job de lint y comprobar que todas las entradas existen (habría detectado
   `party_tools.js`).
7. Después, si se quiere, retirar Flask-Assets y libsass.

`--compile`/`--aot` no hacen falta para esto: Bun solo corre en el build.

## 8. Cómo reproducir

```bash
# Servidor tipo producción (gunicorn + gevent) con la base de datos del dev site sembrada
KW_BUNDLE=1 gunicorn -k gevent -w 1 -b 127.0.0.1:8101 wsgi:application   # con bundles
gunicorn -k gevent -w 1 -b 127.0.0.1:8100 wsgi:application                # sin bundles
bun run experiments/bun-frontend/bun-build.ts          # escribe app/static/dist/bun + manifest.json
# Las librerías de CDN para medir: npm i htmx.org@2.0.3 alpinejs@3.17.4 socket.io-client@4.0.1 sweetalert2@11 \
#   @fortawesome/fontawesome-free@6.4.2 github-fork-ribbon-css@0.2.3 en experiments/bun-frontend/cdn/
python measure.py --runs 3 --rtt 80 --base http://127.0.0.1:8101 /users/ann/characters/ada-vell/
python smoke.py http://127.0.0.1:8101 /users/warden/parties/twin-lakes/ /campaigns/1/
bun run bun-front.ts                                   # experimento B en :8200
cd spa-proto && bun install && bun --hot server.ts     # experimento C en :8300, /spa/users/ann/characters/ada-vell/?lang=es
```
