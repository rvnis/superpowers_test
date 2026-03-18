from typing import Literal

Category = Literal["決算短信", "業績予想", "配当", "説明資料", "その他"]

CATEGORY_RULES: list[tuple[Category, list[str]]] = [
    ("決算短信", ["決算短信", "四半期決算"]),
    ("業績予想", ["業績予想の修正", "通期業績予想", "上方修正", "下方修正"]),
    ("配当", ["配当予想の修正", "剰余金の配当", "増配", "減配"]),
    ("説明資料", ["説明資料", "決算説明", "プレゼンテーション"]),
]


def classify_disclosure(title: str) -> Category:
    for category, keywords in CATEGORY_RULES:
        if any(kw in title for kw in keywords):
            return category
    return "その他"
