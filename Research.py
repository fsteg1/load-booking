import json
import os
from datetime import datetime

DATA_FILE = "opportunities.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"last_updated": None, "opportunities": []}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def main():
    data = load_data()
    data["last_updated"] = datetime.utcnow().isoformat()
    save_data(data)
    print("Research placeholder executed")

if __name__ == "__main__":
    main()