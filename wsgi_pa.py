"""WSGI entry for mainmirror.pythonanywhere.com.

MainsMirror keeps its own shim (mm_wsgi.py); NoteReaper is mounted at /notereaper/.
boot_wsgi.py routes /webreader and /linknotes before falling through to this file.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
_NR = os.path.join(_HERE, 'notereaper')

os.environ.setdefault('NOTEREAPER_DB', os.path.join(_NR, 'notereaper.db'))

# Import NoteReaper with its own dir on the path (its internal imports need it),
# then take the dir AND the cached module names back off the path so the later
# `from app import app` in boot_wsgi.py resolves to mysite/app (LinkNotes),
# not to NoteReaper's app.py sitting in the clone.
sys.path.insert(0, _NR)
import app as notereaper_module                    # noqa: E402
sys.path.remove(_NR)
for _name in ('app', 'deckstore', 'generator'):
    sys.modules.pop(_name, None)

from mm_wsgi import application as mm_app          # noqa: E402

notereaper_app = notereaper_module.application

_PREFIX = '/notereaper'


def application(environ, start_response):
    path = environ.get('PATH_INFO', '')
    if path == _PREFIX or path.startswith(_PREFIX + '/'):
        environ['HTTP_X_FORWARDED_PREFIX'] = _PREFIX
        return notereaper_app(environ, start_response)
    return mm_app(environ, start_response)
