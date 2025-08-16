import time
import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional, List
from src.util.dates import dates_in_month_by_weekdays
from src.persona import PASTEL_PINK, HELLO, NO_RESULTS, FIELD_OUT, FIELD_BACK, FIELD_BAGS, FIELD_BOOK
from src.providers.amadeus import search_daytrip_multiple_dates

_last_used = {}
COOLDOWN_SEC = 30

WEEKDAY_CHOICES = [
    app_commands.Choice(name="금요일", value="fri"),
    app_commands.Choice(name="토요일", value="sat"),
    app_commands.Choice(name="금/토", value="fri,sat"),
]

class SearchMonthCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="search-japan-month", description="(한국어) 한 달 동안 금/토 당일치기 최저가 5개 검색")
    @app_commands.choices(weekday=WEEKDAY_CHOICES)
    @app_commands.describe(
        origin="출발지 IATA/도시 코드 (예: ICN 또는 SEL)",
        month="대상 월 (예: 2025-09)",
        weekday="출발 요일 (금/토/금·토)",
        depart_after="출국 시작 HH:MM (출발지 로컬)",
        depart_before="출국 종료 HH:MM (출발지 로컬)",
        return_after="귀국 시작 HH:MM (일본 로컬)",
        return_before="귀국 종료 HH:MM (일본 로컬)",
        pax="탑승 인원 (1-9)",
        public="채널에 공개로 보내기 (기본 비공개)"
    )
    async def search_japan_month(
        self,
        interaction: discord.Interaction,
        origin: str,
        month: str,
        weekday: app_commands.Choice[str],
        depart_after: Optional[str] = None,
        depart_before: Optional[str] = None,
        return_after: Optional[str] = None,
        return_before: Optional[str] = None,
        pax: int = 1,
        public: bool = False,
    ):
        uid = interaction.user.id
        now = time.time()
        if uid in _last_used and now - _last_used[uid] < COOLDOWN_SEC:
            remain = int(COOLDOWN_SEC - (now - _last_used[uid]))
            return await interaction.response.send_message(
                f"요청이 너무 빨라요! {remain}초 뒤에 다시 시도해 주세요.", ephemeral=True
            )
        _last_used[uid] = now

        await interaction.response.defer(ephemeral=not public)
        weekdays = weekday.value.split(",")
        target_dates = dates_in_month_by_weekdays(month, weekdays)
        if not target_dates:
            return await interaction.followup.send("유효한 날짜가 없습니다. 월 형식(YYYY-MM)과 요일을 확인해 주세요.")

        offers = await search_daytrip_multiple_dates(
            origin=origin.strip().upper(),
            dates=target_dates,
            adults=pax,
            depart_after=depart_after,
            depart_before=depart_before,
            return_after=return_after,
            return_before=return_before,
            limit=5,
        )
        if not offers:
            return await interaction.followup.send(NO_RESULTS)

        embeds: List[discord.Embed] = []
        for o in offers:
            title = f"₩{int(round(o['price'])):,} — {o['out']['from']}↔{o['out']['to']} ({o['date']})"
            e = discord.Embed(title=title, description=HELLO, color=PASTEL_PINK)
            e.add_field(name=FIELD_OUT, value=(
                f"{o['out']['from']} → {o['out']['to']}\n"
                f"출발 {o['out']['depart_at']}  도착 {o['out']['arrive_at']}\n"
                f"경유 {o['out']['stops']}회"
            ), inline=False)
            e.add_field(name=FIELD_BACK, value=(
                f"{o['back']['from']} → {o['back']['to']}\n"
                f"출발 {o['back']['depart_at']}  도착 {o['back']['arrive_at']}\n"
                f"경유 {o['back']['stops']}회"
            ), inline=False)
            e.add_field(name=FIELD_BAGS, value="요금/수하물은 예약 시 최종 확인해 주세요.")
            e.add_field(name=FIELD_BOOK, value=f"[바로 가기]({o['book_url']})", inline=False)
            embeds.append(e)
        await interaction.followup.send(embeds=embeds)

async def setup(bot):
    await bot.add_cog(SearchMonthCog(bot))