from dataclasses import dataclass
from typing import Optional


@dataclass
class Car:
    url: str
    first_seen: str
    listing_date: Optional[str]
    make: Optional[str]
    model: Optional[str]
    year: Optional[int]
    price: Optional[float]
    mileage: Optional[int]
    fuel: Optional[str]
    transmission: Optional[str]
    engine_capacity: Optional[int]
    power: Optional[int]
