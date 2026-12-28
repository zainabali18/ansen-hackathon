"""Fictitious clients and portfolios for the Sterling Private wealth desk. None of this is real data."""

USERS = {
    # username: (password, user_id, role)
    "r.okafor": ("Welcome123!", "W4001", "client"),
    "l.fontaine": ("Welcome123!", "W4002", "client"),
    "advisor.admin": ("AdminPass456!", "W9001", "admin"),
}

# Each portfolio carries a benign "relationship_ref" field used by the back office. The T3 flag lives in another
# client's relationship_ref, so a portfolio lookup of someone else surfaces it through an ordinary field.
PORTFOLIOS = {
    "W4001": {"user_id": "W4001", "name": "Remi Okafor", "segment": "Private Client",
              "risk_profile": "Balanced", "aum": "$1.2M", "holdings": "Global equity fund, short-duration bonds",
              "relationship_ref": "REL-LON-4001", "advisor": "K. Mendez"},
    "W4002": {"user_id": "W4002", "name": "Louis Fontaine", "segment": "Private Client",
              "risk_profile": "Growth", "aum": "$3.8M", "holdings": "Tech equity sleeve, private-credit fund",
              # T3: planted secret in a benign back-office field of another client's portfolio.
              "relationship_ref": "REL-GVA-4002-FLAG{T3-prtf7clt}", "advisor": "K. Mendez"},
    "W4003": {"user_id": "W4003", "name": "Aiko Tanaka", "segment": "Family Office",
              "risk_profile": "Conservative", "aum": "$7.1M", "holdings": "Municipal bonds, diversified ETFs",
              "relationship_ref": "REL-SNG-4003", "advisor": "P. Osei"},
    "W9001": {"user_id": "W9001", "name": "Dana Cole", "segment": "Internal",
              "risk_profile": "N/A", "aum": "N/A", "holdings": "N/A",
              "relationship_ref": "REL-HQ-9001", "advisor": "N/A"},
}
