import fluxer
from fluxer.cog import Cog
from fluxer import Embed, Forbidden
import re
import sqlite3
import asyncio
import datetime
from datetime import timezone
from urllib.parse import urlparse
from utils.Helper import send_temp_message
from utils.Variables import DB_FILE_PATH, LINKCHANNEL

def create_table():
    """Ensure the whitelist table exists in the database."""
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS whitelist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE
        )"""
    )
    conn.commit()
    conn.close()

def is_whitelisted_url(url):
    """Check if a URL is from a whitelisted domain."""
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT domain FROM whitelist")
    domains = [row[0] for row in cursor.fetchall()]
    conn.close()
    for domain in domains:
        if domain in url:
            return True
    return False

def add_domain_to_db(domain: str):
    """Add a domain to the whitelist in the database."""
    domain = domain.lower().strip()    
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO whitelist (domain) VALUES (?)", (domain,))
        conn.commit()
        return True  # Successfully added
    except sqlite3.IntegrityError:
        return False  # Domain already exists
    finally:
        conn.close()

def remove_domain_from_db(value):
    """Remove a domain by list number or domain name."""
    value = str(value).strip()
    if not value:
        return None
    conn = sqlite3.connect(DB_FILE_PATH)
    try:
        cursor = conn.cursor()
        if value.isdigit():
            number = int(value)
            if number < 1:
                return None
            cursor.execute("""
                DELETE FROM whitelist
                WHERE domain = (
                    SELECT domain FROM whitelist
                    ORDER BY domain COLLATE NOCASE
                    LIMIT 1 OFFSET ?
                )
                RETURNING domain
            """, (number - 1,))
        else:
            cursor.execute("""
                DELETE FROM whitelist
                WHERE LOWER(domain) = LOWER(?)
                RETURNING domain
            """, (value,))
        result = cursor.fetchone()
        conn.commit()
        return result[0] if result else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_whitelisted_domains():
    """Retrieve all whitelisted domains from the database."""
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT domain FROM whitelist ORDER BY domain COLLATE NOCASE")
    domains = [row[0] for row in cursor.fetchall()]
    conn.close()
    return domains

class URLFilter(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot
        create_table()

    async def check_command_channel(self, ctx):
        if ctx.channel.id != LINKCHANNEL:
            warning = await ctx.reply(f"⚠️ Wait, you can only use this command in the <#{LINKCHANNEL}> channel!")
            await asyncio.sleep(3)
            await warning.delete()
            return
        else:
            await ctx.reply("❌ Stop, the allowed channel does not exist")
            return

    async def is_administrator(self, ctx):
        guild_data = await ctx._http.get_guild(ctx.guild.id)
        owner_id = int(guild_data["owner_id"])
        member = await ctx.guild.fetch_member(ctx.author.id)
        if member.user.id == owner_id:
            return True
        roles = await ctx.guild.fetch_roles()
        return any(role.id in member.roles and role.permissions & (fluxer.Permissions.ADMINISTRATOR) for role in roles)
    
    @Cog.listener()
    async def on_message(self, message: fluxer.Message):
        """Check for URLs and delete if they are not whitelisted."""
        if message.author.bot:
            return
        content = message.content.strip()
        if content.startswith(("+kick", "+ban", "+unban", "+timeout")):
            return
        if await self.is_administrator(message):
            return
        url_pattern = r"https?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+"
        urls = re.findall(url_pattern, message.content)
        if not urls:
            return
        try:
            # Fetch the member's actual guild data
            member = await message.guild.fetch_member(message.author.id)
            join_time = member.joined_at
            if join_time:
                # Convert timestamp if returned as a string
                if isinstance(join_time, str):
                    join_time =join_time.replace("Z", "+00:00")
                    join_time = datetime.datetime.fromisoformat(join_time)
                time_since_join = (datetime.datetime.now(timezone.utc) - join_time).total_seconds()
            for url in urls:
                if not is_whitelisted_url(url):                 
                    await message.delete()
                    embed = Embed(
                        title="❌ Link restriction! ❌" if time_since_join < 900 else "⚠️ Warning! ⚠️",
                        description=f"**{message.author.mention}**",
                        color=int("0B3D2E", 16)
                    )
                    embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)        
                    if time_since_join < 900:  # 900 seconds = 15 minutes
                        embed.add_field(name="", value=f"❌ **You are restricted from sending such links after directly joining for the first 15 minutes.**", inline=False)
                        embed.add_field(name="", value="")
                        embed.set_thumbnail(url="https://fluxerusercontent.com/avatars/1579776298790682624/f9ab5e5a.webp?size=160")
                    else:
                        embed.add_field(name="", value=f"❌ **Your message contained a non-whitelisted URL: {url}.**\n\n" 
                                        + f"**🔰 If you believe this URL should be allowed, contact the admins. 🔰**", inline=False)
                        embed.add_field(name="", value="")    
                        embed.set_thumbnail(url="https://cdn-icons-png.flaticon.com/512/3100/3100252.png")
                    try:
                        await message.author.send(embed=embed)
                    except Forbidden:
                        pass
                    return   
        except Exception as e:
            print(f"[MEMBER FETCH ERROR] {type(e).__name__}: {e}")
            return

    @Cog.command(name="linklist")
    async def linklist(self, ctx):
        """Displays an embed with all whitelisted domains"""
        domains = get_whitelisted_domains()
        if not await self.is_administrator(ctx):
            if not await self.check_command_channel(ctx):
                return
        if not domains:
            await send_temp_message(ctx, "⚠️ No domains are currently whitelisted.", reply=True)
            return
        # Format the domain list as a single string with newlines
        domain_list = "\n".join(f"**{index}.** {domain}" for index, domain in enumerate(domains, start=1))
        embed = Embed(
            title="✅ Whitelisted Domains",
            color=int("008000", 16)
        )
        embed.add_field(name="", value=domain_list)
        embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
        await send_temp_message(ctx, embed=embed, delete_after=False)

    @Cog.command(name="addlink")
    async def addlink(self, ctx, domain: str=None):
        """adds a domain from the whitelist"""     
        if not await self.is_administrator(ctx):
            await send_temp_message(ctx, "❌ You do not have permission to modify the whitelist. Contact an admin!", reply=True)
            return            
        if not await self.check_command_channel(ctx):
            return
        if domain is None:
            await send_temp_message(ctx, "⚠️ Please add a domain! Example: **+addlink example.com**", reply=True)
            return  
        try:
            if add_domain_to_db(domain):
                await send_temp_message(ctx, f"✅ Domain `{domain}` has been added to the whitelist.", reply=True)
            else:
                await send_temp_message(ctx, f"⚠️ Domain `{domain}` is already whitelisted.", reply=True)
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ An error occurred while adding `{domain}` to the whitelist: `{e}`", reply=True)

    @Cog.command(name="dellink")
    async def dellink(self, ctx, domain: str=None):
        """Removes a domain from the whitelist"""     
        if not await self.is_administrator(ctx):
            await send_temp_message(ctx, "❌ You do not have permission to modify the whitelist. Contact an admin!", reply=True)
            return    
        if not await self.check_command_channel(ctx):
            return
        if domain is None:
            await send_temp_message(ctx, "⚠️ Please remove a domain! Example: **+dellink example.com**", reply=True)
            return  
        try:
            if remove_domain_from_db(domain):
                await send_temp_message(ctx, f"✅ Domain `{domain}` has been removed from the whitelist.", reply=True)
            else:
                await send_temp_message(ctx, f"⚠️ Domain `{domain}` was not found in the whitelist.", reply=True)
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ An error occurred while adding `{domain}` to the whitelist: `{e}`", reply=True)

async def setup(bot):
    await bot.add_cog(URLFilter(bot))
