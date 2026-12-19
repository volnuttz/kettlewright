"""Production entry point plus WhiteNoise in front of Flask's static route."""
from gevent import monkey

monkey.patch_all()
import os  # noqa: E402
import sys  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, REPO)
os.chdir(REPO)
from whitenoise import WhiteNoise  # noqa: E402

from app import create_app  # noqa: E402

application = create_app()
application.wsgi_app = WhiteNoise(application.wsgi_app, root='app/static', prefix='static/', max_age=None)
