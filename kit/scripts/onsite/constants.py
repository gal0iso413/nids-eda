"""Thresholds and column signatures for on-site validation."""

from __future__ import annotations

# Join keys (official composite)
MASTER_JOIN_KEYS = (
    "의료기기품목일련번호",
    "모델일련번호",
    "UDIDI일련번호",
)
SUPPLY_JOIN_KEYS = (
    "의료기기품목일련번호",
    "모델일련번호",
    "UDI-DI 일련번호",
)

# File classification signatures
MASTER_SIGNATURE = {"UDIDI일련번호", "품목허가번호", "UDIDI"}
SUPPLY_SIGNATURE = {"공급일자", "공급수량", "공급구분"}

OVERVIEW_SHEET_HINTS = ("개요", "표지")
SUPPLY_SHEET_HINTS = ("공급내역",)

NULL_FLAG_MODERATE = 0.20
NULL_FLAG_EXTREME = 0.50

JOIN_PASS_RATE = 0.95
UDI_INFLATION_FLAG = 1.01
TWO_KEY_INFLATION_FLAG = 1.10

PRICE_SANITY_MAX_KRW = 50_000_000

HOSPITAL_SUPPLY_FORM = "의료기관에 공급"
DISCARD_SUPPLY_CLASS = "폐기"
IMPORT_BUSINESS_TYPE = "수입업"

CHUNK_THRESHOLD_ROWS = 50_000

# Suspected fixture master if row count below this while another master is larger
MASTER_FIXTURE_ROW_CAP = 100

CLASS1_PATH_COLUMNS = (
    "공급자",
    "공급받은자",
    "요양기관기호(의료기관)",
    "거래처 코드",
    "공급한자 업체일련번호",
    "공급받은자 업체일련번호",
)

CLASS1_TRACE_COLUMNS = (
    "로트번호",
    "일련번호",
    "생산식별자(UDI-PI)",
    "표준코드(UDI)",
)

CLASS2_LIFECYCLE_COLUMNS = (
    "허가일자",
    "품목취소취하여부",
    "UDIDI사용종료여부",
    "위탁제조자",
    "해외제조원",
)

CLASS3_MASTER_COMMERCIAL_COLUMNS = (
    "한벌구성여부",
    "조합의료기기여부",
    "요양급여코드",
)

CLASS2_SILENCE_GAP_DAYS = 180
CLASS2_SILENCE_GAP_MONTHS = 6  # approx for YYYYMM granularity

MASTER_PROFILE_COLUMNS = frozenset(
    {
        *MASTER_JOIN_KEYS,
        "품목군",
        "등급",
        "제조원국가",
        "업종",
        "인체이식 의료기기 여부",
        "추적관리대상 의료기기 여부",
        "희소의료기기 여부",
        "UDIDI",
        "품목허가번호",
        *CLASS2_LIFECYCLE_COLUMNS,
        *CLASS3_MASTER_COMMERCIAL_COLUMNS,
    }
)

SUPPLY_PROFILE_COLUMNS = frozenset(
    {
        *SUPPLY_JOIN_KEYS,
        "공급일자",
        "공급내역기준연월",
        "공급단가",
        "공급금액",
        "공급수량",
        "공급형태",
        "공급구분",
        "사용기한",
        "제조연월",
        "품목군",
        "등급",
        "공급자",
        "공급받은자",
        "공급받은자 사업자등록번호",
        "요양기관기호(의료기관)",
        "거래처 코드",
        "UDI-DI",
        "모델일련번호",
        "인체이식형 의료기기여부",
        "추적관리대상",
        "희소의료기기여부",
        *CLASS1_TRACE_COLUMNS,
        "최초접수일자",
    }
)
