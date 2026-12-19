import os, time, json, base64
from pathlib import Path
import httpx
from pydantic import BaseModel, Field


def local_endpoint():
    return os.getenv("AI_ENDPOINT") == "http://127.0.0.1:11434/v1/chat/completions"


def enabled(vision=False):
    if local_endpoint():
        return bool(os.getenv("VISION_MODEL" if vision else "AI_MODEL"))
    return all(
        os.getenv(k)
        for k in ["AI_ENDPOINT", "AI_KEY", "VISION_MODEL" if vision else "AI_MODEL"]
    ) and os.environ["AI_ENDPOINT"].startswith("https://")


def call(schema, prompt, text, image=None):
    if not enabled(image is not None):
        return None
    content = [{"type": "text", "text": text}]
    if image is not None:
        content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": "data:image/jpeg;base64," + base64.b64encode(image).decode()
                },
            }
        )
    system = (
        (Path(__file__).parent / "prompts" / prompt).read_text()
        + " Return JSON only. "
        + json.dumps(schema.model_json_schema())
    )
    for attempt in range(1 if local_endpoint() else 3):
        try:
            res = httpx.post(
                os.environ["AI_ENDPOINT"],
                headers={}
                if local_endpoint()
                else {"Authorization": "Bearer " + os.environ["AI_KEY"]},
                json={
                    "model": os.environ[
                        "VISION_MODEL" if image is not None else "AI_MODEL"
                    ],
                    "messages": [
                        {"role": "system", "content": system},
                        {
                            "role": "user",
                            "content": content if image is not None else text,
                        },
                    ],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "plan",
                            "schema": schema.model_json_schema(),
                        },
                    }
                    if local_endpoint()
                    else {"type": "json_object"},
                    **(
                        {"temperature": 0, "max_tokens": 128}
                        if local_endpoint()
                        else {}
                    ),
                },
                timeout=90 if local_endpoint() else 8,
            )
            if res.status_code == 429 or res.status_code >= 500:
                time.sleep(min(3, float(res.headers.get("retry-after", 2**attempt))))
                continue
            res.raise_for_status()
            return schema.model_validate_json(
                res.json()["choices"][0]["message"]["content"]
            )
        except (ValueError, TypeError, KeyError, IndexError, httpx.HTTPError):
            time.sleep(0.2)
    return None


class Caption(BaseModel):
    frame_id: str
    visible_objects: list[str]
    attributes: list[str]
    positions: list[str]
    activity: str = Field(max_length=500)
    uncertainty: str
