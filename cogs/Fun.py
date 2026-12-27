from fluxer import Embed 
import fluxer
from fluxer.cog import Cog
import random
import aiohttp
import asyncio
import os 

GHIPY_API_KEY = os.getenv("GIPHY_API_KEY")
KLIPY_API_KEY = os.getenv("KLIPY_API_KEY")

class Fun(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot

    async def send_temp_message(self, ctx, content, delay=5):
        reply = await ctx.channel.send(content)
        await asyncio.sleep(delay)
        await reply.delete()

    async def cog_load(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=5)
        )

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
            "per_page": 20,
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
        """Fetch a random finished meme."""
        url = "https://meme-api.com/gimme"

        try:
            async with self.session.get(url) as response:
                if response.status != 200:
                    return None

                data = await response.json()

                if data.get("nsfw") or data.get("spoiler"):
                    return None

                meme_url = data.get("url")

                if not meme_url or not meme_url.startswith("https://"):
                    return None

                return {
                    "url": meme_url,
                    "title": data.get("title", "Random Meme"),
                    "subreddit": data.get("subreddit", "memes"),
                    "author": data.get("author", "Unknown"),
                    "post": data.get("postLink")
                }

        except (asyncio.TimeoutError, aiohttp.ClientError):
            return None
        except Exception:
            return None

    @Cog.command(name="hug")
    async def hug(self, ctx, member: fluxer.User = None):
        """Send a random hug GIF to a user."""
        huger = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{huger.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+hug <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            # Fetch random KLIPY media.
            url = await self.get_gif("hug")

            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{huger.user.id}>, I couldn't find a hug GIF at the moment.")
                return
                
            embed = Embed(
                description=f"<@!{huger.user.id}> is hugging <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{huger.user.id}> via Klipy")            
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{huger.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{huger.user.id}> I do not have permission to hug this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{huger.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="slap")
    async def slap(self, ctx, member: fluxer.User = None):
        """Send a random slap GIF to a user."""
        slapper = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{slapper.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+slap <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("slap")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{slapper.user.id}>, I couldn't find a slap GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{slapper.user.id}> is slapping you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{slapper.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{slapper.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{slapper.user.id}> I do not have permission to slap this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{slapper.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="love")
    async def love(self, ctx, member: fluxer.User = None):
        """Send a random love GIF to a user."""
        lover = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{lover.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+love <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("love")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{lover.user.id}>, I couldn't find a love GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{lover.user.id}> is loving you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{lover.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{lover.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{lover.user.id}> I do not have permission to love this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{lover.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="jail")
    async def jail(self, ctx, member: fluxer.User = None):
        """Send a random jail GIF to a user."""
        jailer = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{jailer.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+jail <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("jail")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{jailer.user.id}>, I couldn't find a jail GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{jailer.user.id}> is jailing you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{jailer.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{jailer.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{jailer.user.id}> I do not have permission to jail this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{jailer.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="kiss")
    async def kiss(self, ctx, member: fluxer.User = None):
        """Send a random kiss GIF to a user."""
        kisser = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{kisser.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+kiss <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("kiss")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{kisser.user.id}>, I couldn't find a kiss GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{kisser.user.id}> is kissing you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{kisser.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{kisser.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{kisser.user.id}> I do not have permission to kiss this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{kisser.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="cry")
    async def cry(self, ctx, member: fluxer.User = None):
        """Send a random cry GIF to a user."""
        cryer = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{cryer.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+cry <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("cry")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{cryer.user.id}>, I couldn't find a cry GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{cryer.user.id}> is crying to you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{cryer.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{cryer.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{cryer.user.id}> I do not have permission to cry this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{cryer.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="shock")
    async def shock(self, ctx, member: fluxer.User = None):
        """Send a random shock GIF to a user."""
        shocker = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{shocker.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+shock <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("shock")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{shocker.user.id}>, I couldn't find a shock GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{shocker.user.id}> is shocking you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{shocker.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{shocker.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{shocker.user.id}> I do not have permission to shock this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{shocker.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

    @Cog.command(name="ragebait")
    async def ragebait(self, ctx, member: fluxer.User = None):
        """Send a random ragebait GIF to a user."""
        ragebaiter = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{ragebaiter.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+ragebait <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_gif("ragebait")
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{ragebaiter.user.id}>, I couldn't find a ragebait GIF at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{ragebaiter.user.id}> is ragebaiting you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{ragebaiter.user.id}> via Tenor")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{ragebaiter.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{ragebaiter.user.id}> I do not have permission to ragebait this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{ragebaiter.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}")    

    @Cog.command(name="meme")
    async def meme(self, ctx, member: fluxer.User = None):
        """Send a random meme GIF to a user."""
        memer = await ctx.guild.fetch_member(ctx.author.id)
        try:
            if member is None:
                member_id = self.bot.user.id
            else:
                membercheck=member.strip("<@!>")
                if not membercheck.isdigit():
                    await self.send_temp_message(ctx, f"⚠️ <@!{memer.user.id}> Invalid member! Please make sure the member is correct.\n\n" 
                                                "Example: **+meme <@Username>**")
                    return 
                member_id = int(membercheck) 
   
            target = await ctx.guild.fetch_member(member_id)
            url = await self.get_meme()
            if not url:
                await self.send_temp_message(ctx, f"Sorry <@!{memer.user.id}>, I couldn't find a meme at the moment.")
                return
            
            embed = Embed(
                description=f"<@!{memer.user.id}> is sending a meme to you <@!{member_id}>!",
                color=int("C15E42",16)
            )
            embed.set_image(url=url["url"])
            embed.set_footer(text=f"Requested by <@!{memer.user.id}> via Subreddit")
            await ctx.channel.send(content=f"<@!{member_id}>!", embed=embed)
        
        except fluxer.NotFound:
            await self.send_temp_message(ctx, f"⚠️ <@!{memer.user.id}> The member <@!{member_id}> is not in the server.")
        except fluxer.Forbidden:
            await self.send_temp_message(ctx, f"⚠️ <@!{memer.user.id}> I do not have permission to meme this user.")    
        except fluxer.HTTPException as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{memer.user.id}> A network error occurred: {e}")
        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ An unexpected error occurred: {e}") 

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Fun(bot))