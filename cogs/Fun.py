from fluxer import Embed 
import sqlite3
import fluxer
from fluxer.cog import Cog
import random
import aiohttp
import asyncio
import re
from fluxer import Permissions
import os 
from utils.Helper import send_temp_message, has_permission
from utils.Variables import KLIPY_API_KEY, DB_FILE_PATH, BOTCHANNEL

def initialize_db():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Funcommand_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            Funcommand TEXT UNIQUE NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def sub_to_db(Funcommand):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO Funcommand_logs (Funcommand)
        VALUES (?)
    """, (Funcommand,))
    inserted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return inserted

def remove_from_db(Funcommand):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        DELETE FROM Funcommand_logs
        WHERE Funcommand = ?
    """, (Funcommand,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted

def get_all_funcommands():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT Funcommand
        FROM Funcommand_logs
        ORDER BY Funcommand ASC
    """)
    commands = [row[0] for row in cursor.fetchall()]
    conn.close()
    return commands

BLOCKED_FUN_WORDS = {
    # Pornography
    "porn", "porno", "pornography", "pornographic",
    "xxx", "nsfw", "nsfl", "18plus", "adultcontent",
    "onlyfans", "rule34", "r34", "xvideos", "xnxx",
    "xhamster", "redtube", "pornhub",

    # Nudity
    "nude", "nudes", "nudity", "naked", "nakedd",
    "topless", "bottomless", "undressed", "undressing",
    "strip", "stripping", "stripper", "exposed",

    # Sexual terminology
    "sex", "sexual", "sexy", "sexually", "intercourse",
    "orgasm", "orgasms", "masturbation", "masturbate",
    "masturbating", "ejaculation", "ejaculate",
    "blowjob", "handjob", "footjob", "deepthroat",
    "fingering", "penetration", "threesome", "orgy",
    "gangbang", "foursome", "swinger", "swinging",
    "foreplay", "erotic", "erotica",

    # Sexual body-related terms
    "penis", "dick", "cock", "cocks", "dildo",
    "vagina", "pussy", "clitoris", "clit",
    "boobs", "tits", "breasts", "nipples",
    "balls", "testicles", "scrotum", "butthole",
    "anus", "anal", "buttsex",

    # Sexual fluids and acts
    "cum", "cumming", "semen", "sperm",
    "creampie", "squirting", "facial",
    "bukkake", "watersports",

    # Fetishes
    "fetish", "bdsm", "bondage", "dominatrix",
    "domination", "submission", "sadism", "masochism",
    "footfetish", "feetfetish", "vore", "furrysex",
    "inflation", "exhibitionism", "voyeurism",

    # Sexual orientations / explicit themes
    "hentai", "ecchi", "yaoi", "yuri", "doujin",
    "rule34", "lewd", "smut", "ahegao",

    # Insults / explicit language
    "motherfucker", "motherfuckers", "fuck",
    "fucking", "fucked", "fucker", "fuckers",
    "shit", "shitty", "bullshit",
    "bitch", "bitches", "bastard",
    "asshole", "assholes", "dickhead",
    "slut", "sluts", "whore", "whores",
    "twat", "wanker", "cunt",

    # German terminology
    "porno", "pornofilm", "nacktbilder",
    "nackt", "nacktheit", "sexfilm",
    "geschlechtsverkehr", "wichsen", "wixxer",
    "schwanz", "fotze", "muschi",
    "blasen", "ficken", "gefickt",
    "huren", "nutte", "schlampe",
    "arschloch", "sperma", "erotik",
}

def normalize_fun_name(name):
    name = name.lower()
    replacements = {
        "0": "o",
        "1": "i",
        "!": "i",
        "3": "e",
        "4": "a",
        "@": "a",
        "5": "s",
        "$": "s",
        "7": "t",
        "8": "b",
    }
    for old, new in replacements.items():
        name = name.replace(old, new)
    # Remove punctuation and separators.
    name = re.sub(r"[^a-z]", "", name)
    # Collapse repeated characters.
    name = re.sub(r"(.)\1{2,}", r"\1", name)
    return name

def is_blocked_fun_name(name):
    normalized = normalize_fun_name(name)
    return any(normalize_fun_name(word) in normalized for word in BLOCKED_FUN_WORDS)

class Fun(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot
        initialize_db()
        self.reserved_commands = {"setfun", "unsetfun", "listfun"}

    async def cog_load(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=5))
        commands = get_all_funcommands()
        for command_name in commands:
            if command_name in self.reserved_commands:
                continue
            if command_name in self.bot._commands:
                continue
            self.register_funcommand(command_name)

    async def cog_unload(self):
        if not self.session.closed:
            await self.session.close()

    async def get_gif(self, query: str, customer_id: str = None):
        """Fetch a GIF from KLIPY."""
        if not KLIPY_API_KEY:
            return None
        url = (f"https://api.klipy.com/api/v1/"f"{KLIPY_API_KEY}/gifs/search")
        params = {
            "q": query,
            "page": 1,
            "per_page": 50,
            "locale": "de",
            "content_filter": "low",
            "format_filter": "gif"
        }
        if customer_id:
            params["customer_id"] = customer_id

        try:
            async with self.session.get(url, params=params) as response:
                if response.status not in (200, 202):
                    return None
                data = await response.json()
                if not data.get("result"):
                    return None
                payload = data.get("data", {})
                if isinstance(payload, dict):
                    results = payload.get("data", [])
                elif isinstance(payload, list):
                    results = payload
                else:
                    return None
                if not results:
                    return None

                gif_urls = []
                for media in results:
                    files = media.get("file", {})
                    if not isinstance(files, dict):
                        continue
                    for size in ("md", "hd", "sm", "xs"):
                        formats = files.get(size, {})
                        if not isinstance(formats, dict):
                            continue
                        gif = formats.get("gif")
                        if isinstance(gif, dict):
                            media_url = gif.get("url")
                        elif isinstance(gif, str):
                            media_url = gif
                        else:
                            continue
                        if media_url and media_url.startswith("https://"):
                            gif_urls.append(media_url)
                            # One URL per media item is enough.
                            break

                if not gif_urls:
                    return None
                # Randomly select a GIF from the results.
                media_url = random.choice(gif_urls)
                return {
                    "url": media_url,
                    "type": "gifs"
                }
        except asyncio.TimeoutError:
            return None
        except aiohttp.ClientError as e:
            return None
        except Exception as e:
            return None

    async def get_meme(self):
        """Fetch a random finished meme from KLIPY."""
        url = f"https://api.klipy.com/api/v1/{KLIPY_API_KEY}/static-memes/trending"

        params = {
            "page": 1,
            "per_page": 50,
            "locale": "en_US",
            "content_filter": "low"
        }
        try:
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    print(f"KLIPY API Error: {response.status}")
                    return None
                data = await response.json()
                if not data.get("result"):
                    return None
                memes = data.get("data", {}).get("data", [])
                if not memes:
                    return None
                meme = random.choice(memes)
                files = meme.get("file", {})
                meme_url = (
                    files.get("hd", {}).get("png", {}).get("url")
                    or files.get("hd", {}).get("webp", {}).get("url")
                    or files.get("md", {}).get("png", {}).get("url")
                    or files.get("md", {}).get("webp", {}).get("url")
                )
                if not meme_url or not meme_url.startswith("https://"):
                    return None
                return {
                    "url": meme_url,
                    "title": meme.get("title", "Random Meme"),
                    "subreddit": "KLIPY",
                    "author": "KLIPY",
                    "post": None
                }
        except (asyncio.TimeoutError, aiohttp.ClientError) as e:
            return None
        except Exception as e:
            return None

    def register_funcommand(self, command_name):
        """Register a dynamic GIF fun command."""
        async def dynamic_command(ctx, member: fluxer.User = None):
            try:
                actor = await ctx.guild.fetch_member(ctx.author.id)
                if member is None:
                    member_id = self.bot.user.id
                else:
                    membercheck = str(member).strip("<@!>")
                    if not membercheck.isdigit():
                        await send_temp_message(ctx, f"⚠️ Invalid member!\n\n" f"Example: **+{command_name} <@Username>**", reply=True)
                        return
                    member_id = int(membercheck)
                await ctx.guild.fetch_member(member_id)
                if command_name == "meme":
                    url = await self.get_meme()
                else:
                    url = await self.get_gif(command_name)                
                if not url:
                    await send_temp_message(ctx, f"Sorry, I couldn't find a {command_name} GIF.", reply=True)
                    return
                embed = Embed(
                    description=f"<@!{actor.user.id}> sending {command_name} to you <@!{member_id}>!",
                    color=int("C15E42", 16)
                )
                provider = "Subreddit" if command_name == "meme" else "KLIPY"
                embed.set_image(url=url["url"])
                embed.set_footer(text=f"Requested by <@!{actor.user.id}> via {provider}")
                await send_temp_message(ctx, content=f"<@!{member_id}>!", embed=embed, delete_after=False)

            except fluxer.NotFound:
                await send_temp_message(ctx, "⚠️ The member is not in the server.", reply=True)
            except fluxer.Forbidden:
                await send_temp_message(ctx, "⚠️ I don't have permission to perform this action.", reply=True)
            except fluxer.HTTPException as e:
                await send_temp_message(ctx, f"⚠️ A network error occurred: {e}", reply=True)
            except Exception as e:
                await send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}", reply=True)

        self.bot._commands[command_name] = dynamic_command
        self.bot._commands = dict(sorted(self.bot._commands.items(), key=lambda x: len(x[0]), reverse=True))

    def unregister_funcommand(self, command_name):
        """Remove a dynamic command from Fluxer's command registry."""
        if command_name in get_all_funcommands():
            self.bot._commands.pop(command_name, None)
            return True
        return False

    @Cog.command(name="setfun")
    async def setfun(self, ctx, *, command_name: str = ""):
        """Register a new dynamic GIF command."""
        setfunner = await ctx.guild.fetch_member(ctx.author.id)
        command_name = command_name.strip().lower()
        if not command_name:
            await send_temp_message(ctx, "⚠️ Invalid command usage.\n\n" f"Example: **+setfun <command>**", reply=True)
            return
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", command_name):
            await send_temp_message(ctx, "⚠️ Invalid command name.", reply=True)
            return
        if not await has_permission(ctx.guild, setfunner, Permissions.ADMINISTRATOR): 
            if is_blocked_fun_name(command_name):
                await ctx.delete()
                await send_temp_message(ctx, "⚠️ This command name is not allowed.", reply=True)
                return
        if command_name in self.reserved_commands:
            await send_temp_message(ctx, "⚠️ You cannot use this command name.", reply=True)
            return
        if command_name in self.bot._commands:
            await send_temp_message(ctx, f"⚠️ The command **+{command_name}** already exists.", reply=True)
            return
        try:
            if not sub_to_db(command_name):
                if command_name not in get_all_funcommands():
                    await send_temp_message(ctx,f"⚠️ The command **+{command_name}** already exists.", reply=True)
                    return
            self.register_funcommand(command_name)
            await send_temp_message(ctx, f"✅ Successfully registered **+{command_name}**!\n\n" f"You can now use **+{command_name} @username**.", reply=True)
        except Exception as e:
            remove_from_db(command_name)
            await send_temp_message(ctx, f"⚠️ Failed to register command: {e}", reply=True)

    @Cog.command(name="unsetfun")
    async def unsetfun(self, ctx, *, command_name: str = ""):
        """Delete a custom fun command. Usage: +unsetfun sit"""
        command_name = command_name.strip().lower()
        if not command_name:
            await send_temp_message(ctx, "⚠️ Invalid command usage.\n\n" f"Example: **+unsetfun <command>**", reply=True)
            return
        if command_name not in get_all_funcommands():
            await send_temp_message(ctx, f"⚠️ The command **+{command_name}** does not exist.", reply=True)
            return
        try:
            self.unregister_funcommand(command_name)
            remove_from_db(command_name)
            await send_temp_message(ctx, f"✅ Successfully removed **+{command_name}**!", reply=True)
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ Failed to remove command: {e}", reply=True)

    @Cog.command(name="listfun")
    async def listfun(self, ctx):
        """List all registered custom fun commands. Usage: +listfun"""
        commands = get_all_funcommands()
        if ctx.channel.id != BOTCHANNEL:
            await send_temp_message(ctx, f"The command can only be used in {BOTCHANNEL}", reply=True)
            return
        if not commands:
            await send_temp_message(ctx, "There are currently no custom fun commands.", reply=True)
            return
        command_list = "\n".join(f"• **+{name}**" for name in commands)        
        if not command_list:
            await send_temp_message(ctx, "There are currently no custom fun commands.", reply=True)
            return
        await send_temp_message(ctx, f"**Custom Fun Commands ({len(commands)})**\n\n" f"{command_list}", delete_after=False)

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Fun(bot))
