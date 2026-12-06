import gzip
import tempfile
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from pokemon.models import Ability, Item, Move, Pokemon
from pokemon.services.data import import_seed
from pokemon.tests import helpers
from pokemon.tests.helpers import PokemonDataTestCase, load_sample_items


class MoveDetailViewTest(PokemonDataTestCase):
    def get(self, slug, **params):
        return self.client.get(reverse("move_detail", args=[slug]), params)

    def test_shows_stats_and_each_learner_once_with_its_methods(self):
        response = self.get("tackle")

        self.assertTemplateUsed(response, "move_detail.html")
        self.assertEqual(response.context["move"].name, "Tackle")
        names = [p["name"] for p in response.context["page_obj"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("Bulbasaur", names)
        self.assertIn("Level up", response.context["page_obj"][0]["methods"])

    def test_learned_move_without_stored_stats_still_has_a_page(self):
        Move.objects.filter(name="Tackle").delete()

        response = self.get("tackle")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sync_moves")

    def test_unknown_move_is_404(self):
        self.assertEqual(self.get("not-a-move").status_code, 404)

    def test_moves_list_and_pokemon_page_link_to_it(self):
        url = reverse("move_detail", args=["tackle"])

        self.assertContains(self.client.get(reverse("moves"), {"q": "tackle"}), f'href="{url}"')
        fragment = self.client.get(reverse("pokemon_moves_fragment", args=["Bulbasaur", "red-blue"]))
        self.assertContains(fragment, f'href="{url}"')


class ItemDetailViewTest(PokemonDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        load_sample_items()
        Pokemon.objects.filter(name="Voltorb").update(held_items=["Potion"])

    def get(self, slug):
        return self.client.get(reverse("item_detail", args=[slug]))

    def test_shows_item_and_wild_holders(self):
        response = self.get("potion")

        self.assertTemplateUsed(response, "item_detail.html")
        self.assertContains(response, "Restores 20 HP.")
        self.assertEqual([p["name"] for p in response.context["holders"]], ["Voltorb"])

    def test_held_item_missing_from_catalogue_still_has_a_page(self):
        Pokemon.objects.filter(name="Voltorb").update(held_items=["Mystery Thing"])

        self.assertContains(self.get("mystery-thing"), "Voltorb")

    def test_unknown_item_is_404(self):
        self.assertEqual(self.get("not-an-item").status_code, 404)

    def test_items_list_and_pokemon_page_link_to_it(self):
        url = reverse("item_detail", args=["potion"])

        self.assertContains(self.client.get(reverse("items"), {"q": "potion"}), f'href="{url}"')
        self.assertContains(self.client.get(reverse("pokemon_detail", args=["Voltorb"])), f'href="{url}"')


class ApiTest(PokemonDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        load_sample_items()

    def test_index_lists_endpoints(self):
        self.assertIn("pokemon", self.client.get("/api/").json())

    def test_pokemon_list_filters_by_type(self):
        data = self.client.get("/api/pokemon/", {"type": "ghost"}).json()

        self.assertEqual(data["count"], 3)
        self.assertEqual(data["results"][0]["name"], "Gastly")

    def test_pokemon_detail_by_name_or_number(self):
        by_name = self.client.get("/api/pokemon/charizard/").json()
        by_number = self.client.get("/api/pokemon/6/").json()

        self.assertEqual(by_name, by_number)
        self.assertEqual(by_name["name"], "Charizard")
        self.assertTrue(by_name["moves"])
        self.assertTrue(by_name["forms"])

    def test_each_resource_has_list_and_detail(self):
        for resource, slug, name in (
            ("moves", "tackle", "Tackle"), ("abilities", "blaze", "Blaze"), ("items", "potion", "Potion"),
        ):
            with self.subTest(resource):
                listing = self.client.get(f"/api/{resource}/", {"q": slug}).json()
                self.assertIn(name, [r["name"] for r in listing["results"]])
                self.assertEqual(self.client.get(f"/api/{resource}/{slug}/").json()["name"], name)

    def test_types(self):
        self.assertEqual(len(self.client.get("/api/types/").json()["results"]), 18)
        fire = self.client.get("/api/types/fire/").json()
        self.assertIn("water", fire["matchups"]["defend"]["weak"])
        self.assertIn("Charmander", fire["pokemon"])

    def test_unknown_resources_are_json_404s(self):
        for url in ("/api/pokemon/missingno/", "/api/pokemon/99999999999999999999/",
                    "/api/types/nope/", "/api/moves/nope/"):
            with self.subTest(url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                self.assertIn("error", response.json())

    def test_api_is_read_only(self):
        self.assertEqual(self.client.post("/api/pokemon/").status_code, 405)


class ApiPaginationTest(TestCase):
    def test_pages_of_50_with_bad_page_numbers_clamped(self):
        Move.objects.bulk_create(
            Move(name=f"Move {i:03}", type="Normal", damage_class="status", generation=1) for i in range(51)
        )
        first = self.client.get("/api/moves/", {"page": "x"}).json()
        last = self.client.get("/api/moves/", {"page": 99}).json()

        self.assertEqual((first["page"], first["pages"], len(first["results"])), (1, 2, 50))
        self.assertEqual((last["page"], len(last["results"])), (2, 1))


class ImportSeedTest(TestCase):
    def test_loads_every_gzipped_file(self):
        sources = {
            "pokemon": helpers.SAMPLE_POKEMON_PATH, "moves": helpers.SAMPLE_MOVES_PATH,
            "abilities": helpers.SAMPLE_ABILITIES_PATH, "items": helpers.SAMPLE_ITEMS_PATH,
        }
        with tempfile.TemporaryDirectory() as folder:
            for kind, source in sources.items():
                (Path(folder) / f"{kind}.json.gz").write_bytes(gzip.compress(source.read_bytes()))
            counts = import_seed(folder)

        self.assertEqual(counts["pokemon"], Pokemon.objects.count())
        self.assertEqual(
            (counts["moves"], counts["abilities"], counts["items"]),
            (Move.objects.count(), Ability.objects.count(), Item.objects.count()),
        )
