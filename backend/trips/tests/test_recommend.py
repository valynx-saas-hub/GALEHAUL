from trips.domain.recommend import RouteSummary, recommend_route, summarize_route
from trips.domain.recommend import RouteScoreInput
from trips.domain.risk import RiskLevel


def _summary(**overrides) -> RouteSummary:
    payload = {
        "route_id": "route",
        "duration_minutes": 100,
        "no_travel_miles": 0,
        "severe_miles": 0,
        "high_miles": 0,
        "moderate_miles": 0,
        "low_miles": 100,
        "unknown_miles": 0,
        "average_risk": 1.0,
        "max_risk": RiskLevel.LOW,
    }
    payload.update(overrides)
    return RouteSummary(**payload)


def test_s3_ranking_prefers_fewer_severe_miles_over_high_and_time():
    route_a = _summary(
        route_id="A",
        no_travel_miles=0,
        severe_miles=40,
        high_miles=10,
        average_risk=3.1,
        duration_minutes=18 * 60,
        max_risk=RiskLevel.SEVERE,
    )
    route_b = _summary(
        route_id="B",
        no_travel_miles=0,
        severe_miles=12,
        high_miles=30,
        average_risk=2.8,
        duration_minutes=20 * 60,
        max_risk=RiskLevel.SEVERE,
    )
    route_c = _summary(
        route_id="C",
        no_travel_miles=5,
        severe_miles=0,
        high_miles=0,
        average_risk=1.5,
        duration_minutes=17 * 60,
        max_risk=RiskLevel.NO_TRAVEL,
    )

    result = recommend_route([route_a, route_b, route_c])
    assert result.route_id == "B"
    assert result.unsafe is False
    assert "Severe miles" in result.reason


def test_no_travel_miles_outrank_severe_miles():
    safer = _summary(route_id="safe", no_travel_miles=0, severe_miles=80, duration_minutes=900)
    illegal = _summary(route_id="illegal", no_travel_miles=1, severe_miles=0, duration_minutes=100)
    result = recommend_route([illegal, safer])
    assert result.route_id == "safe"


def test_all_no_travel_routes_still_recommend_least_bad_and_flag_unsafe():
    worse = _summary(route_id="worse", no_travel_miles=40, severe_miles=0)
    better = _summary(route_id="better", no_travel_miles=10, severe_miles=5)
    result = recommend_route([worse, better])
    assert result.route_id == "better"
    assert result.unsafe is True


def test_s4_average_risk_then_duration():
    higher_avg = _summary(route_id="avg", average_risk=2.4, duration_minutes=100)
    slower = _summary(route_id="slow", average_risk=2.1, duration_minutes=140)
    faster = _summary(route_id="fast", average_risk=2.1, duration_minutes=90)

    assert recommend_route([higher_avg, slower]).route_id == "slow"
    assert recommend_route([slower, faster]).route_id == "fast"


def test_summarize_route_weights_miles_and_excludes_unknown_from_average():
    summary = summarize_route(
        RouteScoreInput(
            route_id="route_1",
            duration_minutes=120,
            segment_risks=(
                (RiskLevel.LOW, 50),
                (RiskLevel.SEVERE, 25),
                (RiskLevel.UNKNOWN, 25),
                (RiskLevel.LOW, 0),
            ),
        )
    )
    assert summary.low_miles == 50
    assert summary.severe_miles == 25
    assert summary.unknown_miles == 25
    assert summary.average_risk == ((1 * 50) + (4 * 25)) / 75
    assert summary.max_risk is RiskLevel.SEVERE
