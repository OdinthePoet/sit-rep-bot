# bot.py

import os
import asyncio
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from src.llm import ai_request
from cogs.scheduler import register_jobs  # if you have it; otherwise you can remove this import
# If you don't have cogs/scheduler.py, comment the above line out.

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")  # optional; speeds up slash command sync if set

OWNER_NAME = "EventHorizon"  # your Discord username (for special access to /ask if you use that logic)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Sit-Rep Bot is online as {bot.user}!")

    try:
        # Prefer fast per-guild sync if GUILD_ID is provided
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            synced = await bot.tree.sync(guild=guild)
            print(f"Synced {len(synced)} slash commands to guild {GUILD_ID}.")
        else:
            # fallback: global sync (can take a while to show)
            synced = await bot.tree.sync()
            print(f"Synced {len(synced)} global slash commands.")
    except Exception as e:
        print("Slash sync error:", e)


# --------- simple /ask command (uses your Groq-backed ai_request) ----------
@bot.tree.command(name="ask", description="Ask the AI a question")
async def ask(interaction: discord.Interaction, question: str):
    await interaction.response.defer(thinking=True, ephemeral=False)
    try:
        reply = await ai_request(question)
        await interaction.followup.send(f"**Q:** {question}\n\n**A:** {reply}")
    except Exception as e:
        await interaction.followup.send(
            f"(LLM unavailable: {e})", ephemeral=True
        )


@bot.command(name="ping")
async def ping(ctx: commands.Context):
    await ctx.send("Pong! ✔ Sit-Rep Bot is alive.")


async def load_my_cogs():
    # Load your cogs here. Keep only what you actually have.
    for ext in ("cogs.sitrep_cog", "cogs.sitrep_autocomplete"):
        try:
            await bot.load_extension(ext)
            print(f"Loaded {ext}")
        except Exception as e:
            print(f"Failed to load {ext}: {e}")


async def main():
    await load_my_cogs()
    await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
