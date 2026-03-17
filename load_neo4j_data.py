import sys
import os
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from system.database_loader import TrafficLawQADataLoader

DEFAULT_FILES = [
    "data/processed/violations_100.json",   # ND100/2019
    "data/processed/violations_168.json",  # ND168/2024
]

# Shortcut: "100" -> violations_100.json, "168" -> violations_168.json
FILE_SHORTCUTS = {
    "100": "data/processed/violations_100.json",
    "168": "data/processed/violations_168.json",
}


def resolve_files(files_arg: list[str]) -> list[Path]:
    """Chuyển args thành danh sách đường dẫn file hợp lệ."""
    if not files_arg:
        return [project_root / f for f in DEFAULT_FILES]

    resolved = []
    for f in files_arg:
        # Shortcut: 100, 168
        path_str = FILE_SHORTCUTS.get(f, f)
        p = Path(path_str)
        if not p.is_absolute():
            p = project_root / p
        resolved.append(p)
    return resolved


def load_data(files: list[Path], append: bool = False):
    load_dotenv()
    uri = os.environ.get("NEO4J_URI")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD")

    if not uri or not password:
        print("Lỗi: Không tìm thấy NEO4J_URI hoặc NEO4J_PASSWORD trong file .env!")
        return

    print("Đang kết nối đến Neo4j...")
    loader = TrafficLawQADataLoader(uri, (user, password))

    if append:
        print("Chế độ --append: Bỏ qua xóa DB, chỉ thêm file mới...")
    else:
        print("Xóa dữ liệu cũ (nếu có)...")
        loader.clear_database()
        print("Tạo Vector Index mới...")
        loader.create_vector_index()

    total_success = 0
    for path in files:
        if not path.exists():
            print(f"⚠️ Bỏ qua (không tìm thấy): {path}")
            continue

        print(f"\nBắt đầu load từ {path}...")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        violations = data.get("violations", [])
        print(f"Tìm thấy {len(violations)} vi phạm.")

        success_count = 0
        with loader.driver.session() as session:
            for item in violations:
                try:
                    session.execute_write(loader.import_data, item)
                    success_count += 1
                    if success_count % 50 == 0:
                        print(f"  Đã load {success_count}/{len(violations)}...")
                except Exception as e:
                    print(f"  Lỗi item {item.get('id')}: {e}")

        total_success += success_count
        print(f"  ✅ {path.name}: {success_count}/{len(violations)}")

    print(f"\n✅ Tổng cộng đã nạp {total_success} vi phạm vào Neo4j!")
    loader.driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Load violations data vào Neo4j",
        epilog="Ví dụ: python load_neo4j_data.py -f 168 -a   # Chỉ thêm ND168"
    )
    parser.add_argument(
        "--files", "-f",
        nargs="*",
        metavar="FILE",
        help="File cần load. Có thể dùng: 100, 168 (shortcut) hoặc đường dẫn (vd: data/processed/violations_168.json). Mặc định: load cả 100 và 168."
    )
    parser.add_argument(
        "--append", "-a",
        action="store_true",
        help="Không xóa DB, chỉ thêm file mới. Dùng khi đã load sẵn dữ liệu rồi."
    )
    args = parser.parse_args()
    files = resolve_files(args.files or [])
    load_data(files=files, append=args.append)
