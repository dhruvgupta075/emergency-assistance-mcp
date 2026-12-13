"""Monetary conversion utilities for exact cent-level arithmetic."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union


def validate_amount(amount_usd: str) -> None:
    """
    Validate that a monetary amount is properly formatted and positive.
    
    Validates:
    - Amount is a valid numeric format
    - Amount is positive (> 0)
    - Amount has at most 2 decimal places
    
    Args:
        amount_usd: Monetary amount as a decimal string (e.g., "123.45")
    
    Raises:
        ValueError: If amount is not valid, not positive, or has too many decimal places
        
    Examples:
        >>> validate_amount("123.45")  # Valid
        >>> validate_amount("0.00")    # Raises ValueError: not positive
        >>> validate_amount("100.001") # Raises ValueError: too many decimals
    """
    # Check for valid numeric format
    try:
        decimal_amount = Decimal(amount_usd)
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid numeric format: '{amount_usd}' is not a valid decimal number")
    
    # Check for positive amount (> 0)
    if decimal_amount <= 0:
        raise ValueError(f"Amount must be positive: got {amount_usd}")
    
    # Check for proper decimal places (max 2)
    # Multiply by 100 and check if result is an integer
    cents_decimal = decimal_amount * 100
    if cents_decimal % 1 != 0:
        # Count decimal places for better error message
        sign, digits, exponent = decimal_amount.as_tuple()
        if exponent < 0:
            decimal_places = abs(exponent)
            raise ValueError(f"Amount cannot have more than 2 decimal places: got {decimal_places} in '{amount_usd}'")
        raise ValueError(f"Amount cannot have more than 2 decimal places")


def usd_to_cents(amount_usd: Union[str, Decimal]) -> int:
    """
    Convert USD amount to integer cents with validation.
    
    Args:
        amount_usd: USD amount as string (e.g., "123.45") or Decimal
        
    Returns:
        Integer cents (e.g., 12345)
        
    Raises:
        ValueError: If amount is invalid, negative, zero, or has more than 2 decimal places
        
    Examples:
        >>> usd_to_cents("123.45")
        12345
        >>> usd_to_cents("100.00")
        10000
        >>> usd_to_cents("0.01")
        1
    """
    try:
        # Convert to string for validation if needed
        if isinstance(amount_usd, str):
            amount_str = amount_usd
        elif isinstance(amount_usd, Decimal):
            amount_str = str(amount_usd)
        else:
            raise ValueError(f"Amount must be string or Decimal, got {type(amount_usd).__name__}")
        
        # Validate the amount using validate_amount
        validate_amount(amount_str)
        
        # Convert to Decimal and then to cents
        decimal_amount = Decimal(amount_str)
        return int(decimal_amount * 100)
        
    except InvalidOperation as e:
        raise ValueError(f"Invalid numeric format: {e}")


def cents_to_usd(amount_cents: int) -> str:
    """
    Convert integer cents to USD string with exactly 2 decimal places.
    
    Args:
        amount_cents: Integer cents (e.g., 12345)
        
    Returns:
        USD string with exactly 2 decimal places (e.g., "123.45")
        
    Raises:
        ValueError: If amount_cents is negative or not an integer
        
    Examples:
        >>> cents_to_usd(12345)
        '123.45'
        >>> cents_to_usd(10000)
        '100.00'
        >>> cents_to_usd(1)
        '0.01'
        >>> cents_to_usd(0)
        '0.00'
    """
    if not isinstance(amount_cents, int):
        raise ValueError(f"Amount must be an integer, got {type(amount_cents).__name__}")
    
    if amount_cents < 0:
        raise ValueError("Amount cannot be negative")
    
    # Convert cents to Decimal and divide by 100
    decimal_amount = Decimal(amount_cents) / 100
    
    # Format with exactly 2 decimal places using quantize
    formatted = str(decimal_amount.quantize(Decimal("0.01"), ROUND_HALF_UP))
    
    return formatted
