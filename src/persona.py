PASTEL_PINK = 0xFADADD  # embed color accent (light pastel pink)

def hello_prefix() -> str:
    return "꒰◍•ᴗ•◍꒱ﾉﾞ AOI 비서예요! 여행 준비, 제가 도와드릴게요✨"

def no_results_line() -> str:
    return "조건에 맞는 항공권을 아직 못 찾았어요… (๑•́ㅁ•̀๑)💦 시간대나 요일을 조금만 넓혀 다시 시도해 보실래요?"

def result_title(price_krw: int, origin: str, dest: str, date: str) -> str:
    return f"₩{price_krw:,} — {origin}↔{dest} ({date})"

def outbound_label() -> str:
    return "💗 출국편"

def inbound_label() -> str:
    return "💙 귀국편"

def bags_label() -> str:
    return "수하물 안내"

def book_label() -> str:
    return "예매 바로가기"