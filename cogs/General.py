import time
import fluxer
from fluxer import Embed
from fluxer.cog import Cog
from utils.Helper import send_temp_message
from utils.Variables import INVITE_LINK

class General(Cog):
    def __init__(self, bot):
        super().__init__(bot)

    @Cog.command(name="ping")
    async def ping(self, ctx):
        author = ctx.author
        author_name = (getattr(author, "display_name", None) or getattr(author, "username", None) or str(author))

        start = time.perf_counter()
        placeholder = await ctx.reply("Pinging...")
        bot_response_time = (time.perf_counter() - start) * 1000

        embed = Embed(
            title="Pong! 🏓",
            color=int("32CD32", 16)
        )
        embed.add_field(name="", value="")
        embed.add_field(
            name="Bot Response Time",
            value=f"➜ {bot_response_time:.2f} ms",
            inline=False
        )
        embed.add_field(name="", value="")
        embed.set_footer(text=f"Requested by {author_name}", icon_url=author.avatar_url or "https://i.pinimg.com/originals/02/43/9f/02439f474a39bd22eddfa833c0fb571e.png")
        await send_temp_message(ctx, embed=embed, reply=True, delete_after=False)
        await placeholder.delete()

    @Cog.command(name="invite")
    async def invite(self, ctx):
        embed = Embed(description=f"Join our server by clicking our invite link: [here]({INVITE_LINK}) !", color=0x82FFFF)
        await send_temp_message(ctx, embed=embed, delete_after=False)

async def setup(bot):
    await bot.add_cog(General(bot))
