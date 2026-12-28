from fluxer import Embed, Permissions
import fluxer
from fluxer.cog import Cog
import asyncio
import datetime
from datetime import datetime, timedelta, timezone
import sqlite3
from urllib.parse import urlparse
import re
import os
from docx import Document
from docx.shared import Inches, Pt
import inspect
from docx.shared import RGBColor

ADMIN_CHANNEL_ID = 1579851053451456555
LAUGHGIF=1580713202985992198
DB_FILE_PATH = "database/.db"

def initialize_db():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Modcommand_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action_type TEXT,
            moderator_id INTEGER,
            reason TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_to_db(action_type, user_id, moderator_id, reason, timestamp=None):
    if timestamp is None:
        timestamp = int(datetime.now(timezone.utc).timestamp())
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Modcommand_logs (action_type, user_id, moderator_id, reason, timestamp)
        VALUES (?, ?, ?, ?, ?)
    ''', (action_type, user_id , moderator_id, reason, timestamp))
    conn.commit()
    conn.close()

def get_warn_count(user_id):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM Modcommand_logs WHERE user_id = ? AND action_type = 'warn'",
        (user_id,)
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_user_warnings(user_id):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT moderator_id, reason, timestamp
        FROM Modcommand_logs
        WHERE user_id = ? AND action_type = 'warn'
        ORDER BY id ASC
    """, (user_id,))
    warnings = cursor.fetchall()
    conn.close()
    return warnings

def clear_user_warnings(user_id, warning_number=None):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    if warning_number is None:
        cursor.execute("""
            DELETE FROM Modcommand_logs
            WHERE user_id = ? AND action_type = 'warn'
        """, (user_id,))
    else:
        cursor.execute("""
            DELETE FROM Modcommand_logs
            WHERE id = (
                SELECT id
                FROM Modcommand_logs
                WHERE user_id = ? AND action_type = 'warn'
                ORDER BY id ASC
                LIMIT 1 OFFSET ?
            )
        """, (user_id, warning_number - 1))
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted_count

class Modcoms(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot 
        initialize_db()

    async def get_top_role(self, guild, member):
        roles = await guild.fetch_roles()
        member_roles = [role for role in roles if role.id in member.roles]
        return max(member_roles, key=lambda r: r.position, default=None)

    async def send_temp_message(self, ctx, content, delay=5):
        reply = await ctx.channel.send(content)
        await asyncio.sleep(delay)
        await reply.delete()
    
    async def has_permission(self, guild, member, permission):
        roles = await guild.fetch_roles()
        return any(role.id in member.roles and role.permissions & (Permissions.ADMINISTRATOR | permission) for role in roles)

    async def check_role_hierarchy(self, guild, executor, target):
        executor_top_role = await self.get_top_role(guild, executor)
        target_top_role = await self.get_top_role(guild, target)
        if executor_top_role and target_top_role:
            return target_top_role.position < executor_top_role.position
        return True

    def make_moderation_embed(self, title, description, color, target, fields, *, footer=False, image_url=None, image_link=False):
        target_user = getattr(target, "user", target)
        embed = Embed(title=title, description=description, color=color)
        for name, value, inline in fields:
            embed.add_field(name=name, value=str(value), inline=inline)
        embed.set_thumbnail(url=target_user.avatar_url or target_user.default_avatar_url)
        if footer:
            embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
        if image_url:
            embed.set_image(url=image_url)
        if image_link:
            link_text = (f"[Click here to view the image]({image_url})" if image_url else "No image link provided.")
            embed.add_field(name="Image link if provided", value=link_text, inline=False)
        return embed

    # Warning Command
    @Cog.command(name="warn")
    async def warn(self, ctx, member: fluxer.User = None, *, reason: str = None):
        """warn a member from the server""" 
        warner = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, warner, Permissions.MANAGE_MESSAGES):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{warner.user.id}>")
            return
        if member is None or reason is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> Please add all infos! \n\n" 
                                           "Example: **+warn <@Username> <Reason>**")
            return
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                           "Example: **+warn <@Username>**")
            return
        # Reject a URL in the reason position
        if reason.startswith(("http://", "https://", "www.")):
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> You must provide a reason not an image URL! \n\n" 
                                           "Example: **+warn <@Username> <Reason>**")
            return
        
        member_id = int(member_check)
        try:
            target = await ctx.guild.fetch_member(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await self.send_temp_message(ctx, f"❌ You can not warn the server owner. <@!{warner.user.id}>")
                return
            
            if target.user.bot:
                await self.send_temp_message(ctx, f"❌ You can not warn server bots. <@!{warner.user.id}>")
                return
            
            if member_id == ctx.author.id:
                await self.send_temp_message(ctx, f"❌ You can not warn yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}> <@!{warner.user.id}>")
                return

            if not await self.check_role_hierarchy(ctx.guild, warner, target):
                await self.send_temp_message(ctx, f"❌ You can not ban a member with equal or higher role than yours. <@!{warner.user.id}>")
                return
        
            warn_timestamp = int(datetime.now(timezone.utc).timestamp())
            warn_time = f"<t:{warn_timestamp}:F>"
            log_to_db("warn", member_id, warner.user.id, reason, warn_time)
            warning_count = get_warn_count(member_id)            
            color = int("F0FD00", 16)
            embed0 = self.make_moderation_embed(
                title="You have been warned",
                description=f"Hey <@!{member_id}> it looks like you did something against our rules.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Warned time", warn_time, True), ("Reason", reason, True), ("Your total warnings:", str(warning_count), True)],
                footer=True
            )
            embed = self.make_moderation_embed(
                title="Member Warned",
                description=f"<@!{member_id}> has been warned by <@!{warner.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Warned time", warn_time, True), ("Reason", reason, True), (f"Total warnings of <@!{member_id}>", str(warning_count), True)],
                footer=True
            )
            embed1 = self.make_moderation_embed(
                title="Member Warned",
                description=f"<@!{member_id}> has been warned.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Warned time", warn_time, True), (f"Total warnings of <@!{member_id}>", str(warning_count), False)],
                footer=True
            )
            try:
                await target.user.send(embed=embed0)
            except fluxer.HTTPException:
                await self.send_temp_message(ctx, f"<@!{warner.user.id}> I could not dm the user: <@!{member_id}>")
            await ctx.channel.send(f"<@!{warner.user.id}> You warned <@!{member_id}>") 
            await ctx.channel.send(embed=embed1)             
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
    
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> The user <@!{member_id}> is not in the server!")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> I do not have permission to warn this user.")
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{warner.user.id}> An unexpected error occurred: {e}")

    # Warning amount command
    @Cog.command(name="check")
    async def check(self, ctx, member: fluxer.User = None):
        """Show all warnings of a member."""
        viewer = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, viewer, Permissions.MANAGE_MESSAGES):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{viewer.user.id}>")
            return

        if member is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> Please add all infos!\n\n" 
                                        "Example: **+check <@Username>**")
            return

        member_clean = member.strip("<@!>")
        if not member_clean.isdigit():
            await self.send_temp_message(ctx, f"❌ <@!{viewer.user.id}> Invalid member! Please make sure the member is correct.\n\n"
                                        "Example: **+check <@Username>**")
            return

        member_id = int(member_clean)
        try:
            try:
                target = await ctx.guild.fetch_member(member_id)
                in_server = True
            except fluxer.NotFound:
                await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> The user <@!{member_id}> is not in the server and has no warning records.")
                target = None
                in_server = False

            warnings = get_user_warnings(member_id)                
            if in_server and not warnings:
                await self.send_temp_message(ctx, f"✅ <@!{viewer.user.id}> The member <@!{member_id}> has no warning records.")
                return
            elif not in_server and warnings:
                await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> The user <@!{member_id}> is not in the server but has warning records.")
                return
            checking_timestamp = int(datetime.now(timezone.utc).timestamp())
            checking_time = f"<t:{checking_timestamp}:F>"               
            color = int("FAA61A", 16)
            embed = self.make_moderation_embed(
                title="Member Warnings",
                description=f" <@!{viewer.user.id}> Reviewing the total warnings recorded for <@!{member_id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Checking time", checking_time, True)],
                footer=True
            )
            for index, (moderator_id, reason, timestamp) in enumerate(warnings, start=1):
                embed.add_field(name=f"Warning #{index}", value=( f"**Reason:** {reason}\n\n"), inline=False)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)

        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> I do not have permission to check the warnings of this user.")
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{viewer.user.id}> An unexpected error occurred: {e}")            

    # Warnings clearing all
    @Cog.command(name="clearwarnings")
    async def clearwarnings(self, ctx, member: fluxer.User = None, *, warning_number: str = None):
        """Clear all warnings or one specific warning."""
        clearer = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, clearer, Permissions.MANAGE_MESSAGES):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{clearer.user.id}>")
            return

        if member is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{clearer.user.id}> Please add all infos!\n\n" 
                                        "Example: **+clearwarnings <@Username> <Warn number>**")
            return

        member_clean = member.strip("<@!>")
        if not member_clean.isdigit():
            await self.send_temp_message(ctx, f"❌ <@!{clearer.user.id}> Invalid member! Please make sure the member is correct.\n\n"
                                        "Example: **+clearwarnings <@Username>**")
            return

        if warning_number is not None:
            if not warning_number.isdigit() or int(warning_number) < 1:
                await self.send_temp_message(ctx, f"❌ <@!{clearer.user.id}> Invalid warning number! Please provide one positive number only.\n\n"
                                            "Example: **+clearwarnings <@Username> <3 or 4 or 5 etc.>**")
                return
            warning_number = int(warning_number)

        member_id = int(member_clean)
        try:
            target = await ctx.guild.fetch_member(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await self.send_temp_message(ctx, f"❌ You can not clear warnings from the server owner. <@!{clearer.user.id}>")
                return
            
            if target.user.bot:
                await self.send_temp_message(ctx, f"❌ You can not clear warnings from the server bots. <@!{clearer.user.id}>")
                return
            
            if member_id == ctx.author.id:
                await self.send_temp_message(ctx, f"❌ You can not clear your own warnings yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}> <@!{clearer.user.id}>")
                return

            if not await self.check_role_hierarchy(ctx.guild, clearer, target):
                await self.send_temp_message(ctx, f"❌ You can not clear the warnings of a member with equal or higher role than yours. <@!{clearer.user.id}>")
                return

            warnings = get_user_warnings(member_id)
            if not warnings:
                await self.send_temp_message(ctx, f"ℹ️ <@!{clearer.user.id}> The member <@!{member_id}> has no recorded warnings.")
                return

            if warning_number is not None:
                if warning_number > len(warnings):
                    await self.send_temp_message(ctx, f"❌ <@!{clearer.user.id}> Warning #{warning_number} does not exist for <@!{member_id}>.")
                    return

                warnings = [warnings[warning_number - 1]]
                cleared_text = f"Warning #{warning_number}"
            else:
                cleared_text = f"({len(warnings)}) warnings"

            deleted_count = clear_user_warnings(member_id, warning_number)
            if deleted_count == 0:
                await self.send_temp_message(ctx, f"❌ <@!{clearer.user.id}> An error occured, no warnings could be deleted.")
                return
            clearwarnings_timestamp = int(datetime.now(timezone.utc).timestamp())
            clearwarnings_time = f"<t:{clearwarnings_timestamp}:F>"    
            color = int("92B2FF", 16)
            embed0 = self.make_moderation_embed(
                title="Your warnings have been cleared",
                description=f"Hey <@!{member_id}> it looks like some warnings have been removed, good news :).",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Clearing time", clearwarnings_time, True), ("Cleared Warnings", cleared_text, True)],
                footer=True
            )
            embed = self.make_moderation_embed(
                title="Member cleared warnings",
                description=f"A specific amount of warnings of <@!{member_id}> have been cleared by <@!{clearer.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Clearing time", clearwarnings_time, True),("Cleared Warnings", cleared_text, True)],
                footer=True
            )
            embed1 = self.make_moderation_embed(
                title="Member cleared warnings",
                description=f"A specific amount of warnings of <@!{member_id}> have been cleared by <@!{clearer.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Clearing time", clearwarnings_time, True),("Cleared Warnings", cleared_text, True)],
                footer=True
            )
            # Display the deleted warning contents, just like +check
            for index, (moderator_id, reason, timestamp) in enumerate(warnings, start=1):
                embed0.add_field(name=f"Warning #{index}", value=f"**Reason:** {reason}\n", inline=False)
                embed.add_field(name=f"Warning #{index}", value=f"**Reason:** {reason}\n", inline=False)
            try:
                await target.user.send(embed=embed0)  # Try sending the DM
            except fluxer.HTTPException:
                await self.send_temp_message(ctx, f"<@!{clearer.user.id}> I could not dm the user: <@!{member_id}>")

            await ctx.channel.send(f"<@!{clearer.user.id}> cleared {cleared_text} from the member <@!{member_id}>")              
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await ctx.channel.send(embed=embed1)

        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{clearer.user.id}> The user <@!{member_id}> is not in the server!")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{clearer.user.id}> I do not have permission to clear the warnings of this user.")
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{clearer.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{clearer.user.id}> An unexpected error occurred: {e}")  

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Modcoms(bot))
