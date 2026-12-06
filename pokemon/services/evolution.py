"""How a Pokémon is obtained by evolving: PokéAPI's evolution_details turned into readable text."""

REGIONS = ("alola", "galar", "hisui", "paldea")
GENDERS = {1: "female", 2: "male"}
PHYSICAL_STATS = {1: "Attack > Defense", 0: "Attack = Defense", -1: "Attack < Defense"}
# Triggers whose wording doesn't depend on the other fields.
TRIGGERS = {
    "shed": "Appears in an empty party slot when Nincada evolves",
    "spin": "Spin while holding a Sweet",
    "three-critical-hits": "Land three critical hits in one battle",
    "three-defeated-bisharp": "Defeat three Bisharp that hold a Leader's Crest",
    "gimmighoul-coins": "Level up with 999 Gimmighoul Coins",
    "meltan-candies": "Use 400 Meltan Candies",
    "tower-of-darkness": "Clear the Tower of Darkness",
    "tower-of-waters": "Clear the Tower of Waters",
}


def _title(resource):
    return resource["name"].replace("-", " ").title()


def _region(detail):
    """Region of the regional variant this entry applies to, or ""."""
    if detail.get("region"):
        return _title(detail["region"])
    for key in ("evolved_pokemon_form", "required_pokemon_form"):
        name = (detail.get(key) or {}).get("name", "")
        for region in REGIONS:
            if f"-{region}" in name:
                return region.title()
    return ""


def _base_text(detail):
    trigger = detail["trigger"]["name"]
    level = detail.get("min_level")
    if trigger == "level-up":
        return f"Level {level}" if level else "Level up"
    if trigger == "use-item" and detail.get("item"):
        return f"Use {_title(detail['item'])}"
    if trigger == "trade":
        return "Trade"
    if trigger == "in-battle-level-up":
        return f"Level {level} in battle"
    if trigger == "take-damage":
        return f"Take {detail.get('min_damage_taken')}+ damage without fainting"
    if trigger == "recoil-damage":
        return f"Lose {detail.get('min_damage_taken')}+ HP to recoil"
    if detail.get("used_move"):
        style = {"agile-style-move": " in Agile Style", "strong-style-move": " in Strong Style"}.get(trigger, "")
        return f"Use {_title(detail['used_move'])}{style} {detail.get('min_move_count') or 1} times"
    return TRIGGERS.get(trigger, trigger.replace("-", " ").title())


def requirement_text(detail):
    """One PokéAPI evolution_details entry as a line such as "Level up with 160+ friendship, at night"."""
    text = _base_text(detail)
    if detail["trigger"]["name"] in TRIGGERS:
        return text
    if detail.get("held_item"):
        text += f" holding {_title(detail['held_item'])}"
    if detail.get("known_move"):
        text += f" knowing {_title(detail['known_move'])}"
    if detail.get("known_move_type"):
        text += f" knowing a {_title(detail['known_move_type'])} move"
    if detail.get("min_happiness"):
        text += f" with {detail['min_happiness']}+ friendship"
    if detail.get("min_affection"):
        text += f" with {detail['min_affection']}+ affection"
    if detail.get("min_beauty"):
        text += f" with {detail['min_beauty']}+ beauty"

    extras = []
    if detail.get("time_of_day"):
        time = detail["time_of_day"].replace("-", " ")
        extras.append(f"during a {time}" if time == "full moon" else f"at {time}" if time in ("night", "dusk") else f"during the {time}")
    if detail.get("location"):
        extras.append(f"at {_title(detail['location'])}")
    if detail.get("near_special_rock"):
        extras.append("near a special rock")
    if detail.get("needs_overworld_rain"):
        extras.append("in rain")
    if detail.get("turn_upside_down"):
        extras.append("holding the console upside down")
    if detail.get("needs_multiplayer"):
        extras.append("in multiplayer")
    if detail.get("min_steps"):
        extras.append(f"after {detail['min_steps']} steps together")
    if detail.get("party_species"):
        extras.append(f"with {_title(detail['party_species'])} in the party")
    if detail.get("party_type"):
        extras.append(f"with a {_title(detail['party_type'])} type in the party")
    if detail.get("trade_species"):
        extras.append(f"for {_title(detail['trade_species'])}")
    if detail.get("gender") in GENDERS:
        extras.append(GENDERS[detail["gender"]])
    if detail.get("relative_physical_stats") is not None:
        extras.append(PHYSICAL_STATS[detail["relative_physical_stats"]])
    if detail.get("allowed_natures"):
        extras.append("depending on nature")
    chance = (detail.get("condition_expression") or {}).get("percentage_chance")
    if chance:
        extras.append(f"{chance}% chance")
    text = ", ".join([text, *extras])

    region = _region(detail)
    return f"{text} ({region})" if region else text


def _find(node, species, parent=None):
    if node["species"]["name"] == species:
        return parent, node
    for child in node.get("evolves_to", []):
        found = _find(child, species, node)
        if found:
            return found
    return None


def evolution_step(chain, species):
    """
    {"from": parent species, "methods": [text, ...]} for `species` within a PokéAPI chain node;
    {} for a first stage. Entries marked default are the current games' methods; older ones are dropped.
    """
    found = _find(chain, species)
    if not found or found[0] is None:
        return {}
    parent, node = found
    details = node.get("evolution_details", [])
    current = [d for d in details if d.get("is_default")] or details
    return {
        "from": parent["species"]["name"].capitalize(),
        "methods": list(dict.fromkeys(requirement_text(d) for d in current)),
    }
