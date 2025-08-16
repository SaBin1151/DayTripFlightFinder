import os
import asyncio
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()  # 슬래시 전용이면 message_content 불필요
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()  # 글로벌 커맨드 동기화
        print(f"Synced {len(synced)} app command(s)")
    except Exception as e:
        print("Slash command sync failed:", e)
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")

async def main():
    async with bot:
        await bot.load_extension("src.commands.search")
        await bot.load_extension("src.commands.search_month")
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())