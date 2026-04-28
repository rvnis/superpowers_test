from app.services.segment_calculator import calculate_standalone_segments, calculate_yoy

def test_q1_standalone_equals_cumulative():
    cumulative = [
        {"segment_name": "事業A", "revenue": 1000, "operating_profit": 100},
        {"segment_name": "全社合計", "revenue": 2000, "operating_profit": 200},
    ]
    result = calculate_standalone_segments(quarter=1, cumulative=cumulative, prev_cumulative=None)
    assert result[0]["revenue"] == 1000
    assert result[0]["operating_profit"] == 100

def test_q2_standalone_is_difference():
    q2_cum = [
        {"segment_name": "事業A", "revenue": 3000, "operating_profit": 250},
        {"segment_name": "全社合計", "revenue": 5000, "operating_profit": 400},
    ]
    q1_cum = [
        {"segment_name": "事業A", "revenue": 1000, "operating_profit": 100},
        {"segment_name": "全社合計", "revenue": 2000, "operating_profit": 200},
    ]
    result = calculate_standalone_segments(quarter=2, cumulative=q2_cum, prev_cumulative=q1_cum)
    assert result[0]["segment_name"] == "事業A"
    assert result[0]["revenue"] == 2000
    assert result[0]["operating_profit"] == 150
    assert result[1]["revenue"] == 3000

def test_segment_missing_in_prev_uses_cumulative():
    q2_cum = [{"segment_name": "新事業", "revenue": 500, "operating_profit": 50}]
    q1_cum = []
    result = calculate_standalone_segments(quarter=2, cumulative=q2_cum, prev_cumulative=q1_cum)
    assert result[0]["revenue"] == 500

def test_standalone_without_prev_quarter_returns_none():
    q3_cum = [{"segment_name": "事業A", "revenue": 6000, "operating_profit": 600}]
    result = calculate_standalone_segments(quarter=3, cumulative=q3_cum, prev_cumulative=None)
    assert result is None

def test_calculate_yoy():
    current = [{"segment_name": "事業A", "revenue": 1200, "operating_profit": 150}]
    previous = [{"segment_name": "事業A", "revenue": 1000, "operating_profit": 100}]
    result = calculate_yoy(current, previous)
    assert result[0]["revenue_yoy"] == 20.0
    assert result[0]["operating_profit_yoy"] == 50.0

def test_calculate_yoy_no_previous():
    current = [{"segment_name": "事業A", "revenue": 1200, "operating_profit": 150}]
    result = calculate_yoy(current, None)
    assert result[0]["revenue_yoy"] is None
