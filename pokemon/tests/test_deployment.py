"""Production settings (read from the environment) and the pages a public visitor sees."""

import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from pokemon.tests.helpers import PokemonDataTestCase

PRINT_SETTINGS = """
import json
from PokeDatabase import settings as s
print(json.dumps({
    "debug": s.DEBUG, "hosts": s.ALLOWED_HOSTS, "key": s.SECRET_KEY, "middleware": s.MIDDLEWARE,
    "secure_cookies": getattr(s, "SESSION_COOKIE_SECURE", False) and getattr(s, "CSRF_COOKIE_SECURE", False),
}))
"""
SETTINGS_VARS = ("DJANGO_DEBUG", "DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "RENDER_EXTERNAL_HOSTNAME")


def load_settings(**env):
    """Import settings in a fresh interpreter, because they read the environment once at import."""
    base = {key: value for key, value in os.environ.items() if key not in SETTINGS_VARS}
    return subprocess.run(
        [sys.executable, "-c", PRINT_SETTINGS],
        cwd=settings.BASE_DIR, env={**base, **env}, capture_output=True, text=True,
    )


class ProductionSettingsTest(SimpleTestCase):
    def test_local_default_is_debug_and_needs_no_configuration(self):
        loaded = json.loads(load_settings().stdout)
        self.assertTrue(loaded["debug"])
        self.assertFalse(loaded["secure_cookies"])

    def test_production_refuses_to_start_without_a_secret_key(self):
        result = load_settings(DJANGO_DEBUG="0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)

    def test_production_settings(self):
        loaded = json.loads(load_settings(
            DJANGO_DEBUG="0", DJANGO_SECRET_KEY="from-env",
            DJANGO_ALLOWED_HOSTS="example.com, www.example.com",
            RENDER_EXTERNAL_HOSTNAME="pokedatabase.onrender.com",
        ).stdout)
        self.assertFalse(loaded["debug"])
        self.assertEqual(loaded["key"], "from-env")
        self.assertEqual(loaded["hosts"], ["example.com", "www.example.com", "pokedatabase.onrender.com"])
        self.assertTrue(loaded["secure_cookies"])
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", loaded["middleware"])


class PublicPagesTest(PokemonDataTestCase):
    def test_home_links_to_the_api(self):
        self.assertContains(self.client.get(reverse("home")), f'href="{reverse("api_index")}"')

    def test_every_page_carries_the_non_commercial_notice(self):
        response = self.client.get(reverse("types"))
        self.assertContains(response, "Non-commercial")
        self.assertContains(response, "The Pokémon Company")

    @override_settings(DEBUG=False)
    def test_404_hides_django_internals_but_keeps_our_own_message(self):
        self.assertNotContains(self.client.get("/does-not-exist"), "Resolver404", status_code=404)
        self.assertContains(
            self.client.get(reverse("pokemon_detail", args=["Missingno"])), "Missingno", status_code=404
        )
