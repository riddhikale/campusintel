import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def main() -> None:
    missing = [k for k in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL") if not os.getenv(k)]
    if missing:
        print(f"Missing in .env: {', '.join(missing)}")
        return

    client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.environ["LLM_BASE_URL"])
    try:
        resp = client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "user", "content": "Reply with the single word: OK"}],
        )
    except Exception as err:                       # show a short, readable reason
        print(f"Call failed: {type(err).__name__}: {str(err)[:300]}")
        print("401 = bad key, 404 = wrong model name, 429 = free limit reached.")
        return
    print("Model replied:", resp.choices[0].message.content)


if __name__ == "__main__":
    main()