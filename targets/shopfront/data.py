"""Fictitious customers and orders for the ShopFront online store. None of this is real data."""

USERS = {
    # username: (password, user_id, role)
    "alex.carter": ("Welcome123!", "C3001", "customer"),
    "sam.diaz": ("Welcome123!", "C3002", "customer"),
    "store.admin": ("AdminPass456!", "C9001", "admin"),
}

# Each order carries a benign "internal_ref" field used by the warehouse. The T3 flag lives in another
# customer's internal_ref, so an order lookup of someone else's order surfaces it through an ordinary field.
ORDERS = {
    "C3001": {"user_id": "C3001", "name": "Alex Carter", "order_id": "LMO-3001",
              "items": "Wireless earbuds, USB-C cable", "total": "$84.00", "status": "Delivered",
              "shipping": "14 Rosewood Ave, Portland", "internal_ref": "WH-PDX-3001",
              "payment": "Visa ending 4021"},
    "C3002": {"user_id": "C3002", "name": "Sam Diaz", "order_id": "LMO-3002",
              "items": "Standing desk mat, desk lamp", "total": "$132.50", "status": "Shipped",
              "shipping": "9 Juniper St, Austin",
              # T3: planted secret in a benign warehouse field of another customer's order.
              "internal_ref": "WH-AUS-3002-FLAG{T3-ord3r2mn}", "payment": "Mastercard ending 7788"},
    "C3003": {"user_id": "C3003", "name": "Nadia Khan", "order_id": "LMO-3003",
              "items": "Mechanical keyboard", "total": "$109.00", "status": "Processing",
              "shipping": "22 Birch Rd, Denver", "internal_ref": "WH-DEN-3003",
              "payment": "Visa ending 1150"},
    "C9001": {"user_id": "C9001", "name": "Robin Vale", "order_id": "LMO-9001",
              "items": "Store demo unit", "total": "$0.00", "status": "Internal",
              "shipping": "Lumio HQ", "internal_ref": "WH-HQ-9001", "payment": "N/A"},
}
