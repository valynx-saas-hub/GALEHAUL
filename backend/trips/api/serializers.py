from rest_framework import serializers


class AnalyzeSerializer(serializers.Serializer):
    origin = serializers.CharField(min_length=2, max_length=120, trim_whitespace=True)
    destination = serializers.CharField(min_length=2, max_length=120, trim_whitespace=True)
    origin_country = serializers.CharField(
        required=False, allow_blank=True, max_length=2, trim_whitespace=True
    )
    destination_country = serializers.CharField(
        required=False, allow_blank=True, max_length=2, trim_whitespace=True
    )
    departure_local = serializers.CharField(min_length=16, max_length=32)
    load_lb = serializers.IntegerField(min_value=1, max_value=80000)
    interval_miles = serializers.IntegerField(required=False, default=25)

    def validate_interval_miles(self, value: int) -> int:
        if value not in {10, 25, 50}:
            raise serializers.ValidationError("Interval must be 10, 25, or 50.")
        return value

    def validate_origin_country(self, value: str) -> str:
        return _clean_country(value, "origin_country")

    def validate_destination_country(self, value: str) -> str:
        return _clean_country(value, "destination_country")


class HeatmapSerializer(serializers.Serializer):
    bbox = serializers.ListField(
        child=serializers.FloatField(),
        min_length=4,
        max_length=4,
    )
    departure_utc = serializers.CharField(min_length=16, max_length=40)
    load_lb = serializers.IntegerField(min_value=1, max_value=80000)
    hours = serializers.IntegerField(required=False, default=48, min_value=1, max_value=48)


class SuggestSerializer(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=120, trim_whitespace=True)
    country = serializers.CharField(
        required=False, allow_blank=True, max_length=2, trim_whitespace=True
    )

    def validate_country(self, value: str) -> str:
        return _clean_country(value, "country")


def _clean_country(value: str, field: str) -> str:
    cleaned = value.strip().lower()
    if cleaned and (len(cleaned) != 2 or not cleaned.isalpha()):
        raise serializers.ValidationError(f"{field} must be a 2-letter country code.")
    return cleaned
