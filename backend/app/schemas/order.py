from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Name = Annotated[str, Field(min_length=1, max_length=80)]
Price = Annotated[int, Field(ge=0, le=100000)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Option(Model):
    id: ID
    name: Name
    category: Name
    cents: Price
    available: bool = True


class Dish(Model):
    id: ID
    name: Name
    cents: Price
    tax_bps: int = Field(ge=0, le=10000)
    available: bool = True
    aliases: list[Name] = []
    required: list[Name] = []
    options: list[Option] = []

    @model_validator(mode="after")
    def validate_options(self) -> Dish:
        if len({o.id for o in self.options}) != len(self.options) or set(
            self.required
        ) - {o.category for o in self.options}:
            raise ValueError("invalid option groups")
        return self


class Menu(Model):
    items: list[Dish] = Field(min_length=1)

    @model_validator(mode="after")
    def unique(self) -> Menu:
        if len(self.index()) != len(self.items):
            raise ValueError("duplicate item")
        return self

    def index(self) -> dict[str, Dish]:
        return {i.id: i for i in self.items}


class Pick(Model):
    item_id: ID
    quantity: int = Field(ge=1, le=20)
    modifiers: list[ID] = Field(default_factory=list, max_length=10)
