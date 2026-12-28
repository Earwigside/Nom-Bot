from fluxer import Embed, Permissions
import fluxer
from fluxer.cog import Cog
import asyncio
import datetime
from datetime import datetime, timedelta, timezone
import sqlite3
from urllib.parse import urlparse
import re
import inspect

ADMIN_CHANNEL_ID = 1579851053451456555
LAUGHGIF=1580713202985992198
DB_FILE_PATH = "database/.db"

def initialize_db():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    # User warnings
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Admincommand_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT,
            moderator_id INTEGER,
            reason TEXT,
            timestamp TEXT
        )
    ''')
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Lockdown_channels (
            channel_id TEXT PRIMARY KEY,
            channel_name TEXT
        )
    """)
    conn.commit()
    conn.close()

def sub_to_db(action_type, moderator_id, reason, timestamp=None):
    if timestamp is None:
        timestamp = int(datetime.now(timezone.utc).timestamp())
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Admincommand_logs (action_type, moderator_id, reason, timestamp)
        VALUES (?, ?, ?, ?)
    ''', (action_type, moderator_id, reason, timestamp))
    conn.commit()
    conn.close()

def save_locked_channel(channel_id, channel_name):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO Lockdown_channels (channel_id, channel_name)
        VALUES (?, ?)
    """, (str(channel_id), channel_name))
    conn.commit()
    conn.close()

def get_locked_channels():
    conn = sqlite3.connect(DB_FILE_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT channel_id, channel_name FROM Lockdown_channels")
        return cursor.fetchall()
    finally:
        conn.close()

def remove_locked_channel(channel_id):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM Lockdown_channels WHERE channel_id = ?",
        (str(channel_id),)
    )
    conn.commit()
    conn.close()

class Admincoms(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot       
        initialize_db()

    async def send_temp_message(self, ctx, content, delay=5):
        reply = await ctx.channel.send(content)
        await asyncio.sleep(delay)
        await reply.delete()
    
    async def has_permission(self, guild, member, permission):
        roles = await guild.fetch_roles()
        return any(role.id in member.roles and role.permissions & (Permissions.ADMINISTRATOR | permission) for role in roles)

    def make_moderation_embed(self, title, description, color, fields, *, footer=False):
        embed = Embed(title=title, description=description, color=color)
        for name, value, inline in fields:
            embed.add_field(name=name, value=str(value), inline=inline)
        if footer:
            embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
        return embed

    @Cog.command(name="lock")
    async def lock(self, ctx, reason: str = None):
        """Lock the current channel."""  
        locker = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, locker, Permissions.MANAGE_CHANNELS):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{locker.user.id}>")
            return
        if reason is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{locker.user.id}> Please provide a reason!\n\n" 
                                           "Example: **+lock <Reason>**")
            return
        channel_data = await ctx.channel._http.get_channel(ctx.channel.id)
        everyone_id = str(ctx.guild.id)
        send_messages = int(Permissions.SEND_MESSAGES)
        overwrites = channel_data.get("permission_overwrites", [])
        # role type is == 0, member type is == 1
        everyone = next((set for set in overwrites if str(set["id"]) == everyone_id and int(set["type"]) == 0), None)
        if everyone is None:
            await self.send_temp_message(ctx, f"⚠️ Something went wrong. Please retry it again. <@!{locker.user.id}>")
            return
        
        allow = int(everyone.get("allow", "0")) if everyone else 0
        deny = int(everyone.get("deny", "0")) if everyone else 0
        deny = deny | send_messages
        await ctx.channel._http.edit_channel_permissions(ctx.channel.id, everyone_id, allow=allow, deny=deny, type=0)
        lock_timestamp = int(datetime.now(timezone.utc).timestamp())
        lock_time = f"<t:{lock_timestamp}:F>"
        color=int("4F545C", 16)   
        embed0 = self.make_moderation_embed(
            title="Channel locked 🔒", description="The channel is locked for further investigation.", color=color,
            fields=[("Channel", f"<#{ctx.channel.id}>", True), ("Lock time", lock_time, True)], footer=True,)        
        embed = self.make_moderation_embed(
            title="Channel locked 🔒", description=f"Channel has been locked by <@!{locker.user.id}>", color=color,
            fields=[("Channel", f"<#{ctx.channel.id}>", True), ("Channel ID", str(ctx.channel.id), True), ("Lock time", lock_time, True), ("Reason", reason, False)], footer=True,)
        
        sub_to_db("lock", locker.user.id, reason, lock_time)
        await ctx.channel.send(embed=embed0)
        admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
        await admin_channel.send(embed=embed)

    @Cog.command(name="unlock")
    async def unlock(self, ctx, reason: str = None):
        """Unlock the current channel."""
        unlocker = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()

        if not await self.has_permission(ctx.guild, unlocker, Permissions.MANAGE_CHANNELS):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{unlocker.user.id}>")
            return
        if reason is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{unlocker.user.id}> Please provide a reason!\n\n" 
                                           "Example: **+unlock <Reason>**")
            return
        channel_data = await ctx.channel._http.get_channel(ctx.channel.id)
        everyone_id = str(ctx.guild.id)
        send_messages = int(Permissions.SEND_MESSAGES)
        overwrites = channel_data.get("permission_overwrites", [])
        # role type is == 0, member type is == 1
        everyone = next((set for set in overwrites if str(set["id"]) == everyone_id and int(set["type"]) == 0), None)
        if everyone is None:
            await self.send_temp_message(ctx, f"⚠️ Something went wrong. Please retry it again. <@!{unlocker.user.id}>")
            return

        allow = int(everyone.get("allow", "0"))
        deny = int(everyone.get("deny", "0"))
        deny = deny & ~send_messages
        await ctx.channel._http.edit_channel_permissions(ctx.channel.id, everyone_id, allow=allow, deny=deny, type=0)
        unlock_timestamp = int(datetime.now(timezone.utc).timestamp())
        unlock_time = f"<t:{unlock_timestamp}:F>"
        color=int("99AAB5", 16)
        embed0 = self.make_moderation_embed(
            title="Channel unlocked 🔓", description="The channel has been unlocked again.", color=color,
            fields=[("Channel", f"<#{ctx.channel.id}>", True), ("Unlock time", unlock_time, True)], footer=True,)         
        embed = self.make_moderation_embed(
            title="Channel unlocked 🔓", description=f"Channel has been unlocked by <@!{unlocker.user.id}>", color=color,
            fields=[("Channel", f"<#{ctx.channel.id}>", True), ("Channel ID", str(ctx.channel.id), True), ("Unlock time", unlock_time, True), ("Reason", reason, False)], footer=True,)        
        
        sub_to_db("lock", unlocker.user.id, reason, unlock_time)
        await ctx.channel.send(embed=embed0)
        admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
        await admin_channel.send(embed=embed)

    @Cog.command(name="lockdown")
    async def lockdown(self, ctx, *, reason: str = None):
        """Lock every other channel in the server."""

        lockdowner = await ctx.guild.fetch_member(ctx.author.id)
        if not await self.has_permission(ctx.guild, lockdowner, Permissions.MANAGE_CHANNELS):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{lockdowner.user.id}>")
            return

        if reason is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{lockdowner.user.id}> Please provide a reason!\n\n"
                                         "Example: **+lockdown <Reason>**")
            return

        channel_data = await ctx.channel._http.get_guild_channels(ctx.guild.id)
        everyone_id = str(ctx.guild.id)
        send_messages = int(Permissions.SEND_MESSAGES)
        failed_channels = []
        for channel in channel_data:
            channel_id = str(channel["id"])
            try:
                overwrites = channel.get("permission_overwrites", [])
                everyone = next((set for set in overwrites if str(set["id"]) == everyone_id and int(set["type"]) == 0), None)

                allow = int(everyone.get("allow", "0")) if everyone else 0
                deny = int(everyone.get("deny", "0")) if everyone else 0
                if deny & send_messages:
                    continue

                deny = deny | send_messages                
                await ctx.channel._http.edit_channel_permissions(channel_id, everyone_id, allow=allow, deny=deny, type=0)
                save_locked_channel(channel_id, channel["name"])

            except fluxer.HTTPException as e:
                print(f"[LOCKDOWN ERROR] Channel {channel_id}: {e}")
                failed_channels.append(channel)

        lockdown_timestamp = int(datetime.now(timezone.utc).timestamp())
        lockdown_time = f"<t:{lockdown_timestamp}:F>"
        color=int("FFFFFF", 16)
        embed0 = self.make_moderation_embed(
            title="🔒 Server lockdown", description="All server channels have been locked for further investigation", color=color,
            fields=[("Successfully locked all channels", "", True), ("Lockdown time", lockdown_time, True), 
                    ("Failed", "\n".join(f"<#{channel}>" for channel in failed_channels) or "None", True)], footer=True,)   
        embed = self.make_moderation_embed(
            title="🔒 Server lockdown", description=f"All server channels have been locked by <@!{lockdowner.user.id}>.", color=color,
            fields=[("Successfully locked all channels", "", True), ("Lockdown time", lockdown_time, True), 
                    ("Failed", "\n".join(f"<#{channel}>" for channel in failed_channels) or "None", True), ("Reason", reason, False)], footer=True,)     

        sub_to_db("lockdown", lockdowner.user.id, reason, lockdown_time)
        await ctx.channel.send(embed=embed0)
        admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
        await admin_channel.send(embed=embed)

    @Cog.command(name="unlockdown")
    async def unlockdown(self, ctx, *, reason: str = None):
        """Unlock every channel in the server."""
        unlockdowner = await ctx.guild.fetch_member(ctx.author.id)
        if not await self.has_permission(ctx.guild, unlockdowner, Permissions.MANAGE_CHANNELS):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{unlockdowner.user.id}>")
            return

        if reason is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{unlockdowner.user.id}> Please provide a reason!\n\n"
                                         "Example: **+lockdown <Reason>**")
            return

        everyone_id = str(ctx.guild.id)
        send_messages = int(Permissions.SEND_MESSAGES)
        failed_channels = []
        for (channel_id, channel_name) in get_locked_channels():            
            try:
                channel = await ctx.channel._http.get_channel(channel_id)
                overwrites = channel.get("permission_overwrites", [])
                everyone = next((set for set in overwrites if str(set["id"]) == everyone_id and int(set["type"]) == 0), None)

                if everyone is None:
                    continue

                allow = int(everyone.get("allow", "0"))
                deny = int(everyone.get("deny", "0"))

                deny = deny & ~send_messages
                await ctx.channel._http.edit_channel_permissions(channel_id, everyone_id, allow=allow, deny=deny, type=0)
                remove_locked_channel(channel_id)

            except fluxer.HTTPException as e:
                print(f"[UNLOCKDOWN ERROR] Channel {channel_id}: {e}")
                failed_channels.append(channel_id)

        unlockdown_timestamp = int(datetime.now(timezone.utc).timestamp())
        unlockdown_time = f"<t:{unlockdown_timestamp}:F>"
        color=int("00FFFF", 16)
        embed0 = self.make_moderation_embed(
            title="🔓 Server lockdown lifted", description="All regular server channels have been unlocked again", color=color,
            fields=[("Successfully lifted lockdown", "", True), ("Lockdown lifting time", unlockdown_time, True), 
                    ("Failed", "\n".join(f"<#{channel_id}>" for channel_id in failed_channels) or "None", True)], footer=True,)   
        embed = self.make_moderation_embed(
            title="🔓 Server lockdown lifted", description=f"All regular server channels have been unlocked by <@!{unlockdowner.user.id}>.", color=color,
            fields=[("Successfully lifted lockdown", "", True), ("Lockdown time", unlockdown_time, True), 
                    ("Failed", "\n".join(f"<#{channel_id}>" for channel_id in failed_channels) or "None", True), ("Reason", reason, False)], footer=True,)  

        sub_to_db("unlockdown", unlockdowner.user.id, reason, unlockdown_time)
        await ctx.channel.send(embed=embed0)
        admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
        await admin_channel.send(embed=embed)

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Admincoms(bot))
