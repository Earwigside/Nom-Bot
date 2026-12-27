from fluxer import File
import fluxer
from fluxer.cog import Cog
import os 
from easy_pil import Font, Editor, load_image_async
from PIL import Image

ADMIN_CHANNEL_ID = 1585436468489236480
WELCOME_CHANNEL_ID = 1580719044217020418
GOODBYE_CHANNEL_ID = 1585435991965966345
RULES_CHANNEL_ID = 1579851053451456538
LAUGHGIF = 1580713202985992198

class Welcomer(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot  
    
    @Cog.listener()
    async def on_member_join(self, member):
        welcome_channel = await self.bot.fetch_channel(WELCOME_CHANNEL_ID)
        user = member["user"]
        member_id = int(user["id"])
        username = user.get("global_name")
        avatar_hash = member.get("avatar") or user.get("avatar")
        avatar_url = (f"https://fluxerusercontent.com/avatars/{member_id}/{avatar_hash}.png" if avatar_hash else
            "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/fluxer.png")
        asset_folder = os.path.join(os.path.dirname(__file__), "..", "assets")
        background_path = os.path.join(asset_folder, "bg", "white-bg.jpg")
        output_path = os.path.join(asset_folder, "join_leave", f"welcome_{member_id}.png")

        width=900
        height=450
        widthavatar=160
        heightavatar=160
        backgrounds = Image.open(background_path)
        backgrounds = backgrounds.resize((width, height))
        background = Editor(backgrounds)

        prof = await load_image_async(avatar_url)
        pfp = Editor(prof).resize((widthavatar, heightavatar)).circle_image()

        avatar_y=65
        avatar_x = (width - widthavatar) // 2
        background.paste(pfp, (avatar_x, avatar_y))

        poppins = Font.poppins(size=40)
        text_width = poppins.getlength(f"Welcome to Lost Unity, {username}")
        text_y=270
        text_x = (width - text_width) // 2
        
        background.text((text_x, text_y), f"Welcome to Lost Unity, {username}", font=poppins, color=(0, 0, 0))
        background.save(output_path)
        filename = f"welcome_{member_id}.png"
        file = File(output_path, filename=filename)
        if welcome_channel:
            await welcome_channel.send(content=f"<@!{member_id}>", file=file)
            os.remove(output_path)

    @Cog.listener()
    async def on_member_remove(self, member: fluxer.User):
        goodbye_channel = await self.bot.fetch_channel(GOODBYE_CHANNEL_ID)
        # Fetch latest user information from Fluxer
        # Get user ID from leave event
        member_id = int(member["user"]["id"])
        user = await self.bot.fetch_user(str(member_id))
        username = user.username
        avatar_hash = user.avatar_hash
        avatar_url = (f"https://fluxerusercontent.com/avatars/{member_id}/{avatar_hash}.png" if avatar_hash else
            "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/fluxer.png")
        asset_folder = os.path.join(os.path.dirname(__file__), "..", "assets")
        background_path = os.path.join(asset_folder, "bg", "red-bg.jpg")
        output_path = os.path.join(asset_folder, "join_leave", f"goodbye_{member_id}.png")

        width=900
        height=450
        widthavatar=160
        heightavatar=160
        backgrounds = Image.open(background_path)
        backgrounds = backgrounds.resize((width, height))
        background = Editor(backgrounds)

        prof = await load_image_async(avatar_url)
        pfp = Editor(prof).resize((widthavatar, heightavatar)).circle_image()

        avatar_y=65
        avatar_x = (width - widthavatar) // 2
        background.paste(pfp, (avatar_x, avatar_y))

        poppins = Font.poppins(size=40)
        text_width = poppins.getlength(f"Goodbye from Lost Unity, {username}")
        text_y=270
        text_x = (width - text_width) // 2
        
        background.text((text_x, text_y), f"Goodbye from Lost Unity, {username}", font=poppins, color=(255, 255, 255))
        background.save(output_path)
        filename = f"goodbye_{member_id}.png"
        file = File(output_path, filename=filename)
        if goodbye_channel:
            await goodbye_channel.send(content=f"<@!{member_id}>", file=file)
            os.remove(output_path)

async def setup(bot):
    """Setup the Moderator cog"""
    await bot.add_cog(Welcomer(bot))