from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class QuoteResult(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    asset: str = Field(min_length=1)
    instrument_id: str | None = None
    source_label: str | None = None
    table_name: str | None = None
    source_time_raw: str | None = None
    purity: int | None = Field(default=None, ge=1, le=24)
    fineness: Literal[740, 750] | None = None
    amount: Decimal | None = Field(default=None, gt=0)

    currency: str | None = Field(default=None, min_length=1)
    unit: str | None = Field(default=None, min_length=1)
    market: str = Field(min_length=1)

    source_url: HttpUrl

    retrieval_timestamp: datetime
    source_update_timestamp: datetime | None = None

    mode: Literal["live", "fixture"]

    parse_status: Literal[
        "success",
        "missing_data",
        "ambiguous",
        "failed",
    ]

    @model_validator(mode="after")
    def validate_model(self):
        # Validate timestamp timezone awareness
        timestamps = [
            self.retrieval_timestamp,
            self.source_update_timestamp,
        ]

        for timestamp in timestamps:
            if timestamp is not None:
                if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                    raise ValueError("All timestamps must include timezone information")

        # Source update time cannot be later than retrieval time
        if (
            self.source_update_timestamp is not None
            and self.source_update_timestamp > self.retrieval_timestamp
        ):
            raise ValueError(
                "Source update timestamp cannot be later than retrieval timestamp"
            )

        # Validate amount and parse status consistency
        if self.parse_status == "success":
            if self.amount is None:
                raise ValueError("A successful result must contain an amount")

            if self.currency is None or self.unit is None:
                raise ValueError("A successful result must contain currency and unit")

        elif self.amount is not None:
            raise ValueError("A failed or ambiguous result cannot contain an amount")

        return self
