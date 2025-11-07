from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from app import app
import os

load_dotenv('environ.env')  # load variables from .env


GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")

oauth = OAuth(app)
oauth.register(
    name="google",
    client_id = GOOGLE_CLIENT_ID,
    client_secret = GOOGLE_CLIENT_SECRET,
    server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},)