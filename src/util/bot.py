import os
import asyncio
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
# Only needed if you want the text alias !searchfltojpn
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()  # global sync of slash commands
        print(f"Synced {len(synced)} app command(s)")
    except Exception as e:
        print("Slash command sync failed:", e)
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")

async def main():
    async with bot:
        await bot.load_extension("src.commands.search")
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())