"""WSGI config for CloudGuard Django frontend."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cloudguard.settings')
application = get_wsgi_application()
