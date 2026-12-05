"""Configure Gõ Việt's optional AI learning without exposing API secrets."""

from __future__ import annotations

import argparse
from getpass import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vietkey.ai import (
    USD_TO_VND_RATE,
    USD_TO_VND_RATE_DATE,
    credential_path,
    format_vnd,
    generate_seed,
    load_api_key,
    save_api_key,
)
from vietkey.learning import LearnedWords


def main() -> int:
    parser = argparse.ArgumentParser(prog="goviet-ai")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("configure", help="nhập API key bằng dấu nhắc ẩn")
    seed_parser = subparsers.add_parser("seed", help="tạo kho cặp gợi ý ban đầu")
    seed_parser.add_argument("--count", type=int, default=1000)
    subparsers.add_parser("status", help="xem trạng thái kho gợi ý, không in khóa")
    subparsers.add_parser("remove-key", help="xóa khóa API đã lưu trên máy này")
    args = parser.parse_args()

    if args.command == "configure":
        key = getpass("OpenAI API key (không hiển thị khi nhập): ").strip()
        if not key:
            print("Không lưu khóa rỗng.")
            return 2
        path = save_api_key(key)
        print(f"Đã lưu khóa trong {path} với quyền chỉ tài khoản hiện tại đọc được.")
        store = LearnedWords()
        if store.seed_count() < 1000:
            answer = input("Tạo kho khởi đầu 1.000 cặp bằng GPT-6 Luna ngay? [Y/n] ").strip().lower()
            if answer in {"", "y", "yes", "c", "co", "có"}:
                before = _seed_cost(store)
                try:
                    count = generate_seed(1000)
                except Exception as error:
                    print(f"Chưa tạo xong kho gợi ý: {error}")
                    print(f"Chi phí ước tính đã ghi nhận trong lần này: {format_vnd(_seed_cost(store) - before)}")
                    return 1
                print(f"Đã lưu {count} cặp gợi ý chung trên máy này.")
                print(f"Chi phí ước tính cho lần tạo kho này: {format_vnd(_seed_cost(store) - before)}")
        print("Có thể bật ‘Học bằng AI’ trong cửa sổ Gõ Việt để gửi hồ sơ cá nhân khi đủ ngưỡng 20 lượt.")
        return 0

    if args.command == "seed":
        if not load_api_key():
            print(f"Chưa có khóa API. Chạy `goviet-ai configure` (tệp: {credential_path()}).")
            return 2
        store = LearnedWords()
        before = _seed_cost(store)
        try:
            count = generate_seed(args.count)
        except Exception as error:
            print(f"Không tạo được kho gợi ý: {error}")
            print(f"Chi phí ước tính đã ghi nhận trong lần này: {format_vnd(_seed_cost(store) - before)}")
            return 1
        print(f"Đã lưu {count} cặp gợi ý chung trên máy này.")
        print(f"Chi phí ước tính cho lần tạo kho này: {format_vnd(_seed_cost(store) - before)}")
        return 0

    if args.command == "status":
        store = LearnedWords()
        print(f"API key: {'đã cấu hình' if load_api_key() else 'chưa cấu hình'}")
        print(f"Kho gợi ý chung: {store.seed_count()} cặp")
        print(f"Cặp đang chờ xử lý theo lô: {store.pending_count()}")
        totals = store.api_usage_totals()
        estimated = sum(row[4] for row in totals.values())
        print(f"Chi phí API ước tính đã ghi nhận: {format_vnd(estimated)}")
        rate = f"{USD_TO_VND_RATE:,}".replace(",", ".")
        print(f"Tỷ giá tham khảo ({USD_TO_VND_RATE_DATE}): {rate} VND/USD")
        return 0

    if args.command == "remove-key":
        path = credential_path()
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        print("Đã xóa khóa API lưu cục bộ.")
        return 0

    return 2


def _seed_cost(store: LearnedWords) -> float:
    return store.api_usage_totals().get("seed", (0, 0, 0, 0, 0.0))[4]


if __name__ == "__main__":
    raise SystemExit(main())
