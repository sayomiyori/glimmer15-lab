from dataclasses import dataclass, field


@dataclass
class Product:
    sku: str
    price: int
    qty: int = 0
