from dotenv import load_dotenv
from groq import Groq
import os

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
models = client.models.list()

print("Available Groq models for your key:\n")
for m in sorted(models.data, key=lambda x: x.id):
    print(" -", m.id)