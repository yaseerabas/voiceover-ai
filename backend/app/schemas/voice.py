"""Voice catalog schema."""
from pydantic import BaseModel


class VoiceRead(BaseModel):
    id: str
    name: str
    gender: str
    use_cases: list[str]
