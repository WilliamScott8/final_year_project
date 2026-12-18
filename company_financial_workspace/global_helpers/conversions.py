CONVERSION_RATE_GBP_TO_EURO = 1.2

def gbp_to_euro(quantity_gbp: float) -> float:
    return quantity_gbp * CONVERSION_RATE_GBP_TO_EURO

def euro_to_gbp(quantity_euro: float) -> float:
    return quantity_euro / CONVERSION_RATE_GBP_TO_EURO