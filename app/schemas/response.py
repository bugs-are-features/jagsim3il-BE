from typing import Any

from pydantic import BaseModel, ConfigDict, model_serializer


class ApiResponse(BaseModel):
    model_config = ConfigDict(exclude_none=True)

    code: int
    message: str
    data: Any | None = None

    @model_serializer(mode="wrap")
    def _serialize(self, handler):
        result = handler(self)
        if result.get("data") is None:
            result.pop("data", None)
        return result
