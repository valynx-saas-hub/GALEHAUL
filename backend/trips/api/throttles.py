from rest_framework.throttling import AnonRateThrottle


class HealthThrottle(AnonRateThrottle):
    # DRF AnonRateThrottle defaults every subclass to scope "anon", which
    # would put health, suggest, and analyze in one shared 20/min bucket.
    scope = "health"
    rate = "60/min"


class AnalyzeThrottle(AnonRateThrottle):
    scope = "analyze"
    rate = "20/min"


class SuggestThrottle(AnonRateThrottle):
    scope = "suggest"
    rate = "40/min"


class HeatmapThrottle(AnonRateThrottle):
    scope = "heatmap"
    rate = "10/min"
