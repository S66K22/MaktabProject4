from pydantic import BaseModel, ConfigDict, Field


class RateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    asset: str = Field(min_length=1)
    purity: int | None = Field(default=None, ge=1, le=24)
    market: str = Field(min_length=1)
