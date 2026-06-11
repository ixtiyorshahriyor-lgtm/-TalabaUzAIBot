"""
Convenience script to run the dashboard from project root.
Usage: python run_dashboard.py
"""
import uvicorn
import logging
from config import DASHBOARD_HOST, DASHBOARD_PORT

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] — %(message)s")

if __name__ == "__main__":
    print(f"\n🌐 Dashboard ishga tushmoqda...")
    print(f"🔗 http://{DASHBOARD_HOST}:{DASHBOARD_PORT}/admin?token=YOUR_TOKEN\n")
    uvicorn.run("dashboard.app:app", host=DASHBOARD_HOST, port=DASHBOARD_PORT, reload=False)
