
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit
import json
import os

BASE_DIR = Path(__file__).resolve().parent

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")

if not BOT_TOKEN or not CHAT_ID:
    try:
        from config import BOT_TOKEN as LOCAL_TOKEN, CHAT_ID as LOCAL_CHAT_ID
        BOT_TOKEN = BOT_TOKEN or LOCAL_TOKEN
        CHAT_ID = CHAT_ID or LOCAL_CHAT_ID
    except ImportError:
        pass


ROBOTS_TXT = """User-agent: *
Allow: /

Sitemap: https://webstudio-uquz.onrender.com/sitemap.xml
"""


class WebStudioServer(BaseHTTPRequestHandler):

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        # Проверка доступности сайта для Cron-job.org
        if path == "/ping":
            content = b"OK"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        # Robots.txt формируется прямо сервером
        if path == "/robots.txt":
            content = ROBOTS_TXT.encode("utf-8")

            self.send_response(200)
            self.send_header(
                "Content-Type",
                "text/plain; charset=utf-8"
            )
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        pages = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/cafe.html": ("cafe.html", "text/html; charset=utf-8"),
            "/restaurant.html": ("restaurant.html", "text/html; charset=utf-8"),
            "/salon.html": ("salon.html", "text/html; charset=utf-8"),
            "/sto.html": ("sto.html", "text/html; charset=utf-8"),
            "/sitemap.xml": ("sitemap.xml", "application/xml; charset=utf-8")
        }

        if path not in pages:
            self.send_error(404)
            return

        filename, content_type = pages[path]
        file_path = BASE_DIR / filename

        if not file_path.is_file():
            self.send_error(404)
            return

        content = file_path.read_bytes()

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        if urlsplit(self.path).path != "/api/order":
            self.send_json(404, {"error": "Not found"})
            return

        try:
            if not BOT_TOKEN or not CHAT_ID:
                raise RuntimeError("Telegram settings are missing")

            length = int(self.headers.get("Content-Length", 0))

            if length <= 0 or length > 10000:
                self.send_json(400, {"error": "Invalid request"})
                return

            data = json.loads(self.rfile.read(length))

            if not isinstance(data, dict):
                self.send_json(400, {"error": "Invalid request"})
                return

            name = str(data.get("name", "")).strip()[:80]
            contact = str(data.get("contact", "")).strip()[:100]
            service = str(data.get("service", "")).strip()[:100]
            message = str(data.get("message", "")).strip()[:1500]

            if not name or not contact or not service:
                self.send_json(400, {"error": "Fill required fields"})
                return

            telegram_message = (
                "🔔 НОВАЯ ЗАЯВКА — WEBSTUDIO\n\n"
                f"👤 Имя: {name}\n"
                f"📱 Контакт: {contact}\n"
                f"🌐 Тип сайта: {service}\n"
                f"💬 Описание: {message or 'Не указано'}"
            )

            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

            payload = urlencode({
                "chat_id": CHAT_ID,
                "text": telegram_message
            }).encode("utf-8")

            request = Request(url, data=payload, method="POST")

            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))

            if not result.get("ok"):
                raise RuntimeError("Telegram rejected the message")

            self.send_json(200, {
                "success": True,
                "message": "Заявка отправлена!"
            })

        except Exception as error:
            print("Ошибка обработки заявки:", error)
            self.send_json(500, {
                "error": "Не удалось отправить заявку. Попробуйте позже."
            })


port = int(os.environ.get("PORT", 8000))

print("WebStudio запущен на порту", port)

server = ThreadingHTTPServer(("0.0.0.0", port), WebStudioServer)
server.serve_forever()
