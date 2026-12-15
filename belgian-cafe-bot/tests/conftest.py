import os
import sys
from pathlib import Path

# Testlər həqiqi sirlərdən asılı olmasın deyə saxta dəyərlər (import-dan ƏVVƏL)
os.environ["SUPABASE_URL"] = "http://localhost"
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "test"
os.environ["OPENAI_API_KEY"] = "test"
os.environ["BUSINESS_ID"] = "biz-1"
os.environ["ADMIN_BOT_TOKEN"] = "admin-token"
os.environ["ADMIN_TELEGRAM_IDS"] = "111"
os.environ["ADMIN_API_KEY"] = "secret-key"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
