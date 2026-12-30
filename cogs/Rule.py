import fluxer
from fluxer.cog import Cog
import sqlite3

RULE_CHANNEL_ID = 1579851053451456538
ROLE_ID = 1580652804811264001
EMOJI = ":check_mark_button:"
RULESGIF= 1580680229393793024
DB_FILE_PATH = "database/nom.db"

def initialize_db():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Rule_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def save_rules_message_id(message_id):
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Rule_logs (message_id)
        VALUES (?)
    ''', (message_id,))
    conn.commit()
    conn.close()

def get_rules_message_id():
    conn = sqlite3.connect(DB_FILE_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT message_id FROM Rule_logs ORDER BY id DESC LIMIT 1")
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

class Automatik(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.rules_initialized = False
        initialize_db()

    @Cog.listener()
    async def on_ready(self):
        if self.rules_initialized:
            return
        try:
            rule_channel = await self.bot.fetch_channel(RULE_CHANNEL_ID)
            if rule_channel is None:
                print("Error: Rules channel not found.")
                return

            existing_message_id = get_rules_message_id()
            if existing_message_id:
                try:
                    message = await rule_channel.fetch_message(existing_message_id)
                    print(f"Found existing rules message: {existing_message_id}")
                    message_content = self.create_rules_message()
                    await message.edit(content=message_content, embeds=None)
                    print("Rules message successfully updated.")
                except fluxer.NotFound:
                    print("Rules message was deleted. Creating a new one.")
                    await self.send_rule_message(rule_channel)
            else:
                print("No saved rules message found. Creating a new one.")
                await self.send_rule_message(rule_channel)

            self.rules_initialized = True
        
        except Exception as e:
            print(f"Error initializing rules cog: {e}")

    def create_rules_message(self):
        rules = [
            (
                "# **1. Respect Everyone**\n"
                "Treat all members with kindness and respect, regardless of their background, opinions, or beliefs. "
                "Discrimination, bullying, harassment, hate speech, and personal attacks of any kind will not be tolerated."
            ),
            (
                "# **2. Keep It Friendly and Appropriate**\n"
                "Help maintain a positive and welcoming environment. Avoid toxic behavior, unnecessary arguments, excessive profanity, and offensive language. "
                "If you disagree with someone, do so respectfully. Keep conversations appropriate and family-friendly."
            ),         
            (
                "# **3. No Spamming**\n"
                "Avoid spamming messages, emotes, or excessive use of caps lock. It can be disruptive to the flow of conversations and annoy other members."
            ),
            (
                "# **4. Use Appropriate Channels**\n"
                "Always post in the relevant channels. For example, share media in the designated channels, and keep discussions on-topic."
            ),
            (
                "# **5. No Personal Attacks**\n"
                "Criticizing someone's character or making personal attacks, whether in direct messages or in public channels, is unacceptable."
            ),
            (
                "# **6. Respect Privacy**\n"
                "Do not share anyone's personal information (such as their real name, address, or private conversations) without their consent."
            ),
            (
                "# **7. No Advertising or Self-Promotion**\n"
                "Refrain from unsolicited advertisements, spam links, or self-promotion unless it's in a designated channel or with explicit permission from server staff."
            ),
            (
                "# **8. No Unwanted DMs**\n"
                "Do not harass, spam, threaten, or repeatedly contact members who have made it clear they don't wish to communicate with you."
            ),
            (
                "# **9. No Scams or Malicious Links**\n"
                "Do not even try to share phishing links, malicious downloads, suspicious files, or attempt to scam other members. Fraudulent activity is strictly prohibited."
            ),      
            (
                "# **10. No Impersonating**\n"
                "Do not impersonate other members, moderators, administrators, public figures, or server staff. It is strictly prohibited"
            ),                  
            (
                "# **11. No NSFW Content**\n"
                "This server is intended for a Safe for Work (SFW) environment. Any explicit, inappropriate, or sexually suggestive content is strictly prohibited."
            ),            
            (
                "# **12. Follow the Mods Instructions**\n"
                "Moderators are here to help maintain the server's safety and atmosphere. Always follow their instructions. "
                "Do not make drama and argue about moderation decisions or provoke conflicts. If you disagree with a moderation action, contact the staff privately."
            ),            
            (
                "# **13. Terms of Service**\n"
                "Follow Fluxer's Terms of Service and Community Guidelines. Respect privacy, avoid illegal activity, and do not promote harmful content."
            ),            
            (
                "# **14. Rule Enforcement**\n"
                "Failure to follow these rules may result in warnings, message deletion, temporary mutes, kicks, or permanent bans depending on the severity and frequency of the violation. "
                "Server staff reserve the right to take appropriate action when necessary to maintain a safe and welcoming environment."
            ),
            (
                "# **Additional Information**\n"
                "The rules may be updated and improved over time. Existing rules may be changed, removed, or replaced, and new rules may be added. Any changes to the rules will be announced accordingly."
            )
        ]

        message = (
            f"# Our Server Rules <a:angergif:{RULESGIF}>\n"
            "## There are some rules that you need to follow.\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            +"\n━━━━━━━━━━━━━━━━━━━━\n".join(rules)
            +"\n━━━━━━━━━━━━━━━━━━━━\n"
            "### **Did you read the rules?**\n\n"
            "- If you read and understood the rules, react with the emoji below.\n"
            "- By reacting to the emoji, you indicate that you accept the rules.\n"
            "- Once accepted, your role will not be removed."
        )
        return message

    async def send_rule_message(self, rule_channel):
        message_content = self.create_rules_message()
        message = await rule_channel.send(message_content)
        save_rules_message_id(message.id)
        print(f"Rules message saved with ID: {message.id}")
        # Add reaction
        await message.add_reaction(EMOJI)
        print("Rules reaction successfully added.")

    @Cog.listener()
    async def on_raw_reaction_add(self, reaction):
        try:
            # Ignore bot reactions
            if str(reaction.user_id) == str(self.bot.user.id):
                return
            # Check channel
            if int(reaction.channel_id) != int(RULE_CHANNEL_ID):
                return
            # Check emoji
            if str(reaction.emoji) != EMOJI:
                return
            # Check message ID
            rules_message_id = get_rules_message_id()

            if not rules_message_id:
                print("STOP: No saved rules message ID.")
                return

            if str(reaction.message_id) != str(rules_message_id):
                print("STOP: Reaction is on the wrong message.")
                return

            # Get guild
            guild = await self.bot.fetch_guild(reaction.guild_id)
            member = await guild.fetch_member(reaction.user_id)
            roles = await guild.fetch_roles()
            role = next((r for r in roles if str(r.id) == str(ROLE_ID)), None)

            if role is None:
                return            
            if member is None:
                return
            if member.has_role(ROLE_ID):
                return
            await member.add_role(int(role.id))

        except Exception as e:
            print(f"ERROR TYPE: {e}")

async def setup(bot):
    await bot.add_cog(Automatik(bot))
