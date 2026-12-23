"""The test settings with django-jazzy-tabler in front of the stock admin theme."""

from tests.settings import *

INSTALLED_APPS = ["jazzy_tabler", *INSTALLED_APPS]
