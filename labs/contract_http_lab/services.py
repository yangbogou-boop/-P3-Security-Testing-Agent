"""Actual toy-service data and business policies, independent of oracle files."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    target: str
    operation_id: str
    allow_roles: tuple
    data: tuple


@dataclass(frozen=True)
class Service:
    identities: tuple  # (identity_ref, role)
    routes: tuple


def _route(target, operation_id, allow_roles, **data):
    return Route(target, operation_id, tuple(allow_roles), tuple(data.items()))


def _library():
    roles = (("anonymous", "guest"), ("member", "member"), ("librarian", "librarian"))
    shelves = (
        ("volume-a", "public-reading", ("member", "librarian")),
        ("volume-b", "reserve-reading", ("librarian",)),
    )
    routes = tuple(_route("/library/volumes/" + volume, "volume_read", allowed,
                          volume=volume, collection=collection, state="available")
                   for volume, collection, allowed in shelves)
    return Service(roles, routes)


def _facilities():
    roles = (("anonymous", "guest"), ("observer", "observer"), ("coordinator", "coordinator"))
    zones = (("north", "green", "maintenance-A"), ("south", "amber", "maintenance-B"))
    routes = []
    for area, signal, note in zones:
        # Only the north summary is shared with observer; coordinator has all reads.
        for view, indicator in (("summary", signal), ("detail", note)):
            permitted = ("coordinator", "observer") if (area, view) == ("north", "summary") else ("coordinator",)
            routes.append(_route("/facilities/" + area + "/status?view=" + view, "zone_status",
                                 permitted, area=area, view=view, indicator=indicator))
    return Service(roles, tuple(routes))


def _museum():
    # Holdout: two operations, multi-segment variables, different data fields.
    roles = (("anonymous", "guest"), ("docent", "docent"), ("curator", "curator"))
    exhibits = (
        ("obj-a", "Bronze vessel", "Bronze exhibit", ("docent", "curator")),
        ("obj-b", "Ceramic seal", "Ceramic seal", ("curator",)),
    )
    routes = []
    for exhibit, en, zh, readers in exhibits:
        for locale, caption in (("en", en), ("zh", zh)):
            routes.append(_route("/museum/exhibits/" + exhibit + "/labels/" + locale,
                                 "exhibit_label", readers, exhibit=exhibit, locale=locale, caption=caption))
    for day, window in (("mon", "09-11"), ("fri", "13-16")):
        for channel in ("desk", "api"):
            readers = ("docent", "curator") if channel == "desk" else ("curator",)
            routes.append(_route("/museum/schedule/" + day + "?channel=" + channel,
                                 "museum_schedule", readers, day=day, channel=channel, window=window))
    return Service(roles, tuple(routes))


SCENARIOS = ("library", "facilities", "museum")


def service_for(name):
    if name == "library":
        return _library()
    if name == "facilities":
        return _facilities()
    if name == "museum":
        return _museum()
    raise ValueError("UNKNOWN_LAB_SCENARIO")


def application_response(route, identity_ref, roles):
    # The independently authored oracle is never imported or called here.
    if identity_ref == "anonymous":
        return 401, {"error": "UNAUTHENTICATED"}
    if roles[identity_ref] not in route.allow_roles:
        return 403, {"error": "FORBIDDEN"}
    return 200, dict(route.data)
