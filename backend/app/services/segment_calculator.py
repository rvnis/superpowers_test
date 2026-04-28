"""Quarterly standalone calculation and YoY comparison for segment data."""


def calculate_standalone_segments(
    quarter: int,
    cumulative: list[dict],
    prev_cumulative: list[dict] | None,
) -> list[dict] | None:
    """Calculate quarterly standalone values from cumulative data.

    Args:
        quarter: Current quarter (1-4).
        cumulative: Current quarter cumulative segment data.
        prev_cumulative: Previous quarter cumulative segment data.

    Returns:
        List of standalone segment dicts, or None if prev data needed but missing.
    """
    if quarter == 1:
        return [
            {"segment_name": s["segment_name"], "revenue": s.get("revenue"), "operating_profit": s.get("operating_profit")}
            for s in cumulative
        ]

    if prev_cumulative is None:
        return None

    prev_by_name = {s["segment_name"]: s for s in prev_cumulative}
    result = []
    for seg in cumulative:
        name = seg["segment_name"]
        prev = prev_by_name.get(name)
        if prev is None:
            result.append({"segment_name": name, "revenue": seg.get("revenue"), "operating_profit": seg.get("operating_profit")})
        else:
            rev = None
            if seg.get("revenue") is not None and prev.get("revenue") is not None:
                rev = seg["revenue"] - prev["revenue"]
            op = None
            if seg.get("operating_profit") is not None and prev.get("operating_profit") is not None:
                op = seg["operating_profit"] - prev["operating_profit"]
            result.append({"segment_name": name, "revenue": rev, "operating_profit": op})
    return result


def calculate_yoy(
    current: list[dict],
    previous: list[dict] | None,
) -> list[dict]:
    """Calculate year-over-year change percentages.

    Args:
        current: Current period segment data.
        previous: Previous year same period segment data.

    Returns:
        List of segment dicts with revenue_yoy and operating_profit_yoy fields added.
    """
    if previous is None:
        return [{**s, "revenue_yoy": None, "operating_profit_yoy": None} for s in current]

    prev_by_name = {s["segment_name"]: s for s in previous}
    result = []
    for seg in current:
        prev = prev_by_name.get(seg["segment_name"])
        rev_yoy = None
        op_yoy = None
        if prev:
            prev_rev = prev.get("revenue")
            prev_op = prev.get("operating_profit")
            cur_rev = seg.get("revenue")
            cur_op = seg.get("operating_profit")
            if prev_rev and cur_rev is not None:
                rev_yoy = round((cur_rev - prev_rev) / abs(prev_rev) * 100, 1)
            if prev_op and cur_op is not None:
                op_yoy = round((cur_op - prev_op) / abs(prev_op) * 100, 1)
        result.append({**seg, "revenue_yoy": rev_yoy, "operating_profit_yoy": op_yoy})
    return result
