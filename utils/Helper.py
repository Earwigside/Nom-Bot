import fluxer
from fluxer import Permissions, NotFound, Forbidden
import asyncio

async def get_top_role(guild, member):
    roles = await guild.fetch_roles()
    member_roles = [role for role in roles if role.id in member.roles]
    return max(member_roles, key=lambda r: r.position, default=None)

async def send_temp_message(ctx, content=None, delay=5, *, embed=None, file=None, reply=False, delete_after=True): 
    if reply:
        try:
            message = await ctx.reply(content, embed=embed, file=file)
        except NotFound:
            message = await ctx.channel.send(content, embed=embed, file=file)
    else:
        message = await ctx.channel.send(content, embed=embed, file=file)
    if delete_after:
        await asyncio.sleep(delay)
        try:
            await message.delete()
        except (NotFound, Forbidden):
            pass
    return message

async def has_permission(guild, member, permission):
    roles = await guild.fetch_roles()
    return any(role.id in member.roles and role.permissions & (Permissions.ADMINISTRATOR | permission) for role in roles)

async def check_role_hierarchy(guild, executor, target):
    executor_top_role = await get_top_role(guild, executor)
    target_top_role = await get_top_role(guild, target)
    if executor_top_role and target_top_role:
        return target_top_role.position < executor_top_role.position
    return True

