"""Route summaries and recommendation ranking."""

from __future__ import annotations

from dataclasses import dataclass

from trips.domain.risk import RiskLevel


RISK_WEIGHT = {
    RiskLevel.LOW: 1,
    RiskLevel.MODERATE: 2,
    RiskLevel.HIGH: 3,
    RiskLevel.SEVERE: 4,
    RiskLevel.NO_TRAVEL: 5,
}


@dataclass(frozen=True)
class RouteScoreInput:
    route_id: str
    duration_minutes: float
    segment_risks: tuple[tuple[RiskLevel, float], ...]


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    duration_minutes: float
    no_travel_miles: float
    severe_miles: float
    high_miles: float
    moderate_miles: float
    low_miles: float
    unknown_miles: float
    average_risk: float | None
    max_risk: RiskLevel

    @property
    def ranking_key(self) -> tuple[float, float, float, float, float]:
        # Unknown average sorts last among otherwise equal routes.
        average = self.average_risk if self.average_risk is not None else 99.0
        return (
            self.no_travel_miles,
            self.severe_miles,
            self.high_miles,
            average,
            self.duration_minutes,
        )


@dataclass(frozen=True)
class Recommendation:
    route_id: str
    unsafe: bool
    reason: str


def summarize_route(score_input: RouteScoreInput) -> RouteSummary:
    buckets = {
        RiskLevel.NO_TRAVEL: 0.0,
        RiskLevel.SEVERE: 0.0,
        RiskLevel.HIGH: 0.0,
        RiskLevel.MODERATE: 0.0,
        RiskLevel.LOW: 0.0,
        RiskLevel.UNKNOWN: 0.0,
    }
    weighted = 0.0
    known_miles = 0.0
    max_risk = RiskLevel.UNKNOWN

    for risk, miles in score_input.segment_risks:
        if miles < 0:
            raise ValueError("segment miles must be >= 0")
        buckets[risk] += miles
        if risk is RiskLevel.UNKNOWN:
            continue
        weighted += RISK_WEIGHT[risk] * miles
        known_miles += miles
        if max_risk is RiskLevel.UNKNOWN or risk > max_risk:
            max_risk = risk

    average = None if known_miles == 0 else weighted / known_miles
    return RouteSummary(
        route_id=score_input.route_id,
        duration_minutes=score_input.duration_minutes,
        no_travel_miles=buckets[RiskLevel.NO_TRAVEL],
        severe_miles=buckets[RiskLevel.SEVERE],
        high_miles=buckets[RiskLevel.HIGH],
        moderate_miles=buckets[RiskLevel.MODERATE],
        low_miles=buckets[RiskLevel.LOW],
        unknown_miles=buckets[RiskLevel.UNKNOWN],
        average_risk=average,
        max_risk=max_risk,
    )


def recommend_route(summaries: list[RouteSummary]) -> Recommendation:
    if not summaries:
        raise ValueError("At least one route summary is required")

    winner = min(summaries, key=lambda item: item.ranking_key)
    unsafe = all(item.no_travel_miles > 0 for item in summaries)
    reason = _reason(winner, summaries)
    return Recommendation(route_id=winner.route_id, unsafe=unsafe, reason=reason)


def _reason(winner: RouteSummary, summaries: list[RouteSummary]) -> str:
    others = [item for item in summaries if item.route_id != winner.route_id]
    if not others:
        return f"{winner.route_id} is the only available route."

    best_other_nt = min(item.no_travel_miles for item in others)
    if winner.no_travel_miles < best_other_nt:
        return (
            f"{winner.route_id} has the fewest No Travel miles "
            f"({_fmt(winner.no_travel_miles)})."
        )

    best_other_severe = min(
        item.severe_miles for item in others if item.no_travel_miles == winner.no_travel_miles
    )
    if winner.severe_miles < best_other_severe:
        return (
            f"{winner.route_id} ties on No Travel miles and has the fewest "
            f"Severe miles ({_fmt(winner.severe_miles)})."
        )

    tied_severe = [
        item
        for item in others
        if item.no_travel_miles == winner.no_travel_miles
        and item.severe_miles == winner.severe_miles
    ]
    best_other_high = min(item.high_miles for item in tied_severe)
    if winner.high_miles < best_other_high:
        return (
            f"{winner.route_id} ties on No Travel and Severe miles and has "
            f"the fewest High miles ({_fmt(winner.high_miles)})."
        )

    tied_high = [
        item
        for item in tied_severe
        if item.high_miles == winner.high_miles
    ]
    winner_avg = winner.average_risk if winner.average_risk is not None else 99.0
    best_other_avg = min(
        item.average_risk if item.average_risk is not None else 99.0 for item in tied_high
    )
    if winner_avg < best_other_avg:
        return (
            f"{winner.route_id} ties on risk miles and has the lowest "
            f"average risk ({winner_avg:.2f})."
        )

    return (
        f"{winner.route_id} ties on weather risk and has the shortest "
        f"travel time ({_fmt(winner.duration_minutes)} minutes)."
    )


def _fmt(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")
