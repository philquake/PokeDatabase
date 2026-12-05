"""Read-only JSON API over the stored data (mounted at /api/)."""

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.urls import path, reverse
from django.views.decorators.http import require_GET

from pokemon.models import Ability, Item, Move, Pokemon
from pokemon.services.data import ability_to_dict, item_to_dict, move_to_dict, pokemon_to_dict
from pokemon.services.types import TYPES, type_matchups

PER_PAGE = 50


def _not_found(what):
    return JsonResponse({"error": f"{what} not found"}, status=404)


def _page(request, queryset, to_row):
    page = Paginator(queryset, PER_PAGE).get_page(request.GET.get("page"))
    return JsonResponse({
        "count": page.paginator.count,
        "page": page.number,
        "pages": page.paginator.num_pages,
        "results": [to_row(obj) for obj in page],
    })


def _with_type(slug):
    """Stored Pokemon having a type; filtered in Python because SQLite can't search inside the JSON list."""
    return [p for p in Pokemon.objects.all() if slug in (t.lower() for t in p.types)]


@require_GET
def index(request):
    return JsonResponse({
        name: request.build_absolute_uri(reverse(f"api_{name}"))
        for name in ("pokemon", "types", "moves", "abilities", "items")
    })


@require_GET
def pokemon_list(request):
    stored = Pokemon.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        stored = stored.filter(name__icontains=q)
    type_slug = request.GET.get("type", "").strip().lower()
    if type_slug:
        stored = stored.filter(pk__in=[p.pk for p in _with_type(type_slug)])
    return _page(request, stored, lambda p: {
        "pokedex_number": p.pokedex_number, "name": p.name, "types": p.types, "image": p.image,
        "url": request.build_absolute_uri(reverse("api_pokemon_detail", args=[p.name])),
    })


@require_GET
def pokemon_detail(request, key):
    """`key` is a name (any case) or a National Dex number."""
    if key.isdecimal() and len(key) <= 6:
        pokemon = Pokemon.objects.filter(pokedex_number=int(key)).first()
    else:
        pokemon = Pokemon.objects.filter(name__iexact=key).first()
    if pokemon is None:
        return _not_found("Pokemon")
    return JsonResponse(pokemon_to_dict(pokemon, include_related=True, form_moves=False))


@require_GET
def types(request):
    return JsonResponse({"results": [
        {"name": slug.title(), "url": request.build_absolute_uri(reverse("api_type_detail", args=[slug]))}
        for slug in TYPES
    ]})


@require_GET
def type_detail(request, name):
    slug = name.lower()
    if slug not in TYPES:
        return _not_found("Type")
    return JsonResponse({
        "name": slug.title(),
        "matchups": type_matchups(slug),
        "pokemon": [p.name for p in _with_type(slug)],
    })


def _named_resource(name, model, to_dict):
    """List and detail routes for Move / Ability / Item, which are all looked up by name."""
    @require_GET
    def listing(request):
        stored = model.objects.order_by("name")
        q = request.GET.get("q", "").strip().replace("-", " ")
        if q:
            stored = stored.filter(name__icontains=q)
        return _page(request, stored, to_dict)

    @require_GET
    def detail(request, slug):
        obj = model.objects.filter(name__iexact=slug.replace("-", " ")).first()
        return JsonResponse(to_dict(obj)) if obj else _not_found(model.__name__)

    return [
        path(f"{name}/", listing, name=f"api_{name}"),
        path(f"{name}/<str:slug>/", detail, name=f"api_{name}_detail"),
    ]


urlpatterns = [
    path("", index, name="api_index"),
    path("pokemon/", pokemon_list, name="api_pokemon"),
    path("pokemon/<str:key>/", pokemon_detail, name="api_pokemon_detail"),
    path("types/", types, name="api_types"),
    path("types/<str:name>/", type_detail, name="api_type_detail"),
    *_named_resource("moves", Move, move_to_dict),
    *_named_resource("abilities", Ability, ability_to_dict),
    *_named_resource("items", Item, item_to_dict),
]
