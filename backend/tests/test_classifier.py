from app.services.classifier import classify_disclosure


def test_classify_kessan_tanshin():
    assert classify_disclosure("2026年3月期 第3四半期決算短信〔日本基準〕（連結）") == "決算短信"


def test_classify_forecast_revision():
    assert classify_disclosure("業績予想の修正に関するお知らせ") == "業績予想"


def test_classify_upward_revision():
    assert classify_disclosure("通期業績予想の上方修正に関するお知らせ") == "業績予想"


def test_classify_dividend():
    assert classify_disclosure("配当予想の修正に関するお知らせ") == "配当"


def test_classify_dividend_surplus():
    assert classify_disclosure("剰余金の配当に関するお知らせ") == "配当"


def test_classify_presentation():
    assert classify_disclosure("2026年3月期 第3四半期 決算説明資料") == "説明資料"


def test_classify_other():
    assert classify_disclosure("代表取締役の異動に関するお知らせ") == "その他"


def test_classify_priority_kessan_over_presentation():
    """決算短信 and 説明 both in title — 決算短信 wins."""
    assert classify_disclosure("決算短信（説明資料添付）") == "決算短信"


def test_classify_dividend_kin():
    assert classify_disclosure("配当金支払いに関するお知らせ") == "配当"


def test_classify_kessan_hosoku():
    assert classify_disclosure("2026年3月期 決算補足資料") == "説明資料"


def test_classify_chuki_keiei():
    assert classify_disclosure("中期経営計画の策定に関するお知らせ") == "説明資料"


def test_classify_jigyo_keikaku():
    assert classify_disclosure("事業計画及び成長可能性に関する説明資料") == "説明資料"


def test_classify_jiko_kabushiki():
    assert classify_disclosure("自己株式の取得に関するお知らせ") == "自己株式"


def test_classify_jisha_kabu():
    assert classify_disclosure("自社株買いの実施に関するお知らせ") == "自己株式"


def test_classify_kabunushi_yutai():
    assert classify_disclosure("株主優待制度の新設に関するお知らせ") == "株主優待"
