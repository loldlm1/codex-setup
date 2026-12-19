"""Use the same precision for approved amounts and reported image costs."""
from decimal import Decimal, InvalidOperation
import re


WHOLE_DIGITS = 12
FRACTION_DIGITS = 9
USD = re.compile(rf"[0-9]{{1,{WHOLE_DIGITS}}}(?:\.[0-9]{{1,{FRACTION_DIGITS}}})?")


def usd(value):
    if not USD.fullmatch(value):
        raise ValueError("Use a known USD amount with up to nine decimal places.")
    return Decimal(value)


def total_usd(value):
    """Only total limits and their remaining balances can be unlimited."""
    return Decimal("Infinity") if value == "unlimited" else usd(value)


def response_decimal(number):
    try:
        return Decimal(number)
    except InvalidOperation:
        # A JSON exponent outside Decimal's range is unusable as cost evidence.
        return Decimal("NaN")


def reported_usd(value):
    if isinstance(value, Decimal):
        # Bound both ends before expanding a provider-supplied exponent.
        if (not value.is_finite() or value.adjusted() >= WHOLE_DIGITS
                or value.as_tuple().exponent < -FRACTION_DIGITS):
            return None
        value = format(value, "f")
    elif type(value) is int:
        value = str(value)
    if isinstance(value, str) and USD.fullmatch(value):
        return value
