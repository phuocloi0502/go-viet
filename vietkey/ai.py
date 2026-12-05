"""Small OpenAI Responses API client used only for batched word learning."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from vietkey.learning import LearnedWords, normalize_word
from vietkey.settings import config_path


MODEL = "gpt-6-luna"
API_URL = "https://api.openai.com/v1/responses"
MAX_RESPONSE_BYTES = 2_000_000
INPUT_PRICE_PER_MILLION = 0.10
CACHED_INPUT_PRICE_PER_MILLION = 0.01
OUTPUT_PRICE_PER_MILLION = 0.50
USD_TO_VND_RATE = 26_280
USD_TO_VND_RATE_DATE = "04/12/2026"


def format_vnd(amount_usd: float) -> str:
    amount_vnd = int(round(max(0.0, amount_usd) * USD_TO_VND_RATE))
    return f"{amount_vnd:,}".replace(",", ".") + " ₫"

_PAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "previous": {"type": "string"},
                    "following": {"type": "string"},
                    "score": {"type": "number"},
                },
                "required": ["previous", "following", "score"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def credential_path() -> Path:
    return config_path().parent / ".env"


def load_api_key() -> str | None:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if key:
        return key
    path = credential_path()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        if name.strip() == "OPENAI_API_KEY":
            value = value.strip().strip("\"'")
            return value or None
    return None


def save_api_key(key: str) -> Path:
    key = key.strip()
    if not key or "\n" in key or "\r" in key:
        raise ValueError("API key is empty or malformed")
    path = credential_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:
        pass
    temporary = path.with_suffix(".env.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(f"OPENAI_API_KEY={key}\n")
    os.replace(temporary, path)
    path.chmod(0o600)
    return path


def _output_text(payload: dict[str, object]) -> str:
    pieces: list[str] = []
    for item in payload.get("output", []):  # type: ignore[union-attr]
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if isinstance(content, dict) and content.get("type") == "output_text":
                text = content.get("text")
                if isinstance(text, str):
                    pieces.append(text)
    return "".join(pieces)


def _request_pairs(
    instructions: str,
    data: object,
    *,
    purpose: str,
    timeout: int = 90,
) -> list[dict[str, object]]:
    key = load_api_key()
    if not key:
        raise RuntimeError(
            f"Chưa có API key. Chạy `goviet-ai configure` (lưu tại {credential_path()})."
        )
    body = {
        "model": MODEL,
        "reasoning": {"effort": "none"},
        "store": False,
        "max_output_tokens": 24000,
        "input": [
            {"role": "developer", "content": [{"type": "input_text", "text": instructions}]},
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                    }
                ],
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "vietnamese_word_pairs",
                "strict": True,
                "schema": _PAIR_SCHEMA,
            }
        },
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        detail = error.read(2048).decode("utf-8", "replace")
        raise RuntimeError(f"OpenAI API trả lỗi HTTP {error.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"Không kết nối được OpenAI API: {error}") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Phản hồi API vượt quá giới hạn an toàn.")
    try:
        response_payload = json.loads(raw)
        usage = response_payload.get("usage", {})
        if isinstance(usage, dict):
            input_tokens = max(0, int(usage.get("input_tokens", 0) or 0))
            input_details = usage.get("input_tokens_details", {})
            cached_tokens = 0
            if isinstance(input_details, dict):
                cached_tokens = max(0, int(input_details.get("cached_tokens", 0) or 0))
            cached_tokens = min(input_tokens, cached_tokens)
            output_tokens = max(0, int(usage.get("output_tokens", 0) or 0))
            estimated_cost = (
                (input_tokens - cached_tokens) * INPUT_PRICE_PER_MILLION
                + cached_tokens * CACHED_INPUT_PRICE_PER_MILLION
                + output_tokens * OUTPUT_PRICE_PER_MILLION
            ) / 1_000_000
            LearnedWords().record_api_usage(
                purpose=purpose,
                model=MODEL,
                input_tokens=input_tokens,
                cached_input_tokens=cached_tokens,
                output_tokens=output_tokens,
                estimated_cost_usd=estimated_cost,
            )
        output = _output_text(response_payload)
        parsed = json.loads(output)
    except (json.JSONDecodeError, TypeError, KeyError) as error:
        raise RuntimeError("OpenAI API không trả về dữ liệu JSON hợp lệ.") from error
    if response_payload.get("status") != "completed":
        raise RuntimeError("OpenAI API chưa hoàn tất phản hồi.")
    items = parsed.get("items") if isinstance(parsed, dict) else None
    if not isinstance(items, list):
        raise RuntimeError("Phản hồi API thiếu danh sách cặp từ.")
    return _validate_items(items)


def _validate_items(items: list[object]) -> list[dict[str, object]]:
    validated: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        previous = normalize_word(str(item.get("previous", "")))
        following = normalize_word(str(item.get("following", "")))
        if (
            not previous
            or not following
            or not previous.isalpha()
            or not following.isalpha()
            or previous == following
            or len(previous) > 40
            or len(following) > 40
        ):
            continue
        try:
            score = max(0.0, min(1.0, float(item.get("score", 0.5))))
        except (TypeError, ValueError):
            continue
        pair = (previous, following)
        if pair in seen:
            continue
        seen.add(pair)
        validated.append(
            {"previous": previous, "following": following, "score": score}
        )
    return validated


def generate_seed(count: int = 1000, *, batch_size: int = 100) -> int:
    if count < 1 or count > 5000:
        raise ValueError("Số cặp phải nằm trong khoảng 1–5000.")
    store = LearnedWords()
    attempts_without_progress = 0
    total_calls = 0
    max_calls = max(20, (count + batch_size - 1) // batch_size * 5)
    while store.seed_count() < count:
        total_calls += 1
        if total_calls > max_calls:
            raise RuntimeError(
                f"Tạo được {store.seed_count()} / {count} cặp sau {max_calls} lần gọi."
            )
        current_batch = min(batch_size, count - store.seed_count())
        before = store.seed_count()
        instructions = (
            "Tạo danh sách gợi ý từ tiếp theo bằng tiếng Việt tự nhiên, phổ thông. "
            "Mỗi mục là cặp hai từ: previous là từ người dùng vừa gõ, following là "
            "một từ kế tiếp thường đi cùng. Chỉ dùng từ/cụm đúng chính tả; ưu tiên "
            "các kết hợp có thật như 'phát'→'triển', 'thông'→'tin'. Không tạo tên "
            "riêng, từ lỗi, cặp gượng ép hoặc mục trùng. Phân bố nhiều chủ đề và "
            "từ loại. Trả đúng số mục được yêu cầu. score từ 0 đến 1 biểu thị độ "
            "phổ biến, không phải độ chắc chắn tuyệt đối."
        )
        items = _request_pairs(
            instructions,
            {
                "number_of_distinct_pairs": current_batch,
                "avoid_these_pairs": store.suggestion_pairs("seed"),
            },
            purpose="seed",
        )
        if not items:
            raise RuntimeError("AI không tạo được cặp gợi ý; chưa lưu kho khởi đầu.")
        store.learn_suggestions(items[:current_batch], source="seed")
        if store.seed_count() == before:
            attempts_without_progress += 1
            if attempts_without_progress >= 3:
                raise RuntimeError(
                    f"Chỉ tạo được {store.seed_count()} cặp duy nhất; hãy thử lại sau."
                )
        else:
            attempts_without_progress = 0
    return store.seed_count()


def refine_profile(pairs: list[dict[str, object]]) -> int:
    if not pairs:
        return 0
    instructions = (
        "Bạn đang lọc dữ liệu học gợi ý tiếng Việt của một người dùng. Dữ liệu là "
        "các cặp từ họ đã xác nhận, có số lần xuất hiện và số lần họ nhận gợi ý. "
        "Loại cặp sai chính tả, vô nghĩa, có vẻ là lỗi gõ một lần. Giữ các kết hợp "
        "tự nhiên và cá nhân có bằng chứng lặp lại hoặc đã được người dùng chấp nhận. "
        "Không tự bịa cặp mới. Trả tối đa 300 mục duy nhất, score 0–1; ưu tiên cặp "
        "được chấp nhận và lặp nhiều."
    )
    items = _request_pairs(
        instructions, {"confirmed_pairs": pairs}, purpose="profile"
    )
    observed = {
        (normalize_word(str(item.get("previous", ""))), normalize_word(str(item.get("following", ""))))
        for item in pairs
    }
    filtered = [
        item
        for item in items
        if (str(item["previous"]), str(item["following"])) in observed
    ]
    return LearnedWords().learn_suggestions(
        filtered,
        source="profile",
        replace_previous={str(item["previous"]) for item in pairs},
    )
