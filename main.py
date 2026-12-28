import importlib
import fluxer
from fluxer import Embed 
import asyncio
import os
from dotenv import load_dotenv
import json

intents = fluxer.Intents.default()
bot = fluxer.Bot(command_prefix='+')
load_dotenv()

# Event when the bot is ready
@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')

async def load_extensions():
    for filename in os.listdir("./cogs"):
        if filename.endswith(".py") and filename != "__init__.py":
            # cut off the .py from the file name
            await bot.load_extension(f"cogs.{filename[:-3]}")
    # restore_cog_channels()

async def main():
    await load_extensions()
    await bot.start(os.getenv("TOKEN"))

asyncio.run(main())
