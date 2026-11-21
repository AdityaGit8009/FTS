import os
from pathlib import Path
import runpy
from unittest import TestCase
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured

SETTINGS = Path(__file__).with_name("settings.py")

class DeploymentSettingsTests(TestCase):
    def load(self, values):
        with patch.dict(os.environ, values, clear=True):
            return runpy.run_path(str(SETTINGS))

    def test_debug_off_requires_an_explicit_key(self):
        with self.assertRaises(ImproperlyConfigured):
            self.load({"FTS_DEBUG": "0"})

    def test_local_storage_and_hosts_are_configurable(self):
        values = self.load({
            "FTS_SECRET_KEY": "test-only",
            "FTS_DEBUG": "false",
            "FTS_ALLOWED_HOSTS": "alpha.example, , beta.example",
            "FTS_SQLITE_PATH": "isolated.sqlite3",
            "FTS_MEDIA_ROOT": "isolated-media",
        })
        self.assertFalse(values["DEBUG"])
        self.assertEqual(values["ALLOWED_HOSTS"], ["alpha.example", "beta.example"])
        self.assertEqual(values["DATABASES"]["default"]["NAME"], "isolated.sqlite3")
        self.assertEqual(values["MEDIA_ROOT"], Path("isolated-media"))
