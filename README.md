# Pokemon Unite Discord Scrim Bot

A Discord bot for organizing Pokemon Unite scrims, managing teams, and coordinating matches.

## Features

- **Team Management**: Register teams, add/remove players, and set captains.
- **Scrim Coordination**: Post scrim requests with specific requirements (games or time).
- **Region Support**: Filter and organize scrims by region.
- **Persistent Storage**: Uses SQLite to keep track of teams and scrims.

## Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/yourusername/PokemonUniteDiscordScrimBot.git
   cd PokemonUniteDiscordScrimBot
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows use: .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   - Copy `.env.example` to `.env`.
   - Fill in your `DISCORD_TOKEN` and `GUILD_ID` in the `.env` file.

5. **Run the bot**:
   ```bash
   python main.py
   ```

## Files in this repository

- `main.py`: Entry point for the bot.
- `bot.py`: Contains the Discord bot logic and UI components.
- `database.py`: Handles SQLite database interactions.
- `requirements.txt`: List of Python dependencies.
- `.env.example`: Template for environment variables.
- `.gitignore`: Specifies files to be ignored by Git.
