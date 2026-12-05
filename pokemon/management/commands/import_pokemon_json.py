from django.core.management.base import BaseCommand

from pokemon.services.data import import_pokemon_json, import_seed


class Command(BaseCommand):
    help = (
        "With no path, load the whole committed dataset (Pokémon, moves, abilities, items). "
        "With a path, load (or refresh) Pokémon from that fixture-shaped JSON file."
    )

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", help="Pokémon JSON file (.json or .json.gz)")

    def handle(self, *args, **options):
        if options["path"]:
            imported = import_pokemon_json(options["path"])
            summary = f"{imported} Pokémon from {options['path']}"
        else:
            summary = ", ".join(f"{count} {kind}" for kind, count in import_seed().items())
        self.stdout.write(self.style.SUCCESS(f"Imported {summary}"))
