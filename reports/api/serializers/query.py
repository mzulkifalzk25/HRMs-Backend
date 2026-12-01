from rest_framework import serializers


class ReportQuerySerializer(serializers.Serializer):
    """Common report query (J): `from`, `to` required (inclusive), optional filters."""

    from_ = serializers.DateField()
    to = serializers.DateField()
    department = serializers.UUIDField(required=False)
    team = serializers.UUIDField(required=False)
    employee = serializers.UUIDField(required=False)

    def to_internal_value(self, data):
        data = {key: data.get(key) for key in data}
        if "from" in data:
            data["from_"] = data.pop("from")
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["to"] < attrs["from_"]:
            raise serializers.ValidationError("The end date must be on or after the start date.")
        return attrs
