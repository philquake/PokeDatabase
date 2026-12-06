"""
pokelance_client.py

Client for syncing new Pokémon from the public PokéAPI (https://pokeapi.co)
into PokeDatabase's database (see pokemon.models / services.data).

    - identity: pokedex_number, name, image, category (genus), generation
    - battle basics: types, base_stats (+ total), abilities
    - physical: height_m, weight_kg
    - breeding: gender, egg_groups
    - meta: catch_rate, base_experience, base_happiness
    - type_effectiveness: weaknesses / resistances / immunities for this Pokémon's type combination
    - evolution_chain: ordered list of species names in its evolutionary line

This means fetching several PokéAPI endpoints per Pokémon (the pokemon
resource, its species, its evolution chain, and its type(s)' damage
relations) instead of just one — sync_pokemon_data() therefore makes more
requests per Pokémon than before. Type-matchup lookups are cached for the
duration of a single sync() call since many Pokémon share types.
"""

from itertools import islice

import requests

from pokemon.models import Ability, Item, Move, Pokemon, PokemonMove
from pokemon.services.evolution import evolution_step
from pokemon.services.forms import classify_form
from pokemon.services.data import (
    ability_to_dict, item_to_dict, move_to_dict, pokemon_to_dict,
    save_ability_entry, save_item_entry, save_move_entry, save_pokemon_entry,
)


POKEAPI_BASE_URL = "https://pokeapi.co/api/v2/pokemon"
POKEAPI_MOVE_URL = "https://pokeapi.co/api/v2/move"
POKEAPI_ABILITY_URL = "https://pokeapi.co/api/v2/ability"
POKEAPI_ITEM_URL = "https://pokeapi.co/api/v2/item"
POKEAPI_POKEMON_SPECIES_URL = "https://pokeapi.co/api/v2/pokemon-species" 
REQUEST_TIMEOUT_SECONDS = 5

# PokéAPI's stat slugs -> the labels PokeDatabase's fixture already uses.
STAT_NAME_LOOKUP = {
    "hp": "HP",
    "attack": "Attack",
    "defense": "Defense",
    "special-attack": "Special Attack",
    "special-defense": "Special Defense",
    "speed": "Speed",
}

ALL_TYPE_NAMES = [
    "normal", "fire", "water", "electric", "grass", "ice", "fighting",
    "poison", "ground", "flying", "psychic", "bug", "rock", "ghost",
    "dragon", "dark", "steel", "fairy",
]

# shortcut: last Gen IX dex number; raise it (and add to GENERATIONS) when a new generation ships.
NATIONAL_DEX_SIZE = 1025

GENERATIONS = {
    "generation-i": 1,
    "generation-ii": 2,
    "generation-iii": 3,
    "generation-iv": 4,
    "generation-v": 5,
    "generation-vi": 6,
    "generation-vii": 7,
    "generation-viii": 8,
    "generation-ix": 9,
}

IDENTITY_FIELDS = {"pokedex_number"}

class PokelanceAPIError(Exception):
    """Raised when the Pokelance client can't complete a sync."""


def _existing_numbers():
    return set(Pokemon.objects.values_list("pokedex_number", flat=True))


def _load_entry(pokedex_number):
    """Fixture-shaped dict (incl. moves/locations) for a stored Pokémon."""
    pokemon = Pokemon.objects.get(pokedex_number=pokedex_number)
    return pokemon_to_dict(pokemon, include_related=True)


def _save_entry(entry):
    save_pokemon_entry(entry)


def _get(url, context):

    """Shared GET-and-decode helper. Wraps any failure in PokelanceAPIError."""
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise PokelanceAPIError(
            f"Pokelance API unreachable while fetching {context}: {exc}"
        ) from exc

    try:
        return response.json()
    except ValueError as exc:
        raise PokelanceAPIError(
            f"Pokelance API returned an unreadable response for {context}"
        ) from exc


def _fetch_pokemon(pokedex_number):
    return _get(f"{POKEAPI_BASE_URL}/{pokedex_number}/", f"#{pokedex_number}")


def _fetch_species(raw_pokemon):
    species_url = raw_pokemon["species"]["url"]
    return _get(species_url, f"species data for {raw_pokemon['name']}")


def _fetch_moves(raw_pokemon):
    """ Flatten PokéAPI's per-move `version_group_details` into one row per
    (move, version group, method, level) combination:
        {"name": "Thunder Punch", "version": "red-blue", "level": 0, "method": "egg"} """
        
    moves = []
    for move_entry in raw_pokemon.get("moves", []):
        move_name = move_entry["move"]["name"].replace("-", " ").title()
        for detail in move_entry.get("version_group_details", []):
            moves.append({
                "name": move_name,
                "version": detail["version_group"]["name"],
                "level_learnt": detail["level_learned_at"],
                "method": detail["move_learn_method"]["name"],
            })
    return moves

def _fetch_generation(species):
    gen_name = species["generation"]["name"]  # e.g. "generation-i"
    for gen, gen_num in GENERATIONS.items():
        if gen == gen_name:
            return gen_num
    raise PokelanceAPIError(
        f"Unknown generation '{gen_name}' for {species['name']}"
    )

def _walk_evolution_chain(chain_node, names=None):
    """Flatten PokéAPI's nested evolution chain tree into an ordered name list."""
    if names is None:
        names = []
    names.append(chain_node["species"]["name"].capitalize())
    for next_stage in chain_node.get("evolves_to", []):
        _walk_evolution_chain(next_stage, names)
    return names


def _fetch_evolution_chain(species):
    chain_url = species["evolution_chain"]["url"]
    chain = _get(chain_url, f"evolution chain for {species['name']}")["chain"]
    return _walk_evolution_chain(chain), chain

def _fetch_locations(pokedex_number):
    """
    Fetch wild encounter locations for a Pokémon from PokéAPI's
    /pokemon/{id}/encounters endpoint and flatten it into a list of
    per-encounter dicts, one per (location area, version, method) combo:
 
        {
            "location": "Route 1",
            "version": "red-blue",
            "method": "Walk",
            "chance": 45,
            "min_level": 2,
            "max_level": 5,
        }
 
    This does the flattening once here rather than
    pushing that logic into the template. A Pokémon with no wild encounters
    (starters, legendaries, evolutions-only, etc.) simply returns [].
    """
    raw = _get(
        f"{POKEAPI_BASE_URL}/{pokedex_number}/encounters",
        f"encounter locations for #{pokedex_number}",
    )
 
    locations = []
    for entry in raw:
        location_name = (
            entry["location_area"]["name"].replace("-", " ").title()
        )
        for version_detail in entry.get("version_details", []):
            version = version_detail["version"]["name"]
            for encounter in version_detail.get("encounter_details", []):
                locations.append({
                    "location": location_name,
                    "version": version,
                    "method": encounter["method"]["name"].replace("-", " ").title(),
                    "chance": encounter["chance"],
                    "min_level": encounter["min_level"],
                    "max_level": encounter["max_level"],
                })
 
    return locations

def _fetch_type_matchups(type_names, cache):
    """
    Combine damage relations across one or two types into a single
    multiplier per attacking type, then bucket them into weaknesses
    (>1x), resistances (<1x and >0x), and immunities (0x).
    """
    multipliers = {t: 1.0 for t in ALL_TYPE_NAMES}

    for type_name in type_names:
        if type_name not in cache:
            cache[type_name] = _get(
                f"https://pokeapi.co/api/v2/type/{type_name}/",
                f"type data for {type_name}",
            )
        relations = cache[type_name]["damage_relations"]

        for entry in relations["double_damage_from"]:
            multipliers[entry["name"]] *= 2
        for entry in relations["half_damage_from"]:
            multipliers[entry["name"]] *= 0.5
        for entry in relations["no_damage_from"]:
            multipliers[entry["name"]] *= 0

    return {
        "weaknesses": sorted(t for t, m in multipliers.items() if m > 1),
        "resistances": sorted(t for t, m in multipliers.items() if 0 < m < 1),
        "immunities": sorted(t for t, m in multipliers.items() if m == 0),
    }

def _fetch_and_build_entry(pokedex_number, type_matchup_cache):
    """
    Run the full fetch pipeline (pokemon -> species -> evolution chain ->
    type matchups) for a single pokedex number and return a fixture-shaped
    entry. Shared by both the "add new" and "check existing" passes of
    sync_pokemon_data() so there's exactly one definition of what a fresh,
    authoritative fixture entry looks like.
    """
    raw = _fetch_pokemon(pokedex_number)
    species = _fetch_species(raw)
    evolution_chain, chain = _fetch_evolution_chain(species)
    type_matchups = _fetch_type_matchups(
        [t["type"]["name"] for t in raw["types"]], type_matchup_cache
    )
    locations = _fetch_locations(pokedex_number)
    forms = _fetch_forms(species, raw["name"].capitalize())
    evolves_from = evolution_step(chain, species["name"])
    return _to_fixture_entry(raw, species, evolution_chain, type_matchups, locations, forms, evolves_from)

def _diff_fields(existing_entry, fresh_entry):
    """
    Compare a fixture entry against a freshly-fetched entry and return only
    the fields that are missing from the fixture or no longer match the
    API — never the fields that already agree. An empty dict means the
    fixture is already up to date for this Pokémon.
    """
    return {
        key: fresh_value
        for key, fresh_value in fresh_entry.items()
        if key not in IDENTITY_FIELDS and existing_entry.get(key) != fresh_value
    }
    
def _pokemon_level_fields(raw):
    """What PokéAPI stores per pokemon resource (so per form too): types, stats, abilities, size, EVs, held items."""
    base_stats = {
        STAT_NAME_LOOKUP[stat["stat"]["name"]]: stat["base_stat"]
        for stat in raw["stats"]
        if stat["stat"]["name"] in STAT_NAME_LOOKUP
    }
    return {
        "types": [t["type"]["name"].capitalize() for t in raw["types"]],
        "base_stats": base_stats,
        "stat_total": sum(base_stats.values()),
        "abilities": [
            {"name": a["ability"]["name"].replace("-", " ").title(), "hidden": a["is_hidden"]}
            for a in raw["abilities"]
        ],
        "height_m": raw["height"] / 10,
        "weight_kg": raw["weight"] / 10,
        "ev_yield": {
            STAT_NAME_LOOKUP[stat["stat"]["name"]]: stat["effort"]
            for stat in raw["stats"]
            if stat["stat"]["name"] in STAT_NAME_LOOKUP and stat.get("effort")
        },
        "held_items": sorted(
            {item["item"]["name"].replace("-", " ").title() for item in raw.get("held_items", [])}
        ),
    }


def _form_image(raw):
    sprites = raw.get("sprites") or {}
    artwork = ((sprites.get("other") or {}).get("official-artwork") or {}).get("front_default")
    return artwork or sprites.get("front_default") or ""


def _to_form_entry(base_name, species_slug, raw):
    """Flatten a form's pokemon resource (e.g. charizard-mega-x) into the dict stored on PokemonForm."""
    try:
        return {
            **classify_form(base_name, species_slug, raw["name"]),
            "pokeapi_id": raw["id"],
            "image": _form_image(raw),
            **_pokemon_level_fields(raw),
            "base_experience": raw.get("base_experience"),
            "moves": _fetch_moves(raw),
        }
    except (KeyError, TypeError) as exc:
        raise PokelanceAPIError(f"Pokelance API returned an unexpected payload shape for a form: {exc}") from exc


def _fetch_forms(species, base_name):
    """
    Every non-default variety of a species (regional forms, Megas, Gigantamax ...) as form entries,
    ordered by PokéAPI id. One request per form; a species with a single variety makes none.
    """
    forms = []
    for variety in species.get("varieties", []):
        if variety.get("is_default"):
            continue
        pokemon = variety["pokemon"]
        raw = _get(pokemon["url"], f"form {pokemon['name']}")
        forms.append(_to_form_entry(base_name, species.get("name", ""), raw))
    return sorted(forms, key=lambda form: form["pokeapi_id"])


def _to_fixture_entry(raw, species, evolution_chain, type_matchups, locations, forms=None, evolves_from=None):
    """Convert raw PokéAPI data into PokeDatabase's fixture shape."""
    try:
        level_fields = _pokemon_level_fields(raw)

        english_genus = next(
            (g["genus"] for g in species["genera"] if g["language"]["name"] == "en"),
            "",
        )

        gender_rate = species["gender_rate"]  # -1 = genderless, else eighths female
        gender_info = (
            None
            if gender_rate == -1
            else {
                "female_pct": round(gender_rate / 8 * 100, 1),
                "male_pct": round((8 - gender_rate) / 8 * 100, 1),
            }
        )
        
        

        return {
            "pokedex_number": raw["id"],
            "name": raw["name"].capitalize(),
            "image": raw["sprites"]["other"]["official-artwork"]["front_default"],
            "category": english_genus,
            "generation": _fetch_generation(species),
            **{k: level_fields[k] for k in ("types", "base_stats", "stat_total", "abilities", "height_m", "weight_kg")},
            "gender": gender_info,
            "egg_groups": [
                eg["name"].replace("-", " ").title() for eg in species["egg_groups"]
            ],
            "catch_rate": species["capture_rate"],
            "base_experience": raw["base_experience"],
            "base_happiness": species["base_happiness"],
            "type_effectiveness": type_matchups,
            "evolution_chain": evolution_chain,
            "evolves_from": evolves_from or {},
            "ev_yield": level_fields["ev_yield"],
            "growth_rate": species.get("growth_rate", {}).get("name", ""),
            "held_items": level_fields["held_items"],
            "moves": _fetch_moves(raw),
            "locations": locations,
            "forms": forms or [],
        }
    except (KeyError, TypeError) as exc:
        raise PokelanceAPIError(
            f"Pokelance API returned an unexpected payload shape: {exc}"
        ) from exc


def sync_pokemon_data(count=5, update_existing=True):
    """
    Fetch up to `count` new Pokémon from PokéAPI that aren't already in the
    database (lowest missing dex numbers first, up to NATIONAL_DEX_SIZE) and
    store them; then, if `update_existing`, re-fetch every stored Pokémon and patch any fields that are missing or have drifted.

    Each Pokémon is saved as soon as it's fetched, so if the sync fails part
    way through, everything fetched before the failure is kept.

    Returns {"added": [...], "updated": [...]} of fixture-shaped dicts.

    Raises PokelanceAPIError if the external API can't be reached or
    returns something unusable. Callers should catch this and show an
    admin-facing error rather than letting it bubble up as a 500.
    """
    known_numbers = _existing_numbers()
    existing_numbers = sorted(known_numbers)

    type_matchup_cache = {}
    new_entries = []
    updated_entries = []
    missing_numbers = (n for n in range(1, NATIONAL_DEX_SIZE + 1) if n not in known_numbers)

    for number in islice(missing_numbers, count):
        entry = _fetch_and_build_entry(number, type_matchup_cache)
        _save_entry(entry)
        new_entries.append(entry)

    # --- Pass 2: patch existing Pokémon whose data has drifted ---
    if update_existing:
        for pokedex_number in existing_numbers:
            existing_entry = _load_entry(pokedex_number)
            fresh_entry = _fetch_and_build_entry(pokedex_number, type_matchup_cache)
            diff = _diff_fields(existing_entry, fresh_entry)
            if diff:
                _save_entry({"pokedex_number": pokedex_number, **diff})
                updated_entries.append({**existing_entry, **diff})

    return {"added": new_entries, "updated": updated_entries}



# --- Moves -----------------------------------------------------------------

def _move_display_name(slug):
    """Same transform _fetch_moves uses, so Move names line up with PokemonMove names."""
    return slug.replace("-", " ").title()


def _existing_moves():
    return {m.name: move_to_dict(m) for m in Move.objects.all()}


def _known_move_names():
    """Names of moves that at least one stored Pokémon learns."""
    return set(PokemonMove.objects.values_list("name", flat=True).distinct())


def _save_move(entry):
    save_move_entry(entry)


def _to_move_entry(raw):
    """Flatten a PokéAPI move into the stats dict stored on Move."""
    generation = GENERATIONS.get(raw["generation"]["name"])
    if generation is None:
        raise PokelanceAPIError(f"Unknown generation '{raw['generation']['name']}' for move {raw['name']}")

    effect = next(
        (e.get("short_effect", "") for e in raw.get("effect_entries", [])
         if e["language"]["name"] == "en"),
        "",
    )
    effect = effect.replace("$effect_chance", str(raw.get("effect_chance")))

    return {
        "name": _move_display_name(raw["name"]),
        "type": raw["type"]["name"].capitalize(),
        "damage_class": raw["damage_class"]["name"],
        "power": raw.get("power"),
        "accuracy": raw.get("accuracy"),
        "pp": raw.get("pp"),
        "generation": generation,
        "effect": effect,
    }


def _sync_named_resources(list_url, label, existing, to_entry, save, wanted=None, refresh=False,
                          max_count=None, limit=3000):
    """
    Shared loop for PokéAPI "list then fetch each" resources (moves, abilities, items).

    existing: {display name: stored entry dict}; to_entry: raw PokéAPI dict -> entry dict;
    save: stores one entry. wanted: optional set of display names to restrict to.
    Stored resources are skipped unless `refresh`; with `refresh`, only entries that
    changed are saved. `max_count` stops after that many fetches. Each entry is saved
    as soon as it's fetched, so a failure keeps progress.
    Returns {"added": [...], "updated": [...]}.
    """
    listing = _get(f"{list_url}?limit={limit}", f"{label} list")["results"]

    added, updated, fetched = [], [], 0
    for item in listing:
        name = _move_display_name(item["name"])
        if wanted is not None and name not in wanted:
            continue
        if name in existing and not refresh:
            continue
        if max_count is not None and fetched >= max_count:
            break

        entry = to_entry(_get(item["url"], f"{label} {name}"))
        fetched += 1
        if name not in existing:
            save(entry)
            added.append(entry)
        elif entry != existing[name]:
            save(entry)
            updated.append(entry)

    return {"added": added, "updated": updated}


def sync_move_data(only_known=False, refresh=False):
    """
    Fetch move stats (type, damage class, power, accuracy, PP, effect text) from
    PokéAPI and store them as Move rows.

    only_known: just the moves some stored Pokémon learns (hundreds, not ~900).
    refresh:    re-fetch moves already stored and patch the ones that changed;
                otherwise stored moves are skipped, so a sync can be resumed.

    Returns {"added": [...], "updated": [...]} of move dicts. Raises
    PokelanceAPIError if PokéAPI can't be reached or returns something unusable.
    """
    return _sync_named_resources(
        POKEAPI_MOVE_URL, "move", _existing_moves(), _to_move_entry, _save_move,
        wanted=_known_move_names() if only_known else None, refresh=refresh, limit=2000,
    )


# --- Abilities ---------------------------------------------------------------

def _existing_abilities():
    return {a.name: ability_to_dict(a) for a in Ability.objects.all()}


def _known_ability_names():
    """Names of abilities that at least one stored Pokémon can have."""
    return {
        ability["name"]
        for abilities in Pokemon.objects.values_list("abilities", flat=True)
        for ability in abilities
    }


def _save_ability(entry):
    save_ability_entry(entry)


def _english_short_effect(raw):
    return next(
        (e.get("short_effect", "") for e in raw.get("effect_entries", []) if e["language"]["name"] == "en"),
        "",
    )


def _generation_number(raw):
    generation = GENERATIONS.get(raw["generation"]["name"])
    if generation is None:
        raise PokelanceAPIError(f"Unknown generation '{raw['generation']['name']}' for {raw['name']}")
    return generation


def _to_ability_entry(raw):
    """Flatten a PokéAPI ability into the dict stored on Ability."""
    return {
        "name": _move_display_name(raw["name"]),
        "generation": _generation_number(raw),
        "effect": _english_short_effect(raw),
    }


def sync_ability_data(only_known=False, refresh=False):
    """
    Fetch ability effect text from PokéAPI into Ability rows. only_known restricts it
    to abilities some stored Pokémon has; stored abilities are skipped unless `refresh`.
    Returns {"added": [...], "updated": [...]}.
    """
    return _sync_named_resources(
        POKEAPI_ABILITY_URL, "ability", _existing_abilities(), _to_ability_entry, _save_ability,
        wanted=_known_ability_names() if only_known else None, refresh=refresh, limit=1000,
    )


# --- Items -------------------------------------------------------------------

def _existing_items():
    return {i.name: item_to_dict(i) for i in Item.objects.all()}


def _save_item(entry):
    save_item_entry(entry)


def _to_item_entry(raw):
    """Flatten a PokéAPI item into the dict stored on Item."""
    return {
        "name": _move_display_name(raw["name"]),
        "category": raw["category"]["name"],
        "cost": raw.get("cost"),
        "effect": _english_short_effect(raw),
        "sprite": (raw.get("sprites") or {}).get("default") or "",
    }


def sync_item_data(refresh=False, max_count=None):
    """
    Fetch items from PokéAPI into Item rows. There are ~2,000, one request each, so
    `max_count` caps how many are fetched per run; stored items are skipped unless
    `refresh`, so repeated runs work through the list. Returns {"added", "updated"}.
    """
    return _sync_named_resources(
        POKEAPI_ITEM_URL, "item", _existing_items(), _to_item_entry, _save_item,
        refresh=refresh, max_count=max_count, limit=3000,
    )
