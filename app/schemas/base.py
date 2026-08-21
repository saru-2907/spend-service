from pydantic import BaseModel, ConfigDict

class BaseSchema(BaseModel):
    """
    Base Pydantic model configuration for all DTOs.
    Enables ORM serialization compatibility (from_attributes=True).
    """
    model_config = ConfigDict(from_attributes=True)
