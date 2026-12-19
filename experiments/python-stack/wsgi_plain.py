"""The app without gevent's monkey patching, for threaded servers (gthread, granian). Socket.IO in threading mode."""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, REPO)
os.chdir(REPO)
from app import create_app  # noqa: E402

application = create_app()
