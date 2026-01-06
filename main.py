from bot import bot
import os
from dotenv import load_dotenv

if __name__ == '__main__':
    # Load environment variables from .env file
    load_dotenv()
    
    # Add your Discord bot token here or set it as an environment variable
    TOKEN = os.getenv('DISCORD_TOKEN')
    
    if TOKEN:
        bot.run(TOKEN)
    else:
        print("Please provide a DISCORD_TOKEN environment variable.")
