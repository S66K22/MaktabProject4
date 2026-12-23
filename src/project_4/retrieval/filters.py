from datetime import datetime

from qdrant_client import models


def build_qdrant_filter(filter_spec: dict | None) -> models.Filter | None:
    if filter_spec is None:
        return None

    if not isinstance(filter_spec, dict):
        raise TypeError("filter_spec must be dict or None")

    if not filter_spec:
        return None

    unsupported_keys = set(filter_spec) - {"must"}
    if unsupported_keys:
        raise ValueError(f"Unsupported filter keys: {unsupported_keys}")

    musts = filter_spec.get("must")
    if not isinstance(musts, list):
        raise TypeError("'must' must be a list")

    conditions = []

    for index, must in enumerate(musts):
        if not isinstance(must, dict):
            raise TypeError(f"must[{index}] must be a dict")

        unsupported_keys = set(must) - {"key", "match", "range"}
        if unsupported_keys:
            raise ValueError(f"Unsupported keys in must[{index}]: {unsupported_keys}")

        field_name = must.get("key")
        if not isinstance(field_name, str):
            raise TypeError(f"must[{index}].key must be a string")

        field_name = field_name.strip()
        if not field_name:
            raise ValueError(f"must[{index}].key must not be blank")

        if ("match" in must) == ("range" in must):
            raise ValueError(
                "Each condition must contain exactly one of match or range"
            )

        if "range" in must:
            bounds = must["range"]
            if field_name != "published_at":
                raise ValueError("Datetime ranges are supported only for published_at")
            if not isinstance(bounds, dict):
                raise TypeError("range must be a dict")
            if not bounds or set(bounds) - {"gt", "gte", "lt", "lte"}:
                raise ValueError("range requires gt, gte, lt, or lte bounds")
            if {"gt", "gte"} <= set(bounds) or {"lt", "lte"} <= set(bounds):
                raise ValueError("Use only one lower and one upper bound")
            parsed = {}
            for operator, timestamp in bounds.items():
                if not isinstance(timestamp, str):
                    raise TypeError("Datetime bounds must be ISO timestamp strings")
                value = datetime.fromisoformat(timestamp)
                if value.utcoffset() is None:
                    raise ValueError("Datetime bounds must include a timezone")
                parsed[operator] = value
            lower = parsed.get("gt", parsed.get("gte"))
            upper = parsed.get("lt", parsed.get("lte"))
            if (
                lower is not None
                and upper is not None
                and (
                    lower > upper
                    or (lower == upper and ("gt" in parsed or "lt" in parsed))
                )
            ):
                raise ValueError("Datetime range is empty or reversed")
            conditions.append(
                models.FieldCondition(
                    key=f"metadata.{field_name}", range=models.DatetimeRange(**parsed)
                )
            )
            continue

        match = must.get("match")
        if not isinstance(match, dict):
            raise TypeError(f"must[{index}].match must be a dict")

        if set(match) != {"value"}:
            raise ValueError(f"must[{index}].match must contain only 'value'")

        value = match["value"]

        if not isinstance(value, (str, int, bool)):
            raise TypeError(f"must[{index}].match.value must be str, int, or bool")

        if isinstance(value, str) and not value.strip():
            raise ValueError(f"must[{index}].match.value must not be blank")

        conditions.append(
            models.FieldCondition(
                key=f"metadata.{field_name}",
                match=models.MatchValue(value=value),
            )
        )

    return models.Filter(must=conditions)
