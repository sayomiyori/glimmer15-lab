class Customer:
    def __init__(self, email, quantity):
        self.email = email
        self.quantity = quantity


def create(email, quantity):
    if not isinstance(email, str) or "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("invalid email")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
        raise ValueError("quantity must be a positive integer")
    return Customer(email, quantity)
