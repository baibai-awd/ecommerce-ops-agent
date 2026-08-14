from app.data_loader import _coerce_value


def test_coerce_value_converts_integer_like_numeric_fields_to_int():
    assert _coerce_value("stock", "42") == 42
    assert isinstance(_coerce_value("stock", "42"), int)


def test_coerce_value_keeps_decimal_numeric_fields_as_float():
    assert _coerce_value("refund_amount", "12.5") == 12.5
    assert isinstance(_coerce_value("refund_amount", "12.5"), float)


def test_coerce_value_strips_non_numeric_strings():
    assert _coerce_value("product_name", "  智能保温杯  ") == "智能保温杯"
