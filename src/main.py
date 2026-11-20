from os import getenv
from core import Bot
from importlib.util import find_spec

if bool(find_spec('dotenv')): 
    from dotenv import load_dotenv
    load_dotenv()

def main():
    bot = Bot('.')
    bot.run(getenv('DISCORD_BOT_TOKEN', ""))

if __name__ == "__main__":
    main()
