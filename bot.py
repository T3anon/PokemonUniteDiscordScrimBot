import discord
from discord import app_commands
from discord.ext import commands
from database import Database
import os
import datetime
import time
from datetime import datetime

# Initialize database
db = Database()

class TeamRegistrationModal(discord.ui.Modal, title='Team Registration'):
    team_name = discord.ui.TextInput(
        label='Team Name',
        placeholder='Enter your team name here...',
        required=True,
        min_length=3,
        max_length=50
    )

    async def on_submit(self, interaction: discord.Interaction):
        # Move to region selection
        await interaction.response.send_message(
            f"Team Name '{self.team_name.value}' set! Now select your region.",
            view=RegionSelectView(self.team_name.value),
            ephemeral=True
        )

class ScrimPostModal(discord.ui.Modal, title='Scrim Post'):
    date = discord.ui.TextInput(
        label='Date (YYYY-MM-DD)',
        placeholder='e.g. 2026-01-01',
        min_length=10,
        max_length=10
    )
    time = discord.ui.TextInput(
        label='Time (HH:MM)',
        placeholder='e.g. 11:30, 22:30 (for 10:30 PM)',
        min_length=5,
        max_length=5
    )
    requirements = discord.ui.TextInput(
        label='Requirements (e.g., 3 games, 2 hours)',
        placeholder='How long or how many games would you like this scrim?',
        style=discord.TextStyle.short
    )

    async def on_submit(self, interaction: discord.Interaction):
        try:
            time_parts = self.time.value.split(':')
            if len(time_parts) != 2:
                raise ValueError

            minutes = int(time_parts[1])

            if minutes % 15 != 0:
                await interaction.response.send_message(
                    "Scrims must be in a 15 min time period (e.g. :00, :15, :30, :45).", ephemeral=True
                )
                return
        except ValueError:
            await interaction.response.send_message(
                "Please enter a valid time format.", ephemeral=True
            )
            return
        await interaction.response.send_message(
            content=f"Great! Now select the regions for the scrim on {self.date.value} at {self.time.value}:",
            view=ScrimRegionSelectView(self.date.value, self.time.value, self.requirements.value),
            ephemeral=True
        )

class ScrimRegionSelectView(discord.ui.View):
    def __init__(self, date, time, requirement):
        super().__init__()
        self.date = date
        self.time = time
        self.requirements = requirement

    @discord.ui.select(
        placeholder="Select Region(s)",
        min_values=1,
        max_values=5,
        options=[
            discord.SelectOption(label="NA", value="NA"),
            discord.SelectOption(label="LAN", value="LAN"),
            discord.SelectOption(label="LAS", value="LAS"),
            discord.SelectOption(label="BR", value="BR"),
            discord.SelectOption(label="EU", value="EU")
        ]
    )
    async def select_region(self, interaction: discord.Interaction, select: discord.ui.Select):
        selected_regions = ", ".join(select.values)

        team = db.get_team_by_captain(interaction.user.id)
        if not team:
            await interaction.response.send_message(
                "Only the team captain/manager can post scrims.", ephemeral=True
            )
            return

        try:
            date_time_str = f"{self.date} {self.time}"
            dt_obj = datetime.strptime(date_time_str, "%Y-%m-%d %H:%M")
            unix_ts = int(time.mktime(dt_obj.timetuple()))
            discord_time = f"<t:{unix_ts}:F>"
        except ValueError:
            await interaction.response.send_message(
                "Invalid date or time.", ephemeral=True
            )
            return

        req_parts = self.requirements.split(" ", 1)
        req_type = req_parts[1] if len(req_parts) > 1 else "games/time"
        req_value = req_parts[0]

        db.add_scrim(
            team['team_name'],
            interaction.user.id,
            selected_regions,
            self.date,
            self.time,
            req_type,
            req_value
        )

        await interaction.response.edit_message(
            content=f"**Scrim Posted**\n"
            f"**Team:** {team['team_name']}\n"
                    f"**Regions:** {selected_regions}\n"
                    f"**Local Time:** {discord_time}\n"
                    f"**Requirement:** {self.requirements}",
            view=None
        )

class RegionSelectView(discord.ui.View):
    def __init__(self, team_name):
        super().__init__(timeout=180)
        self.team_name = team_name

    @discord.ui.select(
        placeholder="Select your region...",
        options=[
            discord.SelectOption(label="NA", value="NA"),
            discord.SelectOption(label="LAN", value="LAN"),
            discord.SelectOption(label="LAS", value="LAS"),
            discord.SelectOption(label="BR", value="BR"),
            discord.SelectOption(label="EU", value="EU")
        ]
    )
    async def select_region(self, interaction: discord.Interaction, select: discord.ui.Select):
        region = select.values[0]
        await interaction.response.edit_message(
            content=f"Region '{region}' selected for '{self.team_name}'. Now select 5-6 players:",
            view=PlayerSelectView(self.team_name, region)
        )

class PlayerSelectView(discord.ui.View):
    def __init__(self, team_name, region):
        super().__init__(timeout=180)
        self.team_name = team_name
        self.region = region

    @discord.ui.select(
        cls=discord.ui.UserSelect,
        placeholder="Select 1-7 players...",
        min_values=1,
        max_values=7
    )
    async def select_players(self, interaction: discord.Interaction, select: discord.ui.UserSelect):
        players = select.values

        if interaction.user not in players:
            return await interaction.response.send_message("Error: You must include yourself in the team players list!",
                ephemeral=True
            )
        for player in players:
            if db.is_player_in_team(player.id):
                return await interaction.response.send_message(
                    f"Error: {player.display_name} is already registered!",
                    ephemeral=True
                )
        # Now ask to pick a captain from these players
        await interaction.response.edit_message(
            content=f"Players selected for '{self.team_name}'. Now designate the team captain:",
            view=CaptainSelectView(self.team_name, self.region, players)
        )

class CaptainSelectView(discord.ui.View):
    def __init__(self, team_name, region, players):
        super().__init__(timeout=180)
        self.team_name = team_name
        self.region = region
        self.players = players
        
        # Add a normal select to pick one of the chosen players as captain
        options = [
            discord.SelectOption(label=p.display_name, value=str(p.id))
            for p in players
        ]
        
        self.add_item(CaptainDropdown(team_name, region, players, options))

class CaptainDropdown(discord.ui.Select):
    def __init__(self, team_name, region, players, options):
        super().__init__(placeholder="Select the captain...", options=options)
        self.team_name = team_name
        self.region = region
        self.players = players

    async def callback(self, interaction: discord.Interaction):
        captain_id = int(self.values[0])
        player_ids = [p.id for p in self.players]
        
        # Store in database
        success = db.add_team(self.team_name, self.region, player_ids, captain_id)
        
        if success:
            await interaction.response.edit_message(
                content=f"Team '{self.team_name}' registered successfully! Captain: <@{captain_id}>",
                view=None
            )
        else:
            await interaction.response.edit_message(
                content=f"Error: Team name '{self.team_name}' is already taken.",
                view=None
            )


def build_scrim_embed(scrims, page=0):
    per_page = 5
    start = page * per_page
    end = start + per_page
    current_page_scrims = scrims[start:end]

    title = "Available Scrims"
    embed = discord.Embed(title=title, color=discord.Color.orange())
    
    if not current_page_scrims:
        embed.description = "No scrims found for this page."
        return embed

    for scrim in current_page_scrims:
        try:
            date_time_str = f"{scrim['scrim_date']} {scrim['scrim_time']}"
            dt_obj = datetime.strptime(date_time_str, "%Y-%m-%d %H:%M")
            unix_ts = int(time.mktime(dt_obj.timetuple()))
            discord_time = f"<t:{unix_ts}:F>"
        except ValueError:
            discord_time = f"{scrim['scrim_date']} {scrim['scrim_time']}"

        embed.add_field(
            name=f"{scrim['team_name']} ({scrim['region']}) - ID: {scrim['id']}",
            value=f"**Time:** {discord_time}\n**Requirement:** {scrim['requirement_value']} {scrim['requirement_type']}",
            inline=False
        )
    
    embed.set_footer(text=f"Page {page + 1} of {(len(scrims) - 1) // per_page + 1}")
    return embed

class PageButton(discord.ui.Button):
    def __init__(self, label, page, style):
        super().__init__(label=label, style=style)
        self.page = page

    async def callback(self, interaction: discord.Interaction):
        # Pass both all_scrims and current_scrims to maintain filtering during pagination
        view = ScrimListView(self.view.all_scrims, page=self.page, current_scrims=self.view.current_scrims, current_date=self.view.current_date)
        embed = build_scrim_embed(self.view.current_scrims, self.page)

        await interaction.response.edit_message(embed=embed, view=view)

class ScrimListView(discord.ui.View):
    def __init__(self, all_scrims, page=0, current_scrims=None, current_date=None):
        super().__init__(timeout=180)
        self.all_scrims = all_scrims
        self.current_scrims = current_scrims if current_scrims is not None else all_scrims
        self.current_date = current_date
        self.page = page
        self.per_page = 5
        
        start = page * self.per_page
        end = start + self.per_page
        current_page_scrim = self.current_scrims[start:end]
        
        for i, scrim in enumerate(current_page_scrim):
            self.add_item(ContactCaptainButton(scrim, i))

        if page > 0:
            self.add_item(PageButton(label="⬅️ Previous", page=page - 1, style=discord.ButtonStyle.secondary))
        if end < len(self.current_scrims):
            self.add_item(PageButton(label="Next ➡️", page=page + 1, style=discord.ButtonStyle.secondary))

        if all_scrims:
            # 1. Team Detail Select
            team_options = []
            seen_teams = set()
            for scrim in self.current_scrims:
                if scrim['team_name'] not in seen_teams:
                    team_options.append(discord.SelectOption(label=scrim['team_name'], value=scrim['team_name']))
                    seen_teams.add(scrim['team_name'])
            
            if team_options:
                self.add_item(TeamDetailSelect(team_options[:25]))

            # 2. Date Filter Select
            date_options = [discord.SelectOption(label="All Dates", value="all")]
            seen_dates = set()
            for scrim in all_scrims:
                if scrim['scrim_date'] not in seen_dates:
                    date_options.append(discord.SelectOption(
                        label=scrim['scrim_date'], 
                        value=scrim['scrim_date'],
                        default=(scrim['scrim_date'] == current_date)
                    ))
                    seen_dates.add(scrim['scrim_date'])
            
            if len(date_options) > 1: # More than just "All Dates"
                self.add_item(DateFilterSelect(date_options[:25]))

class DateFilterSelect(discord.ui.Select):
    def __init__(self, options):
        super().__init__(placeholder="Filter by date...", options=options)

    async def callback(self, interaction: discord.Interaction):
        selected_date = self.values[0]
        all_scrims = self.view.all_scrims
        
        if selected_date == "all":
            filtered_scrims = all_scrims
            title = "All Available Scrims"
            current_date = None
        else:
            filtered_scrims = [s for s in all_scrims if s["scrim_date"] == selected_date]
            title = f"Available Scrims - {selected_date}"
            current_date = selected_date

        embed = discord.Embed(title=title, color=discord.Color.orange())
        for scrim in filtered_scrims:
            try:
                date_time_str = f"{scrim['scrim_date']} {scrim['scrim_time']}"
                dt_obj = datetime.strptime(date_time_str, "%Y-%m-%d %H:%M")
                unix_ts = int(time.mktime(dt_obj.timetuple()))
                discord_time = f"<t:{unix_ts}:F>"
            except ValueError:
                discord_time = f"{scrim['scrim_date']} {scrim['scrim_time']}"

            embed.add_field(
                name=f"{scrim['team_name']} ({scrim['region']}) - ID: {scrim['id']}",
                value=f"**Time:** {discord_time}\n**Requirement:** {scrim['requirement_value']} {scrim['requirement_type']}",
                inline=False
            )

        # Update the view with the new filtered scrims so the team select matches
        new_view = ScrimListView(all_scrims, page=0, current_scrims=filtered_scrims, current_date=current_date)
        embed = build_scrim_embed(filtered_scrims, page=0)
        await interaction.response.edit_message(embed=embed, view=new_view)

class TeamDetailSelect(discord.ui.Select):
    def __init__(self, options):
        super().__init__(placeholder="Select a team to view details...", options=options)

    async def callback(self, interaction: discord.Interaction):
        team_name = self.values[0]
        team = db.get_team_by_name(team_name)
        
        if not team:
            await interaction.response.send_message(f"Team '{team_name}' not found.", ephemeral=True)
            return

        players_mentions = ", ".join([f"<@{p_id}>" for p_id in team['players']])
        embed = discord.Embed(title=f"Team: {team['team_name']}", color=discord.Color.green())
        embed.add_field(name="Region", value=team['region'], inline=True)
        embed.add_field(name="Captain", value=f"<@{team['captain_id']}>", inline=True)
        embed.add_field(name="Players", value=players_mentions, inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
class ContactCaptainButton(discord.ui.Button):
    def __init__(self, scrim, label_index):
        super().__init__(
            label=f"Contact {scrim['team_name']}",
            style=discord.ButtonStyle.primary,
            custom_id=f"contact_{scrim['id']}_{label_index}"
        )
        self.scrim = scrim
        
    async def callback(self, interaction: discord.Interaction):
        captain_id = self.scrim['captain_id']
        try:
            captain = await interaction.client.fetch_user(captain_id)

            await captain.send(
                f"**{interaction.user.name}** is interested in your scrim "
                f"for **{self.scrim['team_name']}** on {self.scrim['scrim_date']}!"
            )
            
            await interaction.response.send_message(
                f"DM sent to the captain/manager of {self.scrim['team_name']}!", ephemeral=True
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                f"Could not dm the captain/manager of {self.scrim['team_name']} their dms might be closed.", ephemeral=True
            )

class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True # Needed to find/message members
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # Sync slash commands
        try:
            # If you want instant sync for testing, you can specify a guild ID in .env
            guild_id = os.getenv('GUILD_ID')
            if guild_id:
                guild = discord.Object(id=int(guild_id))
                self.tree.copy_global_to(guild=guild)
                synced = await self.tree.sync(guild=guild)
                print(f"Synced {len(synced)} commands to guild {guild_id}")
            else:
                synced = await self.tree.sync()
                print(f"Synced {len(synced)} global slash commands for {self.user}")
            
            for command in synced:
                print(f"  - {command.name}")
        except Exception as e:
            print(f"Error syncing commands: {e}")

bot = MyBot()

@bot.tree.command(name="register_team", description="Register a new team for the scrim")
async def register_team(interaction: discord.Interaction):
    await interaction.response.send_modal(TeamRegistrationModal())

@bot.tree.command(name="list_teams", description="List all registered teams")
async def list_teams(interaction: discord.Interaction):
    teams = db.get_all_teams()
    if not teams:
        await interaction.response.send_message("No teams registered yet.", ephemeral=True)
        return

    embed = discord.Embed(title="Registered Teams", color=discord.Color.blue())
    for team in teams:
        # players are now stored as IDs
        players_mentions = ", ".join([f"<@{p_id}>" for p_id in team['players']])
        # Using Bold and Field Name for visibility, as headers don't work in embed values
        embed.add_field(
            name=f"{team['team_name']} ({team['region']})",
            value=f"**Players:** {players_mentions}\n**Captain:** <@{team['captain_id']}>\n",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="delete_team", description="Delete a team (only the captain can do this)")
@app_commands.describe(team_name="The name of the team to delete")
async def delete_team(interaction: discord.Interaction, team_name: str):
    success, message = db.delete_team(team_name, interaction.user.id)
    await interaction.response.send_message(message, ephemeral=True)

@bot.tree.command(name="join_team", description="Join a team")
@app_commands.describe(team_name="The name of the team to join")
async def join_team(interaction: discord.Interaction, team_name: str):
    if db.is_player_in_team(interaction.user.id):
        await interaction.response.send_message("You are already in a team!", ephemeral=True)
        return
    success, message = db.update_team_members(team_name, interaction.user.id, action="join")
    await interaction.response.send_message(message, ephemeral=True)

@bot.tree.command(name="leave_team", description="Leave your current team")
@app_commands.describe(team_name="The name of the team to leave")
async def leave_team(interaction: discord.Interaction, team_name: str):
    success, message = db.update_team_members(team_name, interaction.user.id, action="leave")
    await interaction.response.send_message(message, ephemeral=True)

@bot.tree.command(name="post_scrim", description="Post a scrim offer")
async def post_scrim(interaction: discord.Interaction):
    team = db.get_team_by_captain(interaction.user.id)
    if not team:
        await interaction.response.send_message(
            "Only the team captain/manager can post scrims. Please register your team first.", 
            ephemeral=True
        )
        return

    await interaction.response.send_modal(ScrimPostModal())

@bot.tree.command(name="list_scrims", description="List all active scrim offers")
async def list_scrims(interaction: discord.Interaction):
    scrims = db.get_all_scrims()

    if not scrims:
        await interaction.response.send_message("No scrims posted yet.", ephemeral=True)
        return

    embed = build_scrim_embed(scrims, page=0)
    view = ScrimListView(scrims, page=0)
    await interaction.response.send_message(embed=embed, view=view)

@bot.tree.command(name="delete_scrim", description="Delete a scrim")
@app_commands.describe(scrim_id="The ID of the scrim")
async def delete_scrim(interaction: discord.Interaction, scrim_id: int):
    success, message = db.delete_scrim(scrim_id, interaction.user.id)
    await interaction.response.send_message(message, ephemeral=True)

@bot.command()
@commands.is_owner()
async def sync(ctx, scope: str = None):
    """Owner only command to sync slash commands manually. 
    Use '!sync' for global, '!sync guild' for current guild, or '!sync clear' to remove global."""
    try:
        if scope == "guild":
            bot.tree.copy_global_to(guild=ctx.guild)
            synced = await bot.tree.sync(guild=ctx.guild)
            await ctx.send(f"Synced {len(synced)} commands to this guild.")
        elif scope == "clear":
            bot.tree.clear_commands(guild=None)
            await bot.tree.sync()
            await ctx.send("Cleared all global commands.")
        else:
            synced = await bot.tree.sync()
            await ctx.send(f"Successfully synced {len(synced)} global commands.")
    except Exception as e:
        await ctx.send(f"Failed to sync: {e}")

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user} (ID: {bot.user.id})')
    print('------')

if __name__ == "__main__":
    # In a real app, use an environment variable for the token
    # TOKEN = os.getenv('DISCORD_TOKEN')
    # bot.run(TOKEN)
    print("Bot layout is ready. Add your token to run it.")
