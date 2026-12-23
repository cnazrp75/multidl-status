import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

TEHRAN = timezone(timedelta(hours=3, minutes=30))
STATE_FILE = "state.json"
TRIES = 3
PAUSE = 20

SERVERS = {
    "main": "سرور اصلی (دانلود، 82.115.17.99 فرانکفورت)",
    "files": "سرور فایل (باکت ParsPack تهران)",
}

BUCKET_REASONS = {
    "QuotaExceeded": "فضای باکت پر شده است",
    "BandwidthLimitExceeded": "ترافیک باکت تمام شده است",
    "InvalidAccessKeyId": "کلید دسترسی رد شد (حساب ParsPack غیرفعال یا کلید عوض شده)",
    "SignatureDoesNotMatch": "کلید دسترسی رد شد (کلید مخفی عوض شده)",
    "AccessDenied": "دسترسی به باکت رد شد",
}


def check_main() -> str | None:
    try:
        with urllib.request.urlopen(os.environ["MAIN_URL"], timeout=15) as response:
            return None if response.status == 200 else f"کد {response.status}"
    except urllib.error.HTTPError as e:
        return f"کد {e.code} (سرویس ربات مشکل دارد)"
    except Exception:
        return "جواب نمی‌دهد"


def check_files() -> str | None:
    import boto3
    from botocore.config import Config
    from botocore.exceptions import ClientError

    client = boto3.client(
        "s3",
        endpoint_url=os.environ["BUCKET_ENDPOINT"],
        aws_access_key_id=os.environ["BUCKET_KEY"],
        aws_secret_access_key=os.environ["BUCKET_SECRET"],
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}, connect_timeout=15, read_timeout=30, retries={"max_attempts": 1}),
    )
    bucket = os.environ["BUCKET_NAME"]
    key = "monitor/probe.txt"
    try:
        client.put_object(Bucket=bucket, Key=key, Body=b"ok")
        client.delete_object(Bucket=bucket, Key=key)
        return None
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "")
        return BUCKET_REASONS.get(code, f"خطای {code}")
    except Exception:
        return "جواب نمی‌دهد"


CHECKS = {"main": check_main, "files": check_files}


def probe(name: str) -> str | None:
    reason = None
    for attempt in range(TRIES):
        reason = CHECKS[name]()
        if reason is None:
            return None
        if attempt < TRIES - 1:
            time.sleep(PAUSE)
    return reason


def send(text: str) -> None:
    token = os.environ["ALERT_BOT_TOKEN"]
    for chat in os.environ["ALERT_CHAT_IDS"].split(","):
        data = urllib.parse.urlencode({"chat_id": chat.strip(), "text": text}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20)
        except Exception as e:
            print(f"telegram send failed: {type(e).__name__}")


def clock(ts: float) -> str:
    return datetime.fromtimestamp(ts, TEHRAN).strftime("%H:%M")


def duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} دقیقه"
    return f"{minutes // 60} ساعت و {minutes % 60} دقیقه"


def main() -> int:
    state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    now = time.time()
    failed = False
    for name, label in SERVERS.items():
        previous = state.get(name, {"down_since": None})
        reason = probe(name)
        if reason is None:
            if previous["down_since"]:
                send(f"🟢 {label} دوباره در دسترس است.\nقطعی از {clock(previous['down_since'])} تا {clock(now)} به وقت تهران ({duration(now - previous['down_since'])}).")
            state[name] = {"down_since": None}
            print(f"{name}: ok")
        else:
            failed = True
            if not previous["down_since"]:
                send(f"🔴 {label} از دسترس خارج شد ({clock(now)} تهران).\nعلت: {reason}")
                state[name] = {"down_since": now, "reason": reason}
            print(f"{name}: down ({reason})")
    json.dump(state, open(STATE_FILE, "w"), ensure_ascii=False, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
