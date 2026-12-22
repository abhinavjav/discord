import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

TOKENS_FILE = Path("tokens.txt")
VALID_FILE = Path("valid.txt")
API_URL = "https://discord.com/api/v10/users/@me"
MAX_WORKERS = 10
TIMEOUT = 10  # seconds per request

write_lock = threading.Lock()
counters = {"checked": 0, "valid": 0, "invalid": 0, "ratelimited": 0, "error": 0}


def load_tokens(path: Path) -> list[str]:
    tokens = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tokens.append(line)
    return tokens


def mask(token: str) -> str:
    if len(token) <= 14:
        return token[:4] + "…"
    return f"{token[:10]}…{token[-4:]}"


def check_token(token: str) -> tuple[str, str]:
    """Returns (token, status): 'valid' | 'invalid' | 'ratelimited' | 'error'."""
    auth = token  # raw user tokens pass through; 'Bot '/'Bearer ' prefixes too
    headers = {
        "Authorization": auth,
        "User-Agent": "DiscordBot (https://discord.com, 1.0)",
    }

    # Small jitter so 10 workers don't all hit at t=0 and trip 429s.
    time.sleep(random.uniform(0.0, 0.3))

    for attempt in range(2):
        try:
            r = requests.get(API_URL, headers=headers, timeout=TIMEOUT)
        except requests.RequestException:
            if attempt == 0:
                time.sleep(0.5)
                continue
            return token, "error"

        if r.status_code == 200:
            return token, "valid"
        if r.status_code == 401:
            return token, "invalid"
        if r.status_code == 429:
            retry_after = 1.0
            try:
                retry_after = float(r.json().get("retry_after", 1.0))
            except Exception:
                pass
            if attempt == 0:
                time.sleep(retry_after + 0.5)
                continue
            return token, "ratelimited"
        # 403, 5xx, etc. — not valid, don't retry
        return token, "invalid"

    return token, "error"


def main():
    if not TOKENS_FILE.exists():
        print(f"{TOKENS_FILE} not found — create it and paste one token per line.")
        return

    tokens = load_tokens(TOKENS_FILE)
    total = len(tokens)
    if total == 0:
        print("tokens.txt is empty — nothing to check.")
        return

    print(f"Checking {total} token(s) with {MAX_WORKERS} workers…")
    VALID_FILE.parent.mkdir(parents=True, exist_ok=True)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(check_token, t): t for t in tokens}
        for fut in as_completed(futures):
            token, status = fut.result()
            counters["checked"] += 1

            if status == "valid":
                counters["valid"] += 1
                with write_lock:
                    with VALID_FILE.open("a", encoding="utf-8") as f:
                        f.write(token + "\n")
                print(f"[{counters['checked']}/{total}] VALID   {mask(token)}")
            elif status == "invalid":
                counters["invalid"] += 1
                print(f"[{counters['checked']}/{total}] invalid {mask(token)}")
            elif status == "ratelimited":
                counters["ratelimited"] += 1
                print(f"[{counters['checked']}/{total}] 429 retry exhausted {mask(token)}")
            else:
                counters["error"] += 1
                print(f"[{counters['checked']}/{total}] error   {mask(token)}")

    print(
        f"\nDone. checked={counters['checked']} valid={counters['valid']} "
        f"invalid={counters['invalid']} ratelimited={counters['ratelimited']} "
        f"error={counters['error']}"
    )
    print(f"Valid tokens appended to {VALID_FILE}")


if __name__ == "__main__":
    main()
