import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

RETRY_CODES = {429, 500, 502, 503, 504}
WAITS = [2, 5, 10, 20]            # seconds between attempts


def main() -> None:
    missing = [k for k in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL") if not os.getenv(k)]
    if missing:
        print(f"Missing in .env: {', '.join(missing)}")
        return

    client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.environ["LLM_BASE_URL"])
    print("Model:", os.environ["LLM_MODEL"])

    for attempt in range(len(WAITS) + 1):
        try:
            resp = client.chat.completions.create(
                model=os.environ["LLM_MODEL"],
                messages=[{"role": "user", "content": "Reply with the single word: OK"}],
            )
            print("Model replied:", resp.choices[0].message.content)
            return
        except Exception as err:
            code = getattr(err, "status_code", None)
            print(f"Attempt {attempt + 1} failed: {code} {str(err)[:250]}")
            if code not in RETRY_CODES or attempt == len(WAITS):
                print("401 = bad key, 404 = wrong model name, 429 = free limit, "
                      "503 = Google is busy (try another model or later).")
                return
            print(f"Retrying in {WAITS[attempt]}s...")
            time.sleep(WAITS[attempt])


if __name__ == "__main__":
    main()