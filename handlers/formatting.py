def format_liters(value: float) -> str:
    rounded_value = round(float(value), 2)
    return f"{rounded_value:.2f}".rstrip("0").rstrip(".")
