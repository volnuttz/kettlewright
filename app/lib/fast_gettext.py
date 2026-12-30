"""Translations looked up once per request rather than once per text.

Flask-Babel finds the request's context, domain and locale again for every gettext, and a page has hundreds: that took
longer than the translating. The request's locale still decides, so force_locale and refresh work as before."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from flask import g
from flask_babel import Domain

if TYPE_CHECKING:
    from flask import Flask
    from flask_babel import Babel


class RequestDomain(Domain):
    """The app's catalog, remembered on Flask-Babel's own request context beside the locale it is for."""

    def get_translations(self) -> Any:
        if not g:  # Outside an app context: Flask-Babel's empty translations.
            return super().get_translations()
        context = getattr(g, '_flask_babel', None)
        locale = getattr(context, 'babel_locale', None)
        if locale is not None:
            known = getattr(context, 'kw_translations', None)
            if known is not None and known[0] is locale:
                return known[1]
        translations = super().get_translations()
        context = g._flask_babel
        context.kw_translations = (context.babel_locale, translations)
        return translations


def init_gettext(app: Flask, babel: Babel) -> None:
    """After babel.init_app: the same functions for Python and for templates, on the remembered catalog."""
    domain = RequestDomain(domain=app.extensions['babel'].default_domain)
    babel.domain_instance = domain
    find = domain.get_translations
    app.jinja_env.install_gettext_callables(  # ty: ignore[missing-attribute]
        gettext=lambda s: find().ugettext(s),
        ngettext=lambda s, p, n: find().ungettext(s, p, n),
        newstyle=True,
        pgettext=lambda c, s: find().upgettext(c, s),
        npgettext=lambda c, s, p, n: find().unpgettext(c, s, p, n),
    )
