from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "CAD": "CA$",
    "AUD": "A$",
    "JPY": "¥",
}


@register.filter
def money(value, currency="INR"):
    """Format a stored amount using the user's currency without converting its value."""
    code = str(currency or "INR").upper()
    try:
        amount = Decimal(str(value))
        places = 0 if code == "JPY" else 2
        amount = amount.quantize(Decimal(1).scaleb(-places))
        formatted = f"{amount:,.{places}f}"
    except (InvalidOperation, TypeError, ValueError):
        return value
    symbol = CURRENCY_SYMBOLS.get(code)
    if symbol:
        return f"{symbol}{formatted}"
    return f"{code} {formatted}"
