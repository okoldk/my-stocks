import os
from dotenv import load_dotenv
from supabase import create_client, Client

# 加载环境变量
load_dotenv()

url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_KEY")

if not url or not key:
    raise ValueError("必须在 .env 文件或环境变量中设置 SUPABASE_URL 和 SUPABASE_KEY")

supabase: Client = create_client(url, key)

def get_db_client():
    return supabase
