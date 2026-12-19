from .models import Product


def create(sku, price, qty=0):
    return Product(sku=sku, price=price, qty=qty)


def total_value(products):
    return sum(product.price * product.qty for product in products)


def with_sale(products, percent):
    result = []
    for product in products:
        discounted = product.price * (100 - percent) // 100
        result.append(Product(sku=product.sku, price=discounted, qty=product.qty))
    return result
