from django.test import SimpleTestCase
from django.urls import reverse

from pokemon.models import Pokemon
from pokemon.services.evolution import evolution_step, requirement_text
from pokemon.tests.helpers import PokemonDataTestCase


def detail(trigger="level-up", **fields):
    """A PokeAPI evolution_details entry; plain strings become {"name": ...} resources."""
    named = {k: {"name": v} if k in RESOURCES else v for k, v in fields.items()}
    return {"trigger": {"name": trigger}, "is_default": True, **named}


RESOURCES = {"item", "held_item", "known_move", "known_move_type", "location", "region",
             "required_pokemon_form", "evolved_pokemon_form", "used_move", "party_species"}


class RequirementTextTest(SimpleTestCase):
    def test_common_requirements(self):
        cases = [
            (detail(min_level=16), "Level 16"),
            (detail("use-item", item="water-stone"), "Use Water Stone"),
            (detail("trade"), "Trade"),
            (detail("trade", held_item="metal-coat"), "Trade holding Metal Coat"),
            (detail(min_happiness=160, time_of_day="night"), "Level up with 160+ friendship, at night"),
            (detail(min_level=30, gender=1), "Level 30, female"),
            (detail(min_level=20, relative_physical_stats=0), "Level 20, Attack = Defense"),
            (detail(known_move="rollout"), "Level up knowing Rollout"),
            (detail("shed"), "Appears in an empty party slot when Nincada evolves"),
            (detail("some-new-trigger"), "Some New Trigger"),
        ]
        for given, expected in cases:
            with self.subTest(expected):
                self.assertEqual(requirement_text(given), expected)

    def test_regional_variant_is_labelled(self):
        given = detail("use-item", item="thunder-stone", region="alola", evolved_pokemon_form="raichu-alola")

        self.assertEqual(requirement_text(given), "Use Thunder Stone (Alola)")


class EvolutionStepTest(SimpleTestCase):
    chain = {"species": {"name": "feebas"}, "evolves_to": [{
        "species": {"name": "milotic"}, "evolves_to": [],
        "evolution_details": [
            {**detail(min_beauty=170), "is_default": False},
            detail("trade", held_item="prism-scale"),
            detail("trade", held_item="prism-scale"),
        ],
    }]}

    def test_uses_current_methods_without_repeats(self):
        self.assertEqual(
            evolution_step(self.chain, "milotic"), {"from": "Feebas", "methods": ["Trade holding Prism Scale"]}
        )

    def test_first_stage_and_unknown_species_have_none(self):
        self.assertEqual(evolution_step(self.chain, "feebas"), {})
        self.assertEqual(evolution_step(self.chain, "ditto"), {})


class EvolutionPageTest(PokemonDataTestCase):
    def columns(self, name):
        response = self.client.get(reverse("pokemon_detail", args=[name]))
        return response, [[s["name"] for s in column] for column in response.context["evolution_columns"]]

    def test_page_shows_each_requirement(self):
        response, columns = self.columns("Bulbasaur")

        self.assertEqual(columns, [["Bulbasaur"], ["Ivysaur"], ["Venusaur"]])
        self.assertContains(response, "Level 16")
        self.assertContains(response, "Level 32", count=1)  # the Evolution tab only; the hero stays compact

    def test_branches_share_a_column_and_name_their_parent(self):
        Pokemon.objects.filter(name="Venusaur").update(evolves_from={"from": "Bulbasaur", "methods": ["Trade"]})

        response, columns = self.columns("Bulbasaur")

        self.assertEqual(columns, [["Bulbasaur"], ["Ivysaur", "Venusaur"]])

    def test_without_requirement_data_stages_stay_in_a_line(self):
        Pokemon.objects.update(evolves_from={})

        _, columns = self.columns("Bulbasaur")

        self.assertEqual(columns, [["Bulbasaur"], ["Ivysaur"], ["Venusaur"]])

    def test_default_form_suffix_still_appears_in_its_own_chain(self):
        Pokemon.objects.filter(name="Haunter").update(name="Haunter-normal")

        _, columns = self.columns("Haunter-normal")

        self.assertEqual(columns, [["Gastly"], ["Haunter-normal"], ["Gengar"]])
