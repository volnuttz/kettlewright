// Bun dev server for the prototype: the SPA (bundled on the fly, hot reload) under /spa/, the language
// catalogs under /i18n/, and everything else proxied to Flask (API, static files, login, Socket.IO polling).
import index from './index.html';

const UPSTREAM = process.env.UPSTREAM ?? 'http://127.0.0.1:8100';
Bun.serve({
  port: Number(process.env.PORT ?? 8300),
  development: process.env.NODE_ENV !== 'production',
  routes: {
    '/spa/*': index,
    '/i18n/:lang': (req) => new Response(Bun.file(`./i18n/${req.params.lang}`)),
  },
  fetch(req) {
    const url = new URL(req.url);
    return fetch(UPSTREAM + url.pathname + url.search, {
      method: req.method, headers: req.headers, body: req.body, redirect: 'manual', decompress: false,
    });
  },
});
console.log('SPA prototype on :' + (process.env.PORT ?? 8300));
