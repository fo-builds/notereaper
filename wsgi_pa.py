"""WSGI entry for mainmirror.pythonanywhere.com.

MainsMirror keeps its own shim (mm_wsgi.py); NoteReaper is mounted at /notereaper/.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
_NR = os.path.join(_HERE, 'notereaper')
if _NR not in sys.path:
    sys.path.insert(0, _NR)

os.environ.setdefault('NOTEREAPER_DB', os.path.join(_NR, 'notereaper.db'))

from mm_wsgi import application as mm_app          # noqa: E402
import app as notereaper_module                    # noqa: E402

notereaper_app = notereaper_module.application

_PREFIX = '/notereaper'


def application(environ, start_response):
    path = environ.get('PATH_INFO', '')
    if path == _PREFIX or path.startswith(_PREFIX + '/'):
        environ['HTTP_X_FORWARDED_PREFIX'] = _PREFIX
        return notereaper_app(environ, start_response)
    return mm_app(environ, start_response)
