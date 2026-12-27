import fluxer
from fluxer import Embed, Permissions, File
from fluxer.cog import Cog
import random
import asyncio
import os
from PIL import Image, ImageEnhance, ImageDraw
from io import BytesIO
from easy_pil import Font, Canvas, Text, Editor, load_image_async
from urllib.parse import quote
import sqlite3

FLAG_ID=1586401789647790081
ASSET_FOLDER = os.path.join(os.path.dirname(__file__), "..", "assets")
FLAG_FOLDER = os.path.join(ASSET_FOLDER, "flags")

#(126, 160, 168, 172)= 160
special_flags = [
    "American-Samoa.png","Armenia.png", "Australia.png", "Azerbaijan.png", "Bahamas.png", "Belarus.png", "Bosnia-and-Herzegovina.png", "Brunei.png", "Canada.png", "Cocos-Islands.png",
    "Croatia.png", "Cuba.png", "Dominica.png", "Eritrea.png", "Ethiophia.png", "East-Timor.png","Fiji.png", "Gibraltar.png", "Guam.png", "Honduras.png",
    "Hungary.png", "Ireland.png", "Isle-of-Man.png", "Jamaica.png", "Jordan.png", "Kazakhstan.png", "Kiribati.png", "Kuwait.png",
    "Latvia.png", "Liberia.png", "Libya.png", "Malaysia.png", "Marshall-Islands.png", "Micronesia.png", "Moldova.png", "Mongolia.png",
    "Montenegro.png", "Nauru.png", "New-Zealand.png", "Nigeria.png", "North-Korea.png", "North-Macedonia.png", "Oman.png", "Palestine.png",
    "Philippines.png", "Qatar.png", "Saint-Lucia.png", "Samoa.png", "Seychelles.png", "Slovenia.png", "Solomon-Islands.png",
    "South-Sudan.png", "Sri-Lanka.png", "Sudan.png", "Tajikistan.png", "Tonga.png", "Tuvalu.png","United-Arab-Emirates.png", "United-Kingdom.png", "United-States-of-America.png",
    "Uzbekistan.png", "Zimbabwe.png"
]
#(176, 181, 183, 188, 192)= 184
special_flags1 = [
    "Bahrain.png", "Bangladesh.png", "Belize.png", "Bulgaria.png", "Burundi.png", "Cape-Verde.png", "Comoros.png", "Costa-Rica.png",
    "El-Salvador.png", "England.png", "Germany.png", "Grenada.png", "Guyana.png", "Haiti.png", "Iran.png", "Kyrgyzstan.png", "Liechtenstein.png", 
    "Lithuania.png", "Luxembourg.png", "Mexico.png", "Nicaragua.png", "Paraguay.png", "Scotland.png", "Trinidad-and-Tobago.png", "Vanuatu.png", 
    "Wales.png"
]
#(196, 198, 200, 204, 205)= 200
special_flags2 = [
    "Argentina.png", "Cambodia.png", "Estonia.png", "Finland.png", "Guatemala.png", "Palau.png", "Poland.png", "Sweden.png", "Togo.png"
]
#(213, 218)= 213
special_flags3 = [
    "Antarctica.png","Algeria.png", "Angola.png", "Antigua-and-Barbuda.png", "Austria.png", "Barbados.png", "Benin.png", "Bhutan.png", "Bolivia.png", 
    "Botswana.png", "Burkina-Faso.png", "Cameroon.png", "Central-African-Republic.png", "Chad.png", "Chile.png", "China.png", "Colombia.png", "Curacao.png", 
    "Cyprus.png", "Czechia.png", "Djibouti.png", "Dominican-Republic.png", "Ecuador.png", "Egypt.png", "Equatorial-Guinea.png", "Eswatini.png", 
    "France.png", "Gambia.png", "Georgia.png", "Ghana.png", "Greece.png", "Greenland.png", "Guinea.png", "Hong-Kong.png", 
    "India.png", "Indonesia.png", "Iraq.png", "Italy.png", "Ivory-Coast.png", "Japan.png", "Kenya.png", "Laos.png", 
    "Lebanon.png", "Lesotho.png", "Macau.png", "Madagascar.png", "Malawi.png", "Maldives.png", "Mali.png", "Malta.png", 
    "Mauritania.png", "Mauritius.png", "Morocco.png", "Mozambique.png", "Myanmar.png", "Namibia.png", "Netherlands.png", "Pakistan.png",
    "Panama.png", "Peru.png", "Portugal.png", "Puerto-Rico.png", "Republic-of-the-Congo.png", "Romania.png", "Russia.png", "Rwanda.png", 
    "Saint-Kitts-and-Nevis.png", "Saudi-Arabia.png", "Senegal.png", "Serbia.png", "Sierra-Leone.png", "Singapore.png", "Slovakia.png", "Somalia.png", 
    "South-Africa.png", "South-Korea.png", "Spain.png", "Suriname.png", "Syria.png", "Taiwan.png", "Tanzania.png", "Thailand.png", 
    "Tuerkiye.png", "Tunisia.png", "Turkmenistan.png", "Uganda.png", "Ukraine.png", "Uruguay.png", "Venezuela.png", "Vietnam.png", 
    "Yemen.png", "Zambia.png"
]
#(224, 229, 230, 233)= 229
special_flags4 = [
    "Albania.png", "Andorra.png", "Brazil.png", "Faroe-Islands.png", "Iceland.png", "Kosovo.png", "Norway.png"
]
#(240, 242, 256)= 248
special_flags5 = [
    "Democratic-Republic-of-Kongo.png", "Denmark.png", "Gabon.png", "Monaco.png", "Papua-New-Guinea.png", "San-Marino.png"
]
#(277, 274)= 275
special_flags6 = [
    "Niger.png", "Belgium.png"
]
#(320)= 320
special_flags7 = [
    "Switzerland.png", "Vatican-City.png"
]
#(390)= 390
special_flags8 = [
    "Nepal.png"
]

alternative_answers={
    "Bosnia and Herzegovina": ["bosnia", "bosnia and herzegovina"],
    "Central African Republic": ["central african republic", "CAR"],
    "Democratic Republic of Kongo": ["democratic republic of congo", "drc", "congo dr", "dr congo"],            
    "Dominican Republic": ["dominican republic"],
    "East Timor": ["timor leste", "east timor"],
    "Eswatini": ["eswatini", "swaziland"],
    "Faroe Islands": ["faroe islands"],
    "Ivory Coast": ["ivory coast", "Cote d'Ivoire"],
    "Myanmar": ["myanmar", "burma"],
    "North Macedonia": ["north macedonia", "macedonia"],
    "Republic of the Congo": ["republic of the congo", "congo"],
    "South Korea": ["south korea", "korea"],
    "Tuerkiye": ["türkiye", "turkey", "tuerkiye"],
    "United Arab Emirates": ["UAE", "united arab emirates"],
    "United Kingdom": ["united kingdom", "uk", "britain", "great britain"],
    "United States of America": ["united states", "usa", "us", "america"]
}

FLAG_SIZES = {}

for flags, height in [
    (special_flags, 320),
    (special_flags1, 368),
    (special_flags2, 400),
    (special_flags3, 426),
    (special_flags4, 458),
    (special_flags5, 496),
    (special_flags6, 550),
    (special_flags7, 640),
    (special_flags8, 780)
]:
    FLAG_SIZES.update({flagsize: height for flagsize in flags})

class FlagGame(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot
        self.current_answer = None
        self.game_active = False
        self.recent_flags = []  # Stores recently used flags
        self.recent_limit = 50
        self.answer_event = asyncio.Event()
        self.winner = None

    async def send_temp_message(self, ctx, content, delay=5):
        reply = await ctx.channel.send(content)
        await asyncio.sleep(delay)
        await reply.delete()

    @Cog.listener()
    async def on_message(self, message):
        if not self.game_active:
            return
        if message.author.bot or message.channel.id != FLAG_ID:
            return
        if message.content.lower().strip() in self.current_answer:
            if not self.answer_event.is_set():
                self.winner = message
                self.answer_event.set()

    def get_random_flag(self):
        """Selects a random flag image from the 'flags' folder."""
        if not os.path.exists(FLAG_FOLDER):
            return None
        # Get all valid flag image files
        flag_files = [f for f in os.listdir(FLAG_FOLDER) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        if not flag_files:
            return None
        # Ensure the selected flag is not in recent_flags
        available_flags = [f for f in flag_files if f not in self.recent_flags]
        if not available_flags:
            # If all flags have been used recently, reset the history (prevents an infinite loop)
            self.recent_flags.clear()
            available_flags = flag_files
        random_flag = random.choice(available_flags)
        # Update recent_flags list
        self.recent_flags.append(random_flag)
        if len(self.recent_flags) > self.recent_limit:
            self.recent_flags.pop(0)  # Remove oldest flag from the list
        return os.path.join(FLAG_FOLDER, random_flag)
            
    async def start_flag_game(self, ctx):
        """Handles the flag game logic (called every round)."""
        flager = await ctx.guild.fetch_member(ctx.author.id)        
        flag_path = self.get_random_flag()
        if not flag_path:
            await self.send_temp_message(ctx, f"⚠️ <@!{flager.user.id}> No flags found in the directory!")
            self.game_active = False
            return
        filename=os.path.basename(flag_path)

        base_country_name = os.path.splitext(filename)[0].lower().replace("-", " ")
        formatted_answers = {key.lower(): [ans.lower() for ans in values] for key, values in alternative_answers.items()}
        self.current_answer = formatted_answers.get(base_country_name, [base_country_name])

        try:
            editor = Editor(flag_path)
            height = FLAG_SIZES.get(filename)
            if height:
                editor.resize((640, height))
            enhancer = ImageEnhance.Sharpness(editor.image)
            editor.image = enhancer.enhance(2.5)
            image_binary = BytesIO()
            editor.image.save(image_binary, format="PNG")
            image_binary.seek(0)
            file = File(fp=image_binary, filename=filename)

        except Exception as e:
            await self.send_temp_message(ctx, f"⚠️ <@!{flager.user.id}> Error loading flag image: {filename}. Error: {str(e)}")
            self.game_active = False
            return
        
        timeout=30
        embed = Embed(
            title="🌍 Guess the Flag!",
            description="Be the first to type the correct country name!",
            color=0x008000
        )
        embed.set_footer(text=f"Action performed by {self.bot.user.display_name} | You got {timeout} seconds", icon_url=self.bot.user.avatar_url)
        embed.set_image(url=f"attachment://{filename}")

        # Send image while buffer is still open
        try:
            timeoutembed = await ctx.send(embed=embed, file=file)
        finally:
            image_binary.close()

        self.answer_event.clear()
        self.winner = None

        newroundtime=10
        try:
            await asyncio.wait_for(self.answer_event.wait(), timeout=timeout)
            winner = self.winner
            correct_name = os.path.splitext(filename)[0].replace("-", " ")

            await winner.reply(f"🎉 **<@!{winner.author.id}> got it right!** The flag belongs to **{correct_name}**. | New round starts in {newroundtime} seconds")
            await asyncio.sleep(newroundtime)
            await self.start_flag_game(ctx)
        except asyncio.TimeoutError:
            correct_name = os.path.splitext(filename)[0].replace("-", " ")
            embed = Embed(
                title=f"⏳ Time's up! The correct answer was\n\n" f" **{correct_name}**.",
                color=0x008000
            )
            embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
            embed.add_field(name="🌍 Start a new flag guessing game", value="Type **+flag** to begin", inline=True)
            await timeoutembed.reply(embed=embed)
            self.game_active = False

    @Cog.command(name="flag")
    async def flag(self, ctx):
        """Starts the flag guessing game."""
        flager = await ctx.guild.fetch_member(ctx.author.id)        
        if ctx.channel.id != FLAG_ID:
            await self.send_temp_message(ctx, f"⚠️ <@!{flager.user.id}> This game can only be played in <#{FLAG_ID}>!")
            return

        if self.game_active:
            await self.send_temp_message(ctx, f"⚠️ <@!{flager.user.id}> A game is already in progress! Please wait for the next round.")
            return

        self.game_active = True  # Prevent multiple games from running
        await self.start_flag_game(ctx)  # Start the game

async def setup(bot):
    await bot.add_cog(FlagGame(bot))
