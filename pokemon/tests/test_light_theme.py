"""Site-wide light theme: no filler wording, type-coloured cards, winning stats in Compare."""
from django.urls import reverse

from pokemon.models import Pokemon
from pokemon.tests.helpers import PokemonDataTestCase


class LightThemeTests(PokemonDataTestCase):

    def test_pages_have_no_eyebrows_or_lead_lines(self):
        urls = [reverse(n) for n in (
            "home", "pokedex", "forms", "region", "types", "moves", "abilities",
            "competitive", "comparison", "team", "items",
        )] + [
            reverse("pokemon_detail", args=["Gengar"]), reverse("type_detail", args=["fire"]),
            reverse("region_detail", args=["kanto"]), reverse("ability_detail", args=["blaze"]),
        ]
        for url in urls:
            html = self.client.get(url).content.decode()
            for gone in ("eyebrow", "dex-lead", "featured-subtitle", "browse-text", "EOP-soon"):
                self.assertNotIn(gone, html, f"{gone} on {url}")

    def test_move_learner_cards_carry_the_primary_type(self):
        response = self.client.get(reverse("move_detail", args=["tackle"]))

        self.assertContains(response, 'class="mon-card type-')
        self.assertNotContains(response, 'class="mon-card type-"')

    def test_compare_marks_the_highest_value_of_each_stat(self):
        Pokemon.objects.filter(name="Bulbasaur").update(base_stats={"HP": 45, "Attack": 49, "Speed": 45})
        Pokemon.objects.filter(name="Charmander").update(base_stats={"HP": 45, "Attack": 52})

        response = self.client.get(reverse("comparison"), {"p": ["Bulbasaur", "Charmander"]})

        best = [
            {stat["label"] for stat in pokemon["stats"] if stat["best"]}
            for pokemon in response.context["comparison_pokemon"]
        ]
        # HP is a tie and Speed has only one value, so neither has a winner.
        self.assertEqual(best, [set(), {"Attack"}])

    def test_region_tiles_show_that_regions_starters(self):
        response = self.client.get(reverse("region"))

        kanto = response.context["region_tiles"][0]
        # The sample data holds Bulbasaur (#1) and Charmander (#4), not Squirtle (#7).
        self.assertEqual(
            kanto["images"],
            list(Pokemon.objects.filter(pokedex_number__in=[1, 4]).values_list("image", flat=True)),
        )
