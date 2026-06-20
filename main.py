import threading
from flask import Flask
from bot.main import main

app = Flask(__name__)

@app.route("/")
def health():
    return "LovePing Match is alive"

def run_web():
    app.run(host="0.0.0.0", port=5000)

if __name__ == "__main__":
    t = threading.Thread(target=run_web, daemon=True)
    t.start()
    main()
