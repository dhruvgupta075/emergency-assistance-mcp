"""
Unit tests for monetary conversion and validation utilities.

Tests cover:
- Valid conversions between USD and cents
- Validation of positive amounts
- Validation of decimal places (max 2)
- Edge cases and error conditions
"""

import pytest
from decimal import Decimal
from emergency_assistance.utils import usd_to_cents, cents_to_usd, validate_amount


class TestValidateAmount:
    """Tests for the validate_amount function."""
    
    def test_valid_amounts(self):
        """Valid amounts should not raise any errors."""
        validate_amount("100.00")
        validate_amount("0.01")
        validate_amount("999999.99")
        validate_amount("123.45")
        validate_amount("100")  # No decimal places is valid
        validate_amount("50.5")  # One decimal place is valid
    
    def test_zero_amount_raises_error(self):
        """Zero amount should raise ValueError."""
        with pytest.raises(ValueError, match="Amount must be positive"):
            validate_amount("0.00")
        
        with pytest.raises(ValueError, match="Amount must be positive"):
            validate_amount("0")
    
    def test_negative_amount_raises_error(self):
        """Negative amounts should raise ValueError."""
        with pytest.raises(ValueError, match="Amount must be positive"):
            validate_amount("-100.00")
        
        with pytest.raises(ValueError, match="Amount must be positive"):
            validate_amount("-0.01")
    
    def test_too_many_decimal_places_raises_error(self):
        """Amounts with more than 2 decimal places should raise ValueError."""
        with pytest.raises(ValueError, match="cannot have more than 2 decimal places"):
            validate_amount("100.001")
        
        with pytest.raises(ValueError, match="cannot have more than 2 decimal places"):
            validate_amount("123.456")
        
        with pytest.raises(ValueError, match="cannot have more than 2 decimal places"):
            validate_amount("0.0001")
    
    def test_invalid_format_raises_error(self):
        """Invalid numeric formats should raise ValueError."""
        with pytest.raises(ValueError, match="Invalid numeric format"):
            validate_amount("abc")
        
        with pytest.raises(ValueError, match="Invalid numeric format"):
            validate_amount("12.34.56")
        
        with pytest.raises(ValueError, match="Invalid numeric format"):
            validate_amount("")
        
        with pytest.raises(ValueError, match="Invalid numeric format"):
            validate_amount("$123.45")


class TestUsdToCents:
    """Tests for the usd_to_cents conversion function."""
    
    def test_basic_conversion(self):
        """Basic USD to cents conversions."""
        assert usd_to_cents("100.00") == 10000
        assert usd_to_cents("123.45") == 12345
        assert usd_to_cents("0.01") == 1
        assert usd_to_cents("999999.99") == 99999999
    
    def test_no_decimal_places(self):
        """Conversion of amounts without decimal places."""
        assert usd_to_cents("100") == 10000
        assert usd_to_cents("1") == 100
        assert usd_to_cents("50") == 5000
    
    def test_one_decimal_place(self):
        """Conversion of amounts with one decimal place."""
        assert usd_to_cents("100.5") == 10050
        assert usd_to_cents("0.5") == 50
        assert usd_to_cents("123.4") == 12340
    
    def test_two_decimal_places(self):
        """Conversion of amounts with two decimal places."""
        assert usd_to_cents("100.00") == 10000
        assert usd_to_cents("100.50") == 10050
        assert usd_to_cents("123.45") == 12345
    
    def test_zero_raises_error(self):
        """Zero amount should raise ValueError."""
        with pytest.raises(ValueError, match="Amount must be positive"):
            usd_to_cents("0.00")
    
    def test_negative_raises_error(self):
        """Negative amounts should raise ValueError."""
        with pytest.raises(ValueError, match="Amount must be positive"):
            usd_to_cents("-100.00")
    
    def test_too_many_decimals_raises_error(self):
        """More than 2 decimal places should raise ValueError."""
        with pytest.raises(ValueError, match="cannot have more than 2 decimal places"):
            usd_to_cents("100.001")
    
    def test_invalid_format_raises_error(self):
        """Invalid formats should raise ValueError."""
        with pytest.raises(ValueError, match="Invalid numeric format"):
            usd_to_cents("not-a-number")


class TestCentsToUsd:
    """Tests for the cents_to_usd conversion function."""
    
    def test_basic_conversion(self):
        """Basic cents to USD conversions."""
        assert cents_to_usd(10000) == "100.00"
        assert cents_to_usd(12345) == "123.45"
        assert cents_to_usd(1) == "0.01"
        assert cents_to_usd(99999999) == "999999.99"
    
    def test_even_dollar_amounts(self):
        """Conversion of even dollar amounts (no cents)."""
        assert cents_to_usd(10000) == "100.00"
        assert cents_to_usd(100) == "1.00"
        assert cents_to_usd(5000) == "50.00"
    
    def test_odd_cent_amounts(self):
        """Conversion of amounts with odd cents."""
        assert cents_to_usd(10050) == "100.50"
        assert cents_to_usd(50) == "0.50"
        assert cents_to_usd(12340) == "123.40"
    
    def test_zero_cents(self):
        """Zero cents should convert to 0.00."""
        assert cents_to_usd(0) == "0.00"
    
    def test_formatting_exactly_two_decimals(self):
        """All results should have exactly 2 decimal places."""
        # Test that trailing zeros are preserved
        assert cents_to_usd(100) == "1.00"
        assert cents_to_usd(1000) == "10.00"
        assert cents_to_usd(10) == "0.10"
        assert cents_to_usd(1) == "0.01"


class TestRoundTrip:
    """Tests for round-trip conversions (USD -> cents -> USD)."""
    
    def test_round_trip_conversions(self):
        """Converting USD to cents and back should preserve the value."""
        amounts = ["100.00", "123.45", "0.01", "999999.99", "50.50", "1.00"]
        
        for amount in amounts:
            cents = usd_to_cents(amount)
            result = cents_to_usd(cents)
            assert result == amount
    
    def test_round_trip_normalization(self):
        """Round trip should normalize formatting (add trailing zeros)."""
        # "100" -> 10000 cents -> "100.00"
        assert cents_to_usd(usd_to_cents("100")) == "100.00"
        
        # "50.5" -> 5050 cents -> "50.50"
        assert cents_to_usd(usd_to_cents("50.5")) == "50.50"


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    def test_very_small_amount(self):
        """Test minimum valid amount (1 cent)."""
        assert usd_to_cents("0.01") == 1
        assert cents_to_usd(1) == "0.01"
    
    def test_very_large_amount(self):
        """Test large amounts."""
        large_amount = "999999.99"
        cents = usd_to_cents(large_amount)
        assert cents == 99999999
        assert cents_to_usd(cents) == large_amount
    
    def test_leading_zeros(self):
        """Leading zeros should be handled correctly."""
        assert usd_to_cents("0100.00") == 10000
        assert usd_to_cents("00.01") == 1
    
    def test_trailing_zeros_in_input(self):
        """Trailing zeros in input should be valid."""
        assert usd_to_cents("100.00") == 10000
        assert usd_to_cents("100.50") == 10050
