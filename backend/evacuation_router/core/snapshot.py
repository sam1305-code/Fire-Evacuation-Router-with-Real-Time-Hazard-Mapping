"""Pure helpers for material route comparison and system-mode selection."""

from evacuation_router.models.hazard import HazardLevel
from evacuation_router.models.routing import RouteResult, RouteStatus
from evacuation_router.models.state import SystemMode


def routes_materially_differ(
    previous: RouteResult | None, current: RouteResult
) -> bool:
    """Return whether a stored route changed in a client-relevant way."""

    if previous is None:
        return True
    return (
        previous.selected_exit != current.selected_exit
        or previous.path != current.path
        or previous.status != current.status
        or previous.explanation != current.explanation
    )


def select_system_mode(
    routes: tuple[RouteResult, ...], hazard_levels: tuple[HazardLevel, ...]
) -> SystemMode:
    """Select mode using NO_SAFE_ROUTE > EMERGENCY > DEGRADED > NORMAL."""

    if any(
        route.status in {RouteStatus.NO_SAFE_ROUTE, RouteStatus.FALLBACK_ANALYSIS}
        for route in routes
    ):
        return SystemMode.NO_SAFE_ROUTE
    if any(level is HazardLevel.CRITICAL for level in hazard_levels):
        return SystemMode.EMERGENCY
    if any(route.status is not RouteStatus.SAFE_ROUTE for route in routes) or any(
        level is HazardLevel.UNKNOWN for level in hazard_levels
    ):
        return SystemMode.DEGRADED
    return SystemMode.NORMAL
