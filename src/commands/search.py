import time
import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional, List
from src.persona import (
    PASTEL_PINK, hello_prefix, no_results_line,
    outbound_label, inbound_label, bags_label, book_label, result_title
)
from src.providers.amadeus import search_daytrip_dates

_last_used = {}
COOLDOWN_SEC = 30

class SearchCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="search-japan", description="(한국어) 일본 당일치기 최저가 5개 검색")
    @app_commands.describe(
        origin="출발지 IATA/도시 코드 (예: ICN 또는 SEL)",
        date="출발일 (YYYY-MM-DD, 당일 왕복)",
        depart_after="출국 시작 HH:MM (출발지 로컬)",
        depart_before="출국 종료 HH:MM (출발지 로컬)",
        return_after="귀국 시작 HH:MM (일본 로컬)",
        return_before="귀국 종료 HH:MM (일본 로컬)",
        pax="탑승 인원 (1-9)",
        public="채널에 공개로 보내기 (기본 비공개)"
    )
    async def search_japan(
        self,
        interaction: discord.Interaction,
        origin: str,
        date: str,
        depart_after: Optional[str] = None,
        depart_before: Optional[str] = None,
        return_after: Optional[str] = None,
        return_before: Optional[str] = None,
        pax: int = 1,
        public: bool = False,
    ):
        # 간단 쿨다운
        uid = interaction.user.id
        now = time.time()
        if uid in _last_used and now - _last_used[uid] < COOLDOWN_SEC:
            remain = int(COOLDOWN_SEC - (now - _last_used[uid]))
            return await interaction.response.send_message(
                f"조금만 쉬었다가 다시 시도해 주세요! {remain}초 뒤에 가능해요 ( ˶˙ᵕ˙˶ )", ephemeral=True
            )
        _last_used[uid] = now

        await interaction.response.defer(ephemeral=not public)
        offers = await search_daytrip_dates(
            origin=origin.strip().upper(),
            dates=[date],
            adults=pax,
            depart_after=depart_after,
            depart_before=depart_before,
            return_after=return_after,
            return_before=return_before,
            limit=5,
        )
        if not offers:
            return await interaction.followup.send(no_results_line())

        embeds: List[discord.Embed] = []
        for o in offers:
            e = discord.Embed(
                title=result_title(int(round(o["price"])), o["out"]["from"], o["out"]["to"], o["date"]),
                description=hello_prefix(),
                color=PASTEL_PINK,
            )
            e.add_field(
                name=outbound_label(),
                value=(f"{o['out']['from']} → {o['out']['to']}"
                       f"출발 {o['out']['depart_at']}  도착 {o['out']['arrive_at']}"
                       f"경유 {o['out']['stops']}회"),
                inline=False,
            )
            e.add_field(
                name=inbound_label(),
                value=(f"{o['back']['from']} → {o['back']['to']}"
                       f"출발 {o['back']['depart_at']}  도착 {o['back']['arrive_at']}"
                       f"경유 {o['back']['stops']}회"),
                inline=False,
            )
            e.add_field(name=bags_label(), value="요금/수하물은 예약 시 최종 확인 부탁드려요 💌")
            e.add_field(name=book_label(), value=f"[바로 가기]({o['book_url']})", inline=False)
            embeds.append(e)
        await interaction.followup.send(embeds=embeds)

async def setup(bot):
    await bot.add_cog(SearchCog(bot))