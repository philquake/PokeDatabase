from django.test import TestCase
from django.urls import reverse

from pokemon.models import Move, Pokemon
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
