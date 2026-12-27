import fluxer
from fluxer import Permissions, Embed
from fluxer.cog import Cog
import asyncio
from datetime import datetime, timedelta, timezone

ADMIN_CHANNEL_ID = 1579851053451456555
LAUGHGIF=1580713202985992198

class Roles(Cog):
    def __init__(self, bot):
        super().__init__(bot)        
        self.bot = bot        
    
    async def get_top_role(self, guild, member):
        roles = await guild.fetch_roles()
        member_roles = [role for role in roles if role.id in member.roles]
        return max(member_roles, key=lambda r: r.position, default=None)

    async def send_temp_message(self, ctx, content=None, embed=None, delay=5):
        reply = await ctx.channel.send(content, embed=embed)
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
    
    def make_moderation_embed(self, title, description, color, fields, *, footer=False):
        embed = Embed(title=title, description=description, color=color)
        for name, value, inline in fields:
            embed.add_field(name=name, value=str(value), inline=inline)
        if footer:
            embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
        return embed
    
    @Cog.command(name="addrole")
    async def addrole(self, ctx, member: fluxer.User = None, role_id: str = None):
        """Command to add a role to a member."""
        addroler = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, addroler, Permissions.MANAGE_ROLES):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{addroler.user.id}>")
            return    
        if member is None or role_id is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> Please provide all info!\n\n" 
                                           "Example: **+addrole <@Username> <Rolename>**")    
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> Invalid member! Please make sure the user is in the correct position.\n\n" 
                                           "Example: **+addrole <@Username>**")        
            return
        member_id = int(member_check)
        role_check = role_id.strip("<@&>")
        if not role_check.isdigit():
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> Invalid Rolename or RoleID! Please make sure the role is correct.\n\n" 
                                           "Example: **+addrole <@Username> <Rolename or RoleID>**")  
            return      
        member_id = int(member_check)    
        role_id = int(role_check)    
        try:
            target_member = await ctx.guild.fetch_member(member_id)
            roles = await ctx.guild.fetch_roles()
            role = next((r for r in roles if r.id == role_id), None)
            if role is None:
                await self.send_temp_message(ctx, f"❌ The role does not exist. Please try again. <@!{addroler.user.id}>")
                return
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await self.send_temp_message(ctx, f"❌ You can not add a role to the server owner. <@!{addroler.user.id}>")
                return
            
            if target_member.user.bot:
                await self.send_temp_message(ctx, f"❌ You can not add a role to the server bots. <@!{addroler.user.id}>")
                return
            
            if member_id == ctx.author.id:
                await self.send_temp_message(ctx, f"❌ You can not add a role to yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}> <@!{addroler.user.id}>")
                return

            if not await self.check_role_hierarchy(ctx.guild, addroler, target_member):
                await self.send_temp_message(ctx, f"❌ You can not add a role to a member with equal or higher role than yours. <@!{addroler.user.id}>")
                return
            
            addrole_timestamp = int(datetime.now(timezone.utc).timestamp())
            addrole_time = f"<t:{addrole_timestamp}:F>"
            color=int("AFE1AF", 16)   
            embed0 = self.make_moderation_embed(
                title="Role added succesfully", description="", color=color,
                fields=[(f"Successfully added the <@&{role_id}> role to the member:", f"<@!{member_id}>", False)], footer=True)
            embed = self.make_moderation_embed(
                title="Role added succesfully", description="", color=color,
                fields=[(f"Successfully added the <@&{role_id}> role to the member:", f"<@!{member_id}>", False), ("Added by:", f"<@!{addroler.user.id}>", False), ("Role add time", addrole_time, False)], footer=True)
            embed2 = self.make_moderation_embed(
                title="", description="", color=color,
                fields=[(f"⚠️ Wait <@!{addroler.user.id}>:", f"The member <@!{member_id}> already has this role <@&{role_id}>.", False)], footer=True)
            
            if role_id in target_member.roles:
                await ctx.channel.send(embed=embed2)
                return

            await target_member.add_role(role_id)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await ctx.channel.send(embed=embed0)

        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"❌ <@!{addroler.user.id}> The user <@!{member_id}> left the this server or does not exist")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> I do not have permission to add a role to this user.")
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{addroler.user.id}> An unexpected error occurred: {e}")

    @Cog.command(name="removerole")
    async def removerole(self, ctx, member: fluxer.User = None, role_id: str = None):
        """Command to remove a role from a member."""
        unaddroler = await ctx.guild.fetch_member(ctx.author.id)
        await ctx.delete()
        if not await self.has_permission(ctx.guild, unaddroler, Permissions.MANAGE_ROLES):
            await self.send_temp_message(ctx, f"❌ You do not have permission to execute this command. <@!{unaddroler.user.id}>")
            return   
        if member is None or role_id is None:
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> Please provide all info!\n\n" 
                                           "Example: **+removerole <@Username> <Rolename>**")    
        member_check = member.strip("<@!>")
        if not member_check.isdigit():
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> Invalid member! Please make sure the user is in the correct position.\n\n" 
                                           "Example: **+removerole <@Username>**")        
            return
        member_id = int(member_check)
        role_check = role_id.strip("<@&>")
        if not role_check.isdigit():
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> Invalid Rolename or RoleID! Please make sure the role is correct.\n\n" 
                                           "Example: **+removerole <@Username> <Rolename or RoleID>**")      
            return  
        member_id = int(member_check)    
        role_id = int(role_check)  
        try:    
            target_member = await ctx.guild.fetch_member(member_id)
            roles = await ctx.guild.fetch_roles()
            role = next((r for r in roles if r.id == role_id), None)
            if role is None:
                await self.send_temp_message(ctx, f"❌ The role does not exist. Please try again. <@!{unaddroler.user.id}>")
                return
            guild_data = await ctx._http.get_guild(ctx.guild.id)
            owner_id = int(guild_data["owner_id"])

            if member_id == owner_id:
                await self.send_temp_message(ctx, f"❌ You can not remove a role from the server owner. <@!{unaddroler.user.id}>")
                return
            
            if target_member.user.bot:
                await self.send_temp_message(ctx, f"❌ You can not remove a role from the server bots. <@!{unaddroler.user.id}>")
                return
            
            if member_id == ctx.author.id:
                await self.send_temp_message(ctx, f"❌ You can not remove a role from yourself. Are you serious? <a:criipy_heheboi:{LAUGHGIF}> <@!{unaddroler.user.id}>")
                return

            if not await self.check_role_hierarchy(ctx.guild, unaddroler, target_member):
                await self.send_temp_message(ctx, f"❌ You can not remove a role to a member with equal or higher role than yours. <@!{unaddroler.user.id}>")
                return
            
            unaddrole_timestamp = int(datetime.now(timezone.utc).timestamp())
            unaddrole_time = f"<t:{unaddrole_timestamp}:F>"
            color=int("F88379", 16)   
            embed0 = self.make_moderation_embed(
                title="Role removed succesfully", description="", color=color,
                fields=[(f"Successfully removed the <@&{role_id}> role from the member:", f"<@!{member_id}>", False)], footer=True,)
            embed = self.make_moderation_embed(
                title="Role removed succesfully", description="", color=color,
                fields=[(f"Successfully removed the <@&{role_id}> role from the member:", f"<@!{member_id}>", False), ("Removed by:", f"<@!{unaddroler.user.id}>", False), ("Role remove time", unaddrole_time, False)], footer=True,)
            embed2 = self.make_moderation_embed(
                title="", description="", color=color,
                fields=[(f"⚠️ Wait <@!{unaddroler.user.id}>:", f"The member <@!{member_id}> does not have this role <@&{role_id}>.", False)], footer=True)
            
            if role_id not in target_member.roles:
                await ctx.channel.send(embed=embed2)
                return

            await target_member.remove_role(role_id)
            admin_channel = await self.bot.fetch_channel(ADMIN_CHANNEL_ID)
            await admin_channel.send(embed=embed)
            await ctx.channel.send(embed=embed0)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"❌ <@!{unaddroler.user.id}> The user <@!{member_id}> left the this server or does not exist")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> I do not have permission to remove a role to this user.")
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{unaddroler.user.id}> An unexpected error occurred: {e}")

async def setup(bot):
    await bot.add_cog(Roles(bot))