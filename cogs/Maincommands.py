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
from docx.shared import RGBColor
from utils.Helper import has_permission, check_role_hierarchy, send_temp_message
from utils.Variables import ADMIN_CHANNEL_ID, LAUGHGIF, DB_FILE_PATH

def initialize_db():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Maincommand_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action_type TEXT,
            moderator_id INTEGER,
            reason TEXT,
            timestamp TEXT,
            image_url TEXT,
            timeout_duration INTEGER
        )
    ''')
    conn.commit()
    conn.close()

def log_to_db(action_type, user_id, moderator_id, reason, timestamp=None, image_url=None, timeout_duration=None):
    if timestamp is None:
        timestamp = int(datetime.now(timezone.utc).timestamp())
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Maincommand_logs (action_type, user_id, moderator_id, reason, timestamp, image_url, timeout_duration)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (action_type, user_id , moderator_id, reason, timestamp, image_url, timeout_duration))
    conn.commit()
    conn.close()

class Maincoms(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot       
        initialize_db()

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
    
    async def create_ban_transcript(self, ctx, target):
        guild = ctx.guild
        http = ctx._http
        cutoff = datetime.now(timezone.utc) - timedelta(days=14)

        folder = "ban_transcripts"
        os.makedirs(folder, exist_ok=True)

        username = getattr(target, "username", "Unknown")
        user_id = str(target.id)

        safe_username = re.sub(r'[\\/:*?"<>|]', "_", username)

        filename = f"{safe_username}_{user_id}.docx"
        filepath = os.path.join(folder, filename)

        messages_found = []
        channels = await ctx._http.get_guild_channels(guild.id)

        for channel in channels:
            # Only channels with a usable message history
            channel_id = str(channel["id"])
            channel_name = channel.get("name", channel_id)

            before = None

            while True:
                params = {"limit": 100}

                if before is not None:
                    params["before"] = before

                try:
                    route = http._route(
                        "GET",
                        "/channels/{channel_id}/messages",
                        channel_id=channel_id
                    )

                    messages = await http.request(
                        route,
                        params=params
                    )

                except Exception:
                    # Skip channels the bot cannot access
                    break

                if not messages:
                    break

                stop_pagination = False

                for msg in messages:
                    author = msg.get("author") or {}

                    if str(author.get("id")) != user_id:
                        continue

                    timestamp = datetime.fromisoformat(
                        msg["timestamp"].replace("Z", "+00:00")
                    )

                    if timestamp < cutoff:
                        stop_pagination = True
                        continue

                    messages_found.append({
                        "timestamp": timestamp,
                        "channel": channel_name,
                        "channel_id": channel_id,
                        "content": msg.get("content") or "[No text content]",
                        "message_id": str(msg.get("id")),
                        "attachments": msg.get("attachments", [])
                    })
                if stop_pagination:
                    break
                # Messages are returned newest first
                oldest_message = messages[-1]
                before = str(oldest_message["id"])

                oldest_time = datetime.fromisoformat(
                    oldest_message["timestamp"].replace("Z", "+00:00")
                )

                if oldest_time < cutoff or len(messages) < 100:
                    break

                await asyncio.sleep(0.15)

        # Create compact Word document
        doc = Document()

        # Reduce page margins
        section = doc.sections[0]
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.65)
        section.right_margin = Inches(0.65)

        # Default font
        style = doc.styles["Normal"]
        style.font.name = "Arial"
        style.font.size = Pt(9)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.line_spacing = 1.0
        doc.add_heading("Member Ban Transcript", 0)

        header = doc.add_paragraph()
        header.paragraph_format.space_after = Pt(5)

        header.add_run(f"Username: {username}\n")
        header.add_run(f"User ID: {user_id}\n")
        header.add_run(f"Server: {guild.name}\n")
        header.add_run("Period: Last 14 days\n")
        header.add_run(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
        )

        doc.add_heading("Message History", level=1)

        messages_found.sort(key=lambda x: x["timestamp"])

        if not messages_found:
            doc.add_paragraph("No messages found in the last 14 days.")

        previous_channel = None

        for msg in messages_found:

            # Only show channel heading when channel changes
            if msg["channel"] != previous_channel:
                heading = doc.add_paragraph()
                heading.paragraph_format.space_before = Pt(5)
                heading.paragraph_format.space_after = Pt(1)

                run = heading.add_run(f"#{msg['channel']}")
                run.bold = True
                run.font.size = Pt(10)

                previous_channel = msg["channel"]

            # Timestamp and message in one paragraph
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(1)
            paragraph.paragraph_format.line_spacing = 1.0

            timestamp = msg["timestamp"].strftime("%d.%m.%Y %H:%M")

            time_run = paragraph.add_run(f"[{timestamp}] ")
            time_run.bold = True
            time_run.font.color.rgb = RGBColor(120, 120, 120)

            paragraph.add_run(msg["content"])

            # Attachments
            for attachment in msg["attachments"]:
                url = attachment.get("url")

                if url:
                    attachment_paragraph = doc.add_paragraph()
                    attachment_paragraph.paragraph_format.left_indent = Inches(0.2)
                    attachment_paragraph.paragraph_format.space_after = Pt(0)

                    attachment_paragraph.add_run(f"Attachment: {url}")

        doc.save(filepath)

        return filepath, len(messages_found)
    
    #Kick Command
    @Cog.command(name="kick")
    async def kick(self, ctx, member: fluxer.User = None, *, reason: str = None):
        """Kick a member from the server""" 
        kicker = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await has_permission(ctx.guild, kicker, Permissions.KICK_MEMBERS):
            await send_temp_message(ctx, f"❌ <@!{kicker.user.id}> You do not have permission to execute this command.")
            return
        if member is None or reason is None:
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> Please add all infos! \n\n" 
                                           "Example: **+kick <@Username> <Reason> <ImageLink as proof>**")
            return
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                           "Example: **+kick <@Username>**")
            return
        parts = reason.rsplit(maxsplit=1) if reason else []
        image_url = None
        # Extract an image URL only if it is the final standalone word
        if parts and re.fullmatch(r"https?://\S+|www\.\S+", parts[-1]):
            image_url = parts[-1]
            reason = parts[0] if len(parts) > 1 else None
        # Reject a URL in the reason position
        if reason is None or re.search(r"https?://|www\.", reason, re.IGNORECASE):
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> you must provide a reason before the image URL! \n\n" 
                                           "Example: **+kick <@Username> <Reason> <ImageLink as proof>**")
            return
        # Validate optional image URL
        if image_url is not None and not image_url.startswith(("http://", "https://", "www.")):
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> the Image URL is invalid!")
            return
        member_id = int(member_check)
        try:
            target = await self.bot.fetch_user(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await send_temp_message(ctx, f"❌ <@!{kicker.user.id}> You can not kick the server owner.")
                return
            
            if target.bot:
                await send_temp_message(ctx, f"❌ <@!{kicker.user.id}> You can not kick server bots.")
                return
            
            if member_id == ctx.author.id:
                await send_temp_message(ctx, f"❌ <@!{kicker.user.id}> You can not kick yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}>")
                return
            
            try:
                target_member = await ctx.guild.fetch_member(member_id)
            except fluxer.NotFound:
                target_member = None
            if target_member is None:    
                await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> The user <@!{member_id}> is not a member of this server!")
                return

            if target_member is not None:
                if not await check_role_hierarchy(ctx.guild, kicker, target_member):
                    await send_temp_message(ctx, f"❌ <@!{kicker.user.id}> You can not kick a member with equal or higher role than yours.")
                    return

            kick_timestamp = int(datetime.now(timezone.utc).timestamp())
            kick_time = f"<t:{kick_timestamp}:F>"
            color = int("FF8800", 16)
            embed0 = self.make_moderation_embed(
                title="You have been kicked",
                description=f"Hey <@!{member_id}> it looks like you did something against our rules.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Kicked time", kick_time, True), ("Reason", reason, False)],
                footer=True,
                image_url=image_url,
                image_link=True
            )
            embed = self.make_moderation_embed(
                title="Member Kicked",
                description=f"<@!{member_id}> has been kicked from the server by <@!{kicker.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Kicked time", kick_time, True), ("Reason", reason, False)],
                footer=True,
                image_url=image_url,
                image_link=True
            )
            embed1 = self.make_moderation_embed(
                title="Member Kicked",
                description=f"<@!{member_id}> has been kicked from the server.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Kicked time", kick_time, True)],
                footer=True
            )

            log_to_db("kick", member_id, kicker.user.id, reason, kick_time, image_url=image_url)
            try:
                await target.send(embed=embed0)  # Try sending the DM
            except fluxer.HTTPException:
                await send_temp_message(ctx, f"<@!{kicker.user.id}> I could not dm the user: <@!{member_id}>")
            await send_temp_message(ctx, f"<@!{kicker.user.id}> you kicked <@!{member_id}> from the server")         
            await ctx.guild.kick(member_id, reason=reason)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await send_temp_message(ctx, embed=embed1, delete_after=False)

        except fluxer.NotFound:
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> The user <@!{member_id}> does not exist!")
        except fluxer.Forbidden:
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> I do not have permission to kick this user.")
        except fluxer.HTTPException as e:
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> A network error occurred: {e}")
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ <@!{kicker.user.id}> An unexpected error occurred: {e}")

    # Ban Command
    @Cog.command(name="ban")
    async def ban(self, ctx, member: fluxer.User = None, *, reason: str = None):
        """ban a member from the server""" 
        banner = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await has_permission(ctx.guild, banner, Permissions.BAN_MEMBERS):
            await send_temp_message(ctx, f"❌ <@!{banner.user.id}> You do not have permission to execute this command.")
            return
        if member is None or reason is None:
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> Please add all infos! \n\n" 
                                           "Example: **+ban <@Username> <Reason> <ImageLink as proof>**")
            return
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                           "Example: **+ban <@Username>**")
            return
        parts = reason.rsplit(maxsplit=1) if reason else []
        image_url = None
        # Extract an image URL only if it is the final standalone word
        if parts and re.fullmatch(r"https?://\S+|www\.\S+", parts[-1]):
            image_url = parts[-1]
            reason = parts[0] if len(parts) > 1 else None
        # Reject a URL in the reason position
        if reason is None or re.search(r"https?://|www\.", reason, re.IGNORECASE):
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> you must provide a reason before the image URL! \n\n" 
                                           "Example: **+ban <@Username> <Reason> <ImageLink as proof>**")
            return
        # Validate optional image URL
        if image_url is not None and not image_url.startswith(("http://", "https://", "www.")):
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> the Image URL is invalid!")
            return
        member_id = int(member_check)
        try:
            target = await self.bot.fetch_user(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await send_temp_message(ctx, f"❌ <@!{banner.user.id}> You can not ban the server owner.")
                return
            
            if target.bot:
                await send_temp_message(ctx, f"❌ <@!{banner.user.id}> You can not ban server bots.")
                return
            
            if member_id == ctx.author.id:
                await send_temp_message(ctx, f"❌ <@!{banner.user.id}> You can not ban yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}>")
                return

            try:
                target_member = await ctx.guild.fetch_member(member_id)
            except fluxer.NotFound:
                target_member = None

            if target_member is not None:
                if not await check_role_hierarchy(ctx.guild, banner, target_member):
                    await send_temp_message(ctx, f"❌ <@!{banner.user.id}> You can not ban a member with equal or higher role than yours.")
                    return
        
            ban_timestamp = int(datetime.now(timezone.utc).timestamp())
            ban_time = f"<t:{ban_timestamp}:F>"
            color = int("FF0000", 16)
            embed0 = self.make_moderation_embed(
                title="You have been banned",
                description=f"Hey <@!{member_id}> it looks like you did something against our rules.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Banned time", ban_time, True), ("Reason", reason, False)],
                footer=True,
                image_url=image_url,
                image_link=True
            )

            embed = self.make_moderation_embed(
                title="Member Banned",
                description=f"<@!{member_id}> has been banned from the server by <@!{banner.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Banned time", ban_time, True), ("Reason", reason, False)],
                footer=True,
                image_url=image_url,
                image_link=True
            )

            embed1 = self.make_moderation_embed(
                title="Member Banned",
                description=f"<@!{member_id}> has been banned from the server.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Banned time", ban_time, True)],
                footer=True
            )
            
            log_to_db("ban", member_id, banner.user.id, reason, ban_time, image_url=image_url)
            try:
                await target.send(embed=embed0)  # Try sending the DM
            except fluxer.HTTPException:
                await send_temp_message(ctx, f"<@!{banner.user.id}> I could not dm the user: <@!{member_id}>")
            await send_temp_message(ctx, f"<@!{banner.user.id}> you banned <@!{member_id}> from the server")         
            # Create transcript before banning
            # try:
            #     print(inspect.signature(ctx._http.get_guild_channels))
            #     print(inspect.getsource(type(ctx._http).get_guild_channels))
            #     print("Guild attributes:")
            #     print([x for x in dir(ctx.guild) if not x.startswith("_")])

            #     print("\nHTTP guild-related methods:")
            #     print([x for x in dir(ctx._http) if "channel" in x.lower() or "guild" in x.lower()])
            #     filepath, message_count = await self.create_ban_transcript(ctx, target)
            #     print(f"Ban transcript saved: {filepath} "f"({message_count} messages)")
            # except Exception as e:
            #     print(f"Transcript creation failed: {e}")
            await ctx.guild.ban(member_id, reason=reason)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await send_temp_message(ctx, embed=embed1, delete_after=False)

        except fluxer.NotFound:
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> The user <@!{member_id}> does not exist!")
        except fluxer.Forbidden:
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> I do not have permission to ban this user.")
        except fluxer.HTTPException as e:
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> A network error occurred: {e}")
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ <@!{banner.user.id}> An unexpected error occurred: {e}")

    # Unban Command
    @Cog.command(name="unban")
    async def unban(self, ctx, member: fluxer.User = None, *, reason: str = None):
        """Unban a member from the server"""
        unbanner = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await has_permission(ctx.guild, unbanner, Permissions.BAN_MEMBERS):
            await send_temp_message(ctx, f"❌ <@!{unbanner.user.id}> You do not have permission to execute this command.")
            return
        if member is None or reason is None:
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> Please add all infos!\n\n" 
                                           "Example: **+unban <@Username> <Reason> <ImageLink as proof>**")
            return
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                           "Example: **+unban <@Username>**")
            return
        parts = reason.rsplit(maxsplit=1) if reason else []
        image_url = None
        # Extract an image URL only if it is the final standalone word
        if parts and re.fullmatch(r"https?://\S+|www\.\S+", parts[-1]):
            image_url = parts[-1]
            reason = parts[0] if len(parts) > 1 else None
        # Reject a URL in the reason position
        if reason is None or re.search(r"https?://|www\.", reason, re.IGNORECASE):
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> you must provide a reason before the image URL! \n\n" 
                                           "Example: **+unban <@Username> <Reason> <ImageLink as proof>**")
            return
        # Validate optional image URL
        if image_url is not None and not image_url.startswith(("http://", "https://", "www.")):
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> the Image URL is invalid!")
            return
        member_id = int(member_check)
        try:
            target = await self.bot.fetch_user(member_id)
            try:
                wrongtarget = await ctx.guild.fetch_member(member_id)
            except fluxer.NotFound:
                wrongtarget = None 

            if wrongtarget is not None:
                await send_temp_message(ctx, f"❌ <@!{unbanner.user.id}> This member is not banned and is currently in the server!")
                return

            unban_timestamp = int(datetime.now(timezone.utc).timestamp())
            unban_time = f"<t:{unban_timestamp}:F>"            
            color = int("008000", 16)
            embed = self.make_moderation_embed(
                title="Member Unbanned",
                description=f"<@!{member_id}> has been unbanned from the server by <@!{unbanner.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Unbanned time", unban_time, True), ("Reason", reason, False)],
                footer=True,
                image_url=image_url,
                image_link=True
            )
            embed1 = self.make_moderation_embed(
                title="Member Unbanned",
                description=f"<@!{member_id}> has been unbanned from the server.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Unbanned time", unban_time, True)],
                footer=True
            )
            # Log the unban action to the JSON file
            log_to_db("unban", member_id, unbanner.user.id, reason, unban_time, image_url=image_url)
            await send_temp_message(ctx, f"<@!{unbanner.user.id}> you unbanned <@!{member_id}> from the server")  
            await ctx.guild.unban(member_id, reason=reason)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await send_temp_message(ctx, embed=embed1, delete_after=False)

        except fluxer.NotFound:
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> The user <@!{member_id}> does not exist!")
        except fluxer.Forbidden:
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> I do not have permission to ban this user.")  
        except fluxer.HTTPException as e:
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> A network error occurred: {e}")
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ <@!{unbanner.user.id}> An unexpected error occurred: {e}")

    # Timeout Command
    @Cog.command(name="timeout")
    async def timeout(self, ctx, member: fluxer.User = None, duration: int = None, reason: str = None):
        """Timeout a member (in minutes)"""   
        timeouter = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await has_permission(ctx.guild, timeouter, Permissions.MODERATE_MEMBERS):
            await send_temp_message(ctx, f"❌ <@!{timeouter.user.id}> You do not have permission to execute this command.")
            return
        if member is None or duration is None or reason is None:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> Please add all infos! \n\n" 
                                           "Example: **+timeout <@Username> <Duration in minutes> <Reason>**")
            return
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                           "Example: **+timeout <@Username>**")
            return
        member_id = int(member_check)        
        try:
            duration = int(duration)
            if duration <= 0:
                raise ValueError
        except (ValueError, TypeError):
            await send_temp_message(ctx, f"<@!{timeouter.user.id}>⚠️ Incorrect command order or invalid duration! \n\n" 
                                           "Example: **+timeout <@Username> <Duration in minutes> <Reason>**")
            return
        try:
            target = await ctx.guild.fetch_member(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await send_temp_message(ctx, f"❌ <@!{timeouter.user.id}> You can not timeout the server owner.")
                return
            
            if target.user.bot:
                await send_temp_message(ctx, f"❌ <@!{timeouter.user.id}> You can not timeout server bots.")
                return
            
            if member_id == ctx.author.id:
                await send_temp_message(ctx, f"❌ <@!{timeouter.user.id}> You can not timeout yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}>")
                return

            if not await check_role_hierarchy(ctx.guild, timeouter, target):
                await send_temp_message(ctx, f"❌ <@!{timeouter.user.id}> You can not timeout a member with equal or higher role than yours.")
                return
        
            timeout_until = datetime.now(timezone.utc) + timedelta(minutes=duration)
            await target.timeout(until=timeout_until.isoformat(), reason=reason)
            timeout_timestamp = int(timeout_until.timestamp())
            timeout_time = f"<t:{timeout_timestamp}:F>"
            color = int("800080", 16)
            embed0 = self.make_moderation_embed(
                title="You have been timed out",
                description=f"Hey <@!{member_id}> it looks like you did something against our rules.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Beginning time", timeout_time, True), 
                        ("Timeout duration", f"{duration} minutes", True), ("Reason", reason, False)],
                footer=True,
            )
            embed = self.make_moderation_embed(
                title="Member Timed Out",
                description=f"<@!{member_id}> has been timed out for {duration} minutes by <@!{timeouter.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Beginning time", timeout_time, True),
                        ("Timeout Duration", f"{duration} minutes", True), ("Reason", reason, False)],
                footer=True
            )
            embed1 = self.make_moderation_embed(
                title="Member Timed Out",
                description=f"<@!{member_id}> has been timed out for {duration} minutes.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Beginning time", timeout_time, True), ("Timeout duration", f"{duration} minutes", True)],
                footer=True
            )

            # Log the timeout action to the database
            log_to_db("timeout", member_id, timeouter.user.id, reason, timeout_time, timeout_duration=duration)
            try:
                await target.user.send(embed=embed0)  # Try sending the DM
            except fluxer.HTTPException:
                await send_temp_message(ctx, f"<@!{timeouter.user.id}> I could not dm the user: <@!{member_id}>")
            await send_temp_message(ctx, f"<@!{timeouter.user.id}> you timeouted <@!{member_id}> for {duration} minutes.")  
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await send_temp_message(ctx, embed=embed1, delete_after=False)

        except fluxer.NotFound:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> The user <@!{member_id}> is either not a member of this server or does not exist.")
        except fluxer.Forbidden:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> I do not have permission to timeout this user.")    
        except fluxer.HTTPException as e:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> A network error occurred: {e}")
        except ValueError:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> Invalid duration! It must be a whole number (e.g., `5`, `10`, `30`).")
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ <@!{timeouter.user.id}> An unexpected error occurred: {e}") 

    # Untimeout command
    @Cog.command(name="untimeout")
    async def untimeout(self, ctx, member: fluxer.User = None, reason: str = None):
        """Remove a timeout from a member."""
        untimeouter = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()

        if not await has_permission(ctx.guild, untimeouter, Permissions.MODERATE_MEMBERS):
            await send_temp_message(ctx, f"❌ <@!{untimeouter.user.id}> You do not have permission to execute this command.")
            return

        if member is None or reason is None:
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> Please add all infos!\n\n"
                                        "Example: **+untimeout <@Username> <Reason>**")
            return

        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> Invalid member! Please make sure the member is correct.\n\n"
                                        "Example: **+untimeout <@Username>**")
            return

        member_id = int(member_check)

        try:
            target = await ctx.guild.fetch_member(member_id)
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await send_temp_message(ctx, f"❌ <@!{untimeouter.user.id}> You can not untimeout the server owner.")
                return

            if target.user.bot:
                await send_temp_message(ctx, f"❌ <@!{untimeouter.user.id}> You can not untimeout server bots.")
                return

            if member_id == ctx.author.id:
                await send_temp_message(ctx, f"❌ <@!{untimeouter.user.id}> You can not untimeout yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}>")
                return

            if not await check_role_hierarchy(ctx.guild, untimeouter, target):
                await send_temp_message(ctx, f"❌ <@!{untimeouter.user.id}> You can not untimeout a member with equal or higher role than yours.")
                return

            # Check whether the member is currently timed out
            if not getattr(target, "communication_disabled_until", None):
                await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> This member is not currently timed out.")
                return
    
            untimeout_timestamp = int(datetime.now(timezone.utc).timestamp())
            untimeout_time = f"<t:{untimeout_timestamp}:F>"
            # Remove timeout
            await target.timeout(until=None, reason=reason)
            color = int("008000", 16)
            embed0 = self.make_moderation_embed(
                title="Your timeout has been removed",
                description=f"Hey <@!{member_id}>, your timeout has been removed.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Your user ID", member_id, True), ("Timeout remove time", untimeout_time, True), ("Reason", reason, False)],
                footer=True,
            )
            embed = self.make_moderation_embed(
                title="Member Timeout Removed",
                description=f"<@!{member_id}>'s timeout has been removed by <@!{untimeouter.user.id}>.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("User ID", member_id, True), ("Timeout remove time", untimeout_time, True), ("Reason", reason, False)],
                footer=True
            )
            embed1 = self.make_moderation_embed(
                title="Member Timeout Removed",
                description=f"<@!{member_id}>'s timeout has been removed.",
                color=color,
                target=target,
                fields=[("Username", f"<@!{member_id}>", True), ("Timeout remove time", untimeout_time, True)],
                footer=True
            )
            log_to_db("untimeout", member_id, untimeouter.user.id, reason, untimeout_time)
            try:
                await target.user.send(embed=embed0)
            except fluxer.HTTPException:
                await send_temp_message(ctx, f"<@!{untimeouter.user.id}> I could not DM the user: <@!{member_id}>")
            await send_temp_message(ctx, f"<@!{untimeouter.user.id}> You removed the timeout from <@!{member_id}>.")
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await send_temp_message(ctx, embed=embed1, delete_after=False)

        except fluxer.NotFound:
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> The user <@!{member_id}> is either not a member of this server or does not exist.")
        except fluxer.Forbidden:
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> I do not have permission to remove this timeout.")
        except fluxer.HTTPException as e:
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> A network error occurred: {e}")
        except Exception as e:
            await send_temp_message(ctx, f"⚠️ <@!{untimeouter.user.id}> An unexpected error occurred: {e}")

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Maincoms(bot))
