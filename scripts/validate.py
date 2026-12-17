
import csv
import hashlib
import sqlite3
import sys
from pathlib import Path

# --------------------------------------------------
# 기본 셋팅

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "soohyun.db"
RELEASE_DIR = BASE_DIR / "releases"

# --------------------------------------------------
FILES = {
    "manifest.csv": "manifest_sha256",
    "train.csv": "train_sha256",
    "val.csv": "val_sha256",
    "test.csv": "test_sha256"
}

def get_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def validate(conn, dataset):
    version = dataset["dataset_ver"]
    folder = RELEASE_DIR / version
    errors = []

    # 1. 파일 존재 및 SHA256 값 확인
    for filename, column in FILES.items():
        path = folder / filename

        if not path.exists():
            errors.append(f"{filename}: 파일 없음")
            continue

        if get_sha256(path) != dataset[column]:
            errors.append(f"{filename}: SHA256 불일치")

    # 2. manifest와 DB 비교
    query = """
        SELECT i.img_id, dd.split, d.diagnosis,
               p.pipeline_ver, p.image_sha256, p.mask_sha256
        FROM dataset ds
        JOIN dataset_dtl dd ON ds.dataset_id = dd.dataset_id
        JOIN img i ON dd.img_id = i.img_id
        JOIN diag d ON dd.diag_id = d.diag_id
        JOIN preprocessing p ON dd.preproc_id = p.preproc_id
        WHERE ds.dataset_id = ?
    """

    db_rows = {
        row["img_id"]: row
        for row in conn.execute(query, (dataset["dataset_id"],))
    }

    with open(folder / "manifest.csv", encoding="utf-8-sig") as f:
        csv_rows = {
            row["img_id"]: row
            for row in csv.DictReader(f)
        }

    if db_rows.keys() != csv_rows.keys():
        errors.append("영상 목록 불일치")
    else:
        for img_id, db_row in db_rows.items():
            csv_row = csv_rows[img_id]

            for column in ["split", "diagnosis", "pipeline_ver",
                           "image_sha256", "mask_sha256"]:
                if str(db_row[column]) != csv_row[column]:
                    errors.append(f"{img_id}: {column} 불일치")

    return errors

def main():
    if not DB_PATH.exists():
        print("DB 미존재")
        return 1

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        datasets = conn.execute(
            "SELECT * FROM dataset"
        ).fetchall()

        for dataset in datasets:
            print(f"\n[{dataset['dataset_ver']} 검증]")

            errors = validate(conn, dataset)

            if errors:
                for error in errors:
                    print("[FAIL]", error)
                print("검증 실패")
                return 1

            print("검증 통과")

        print("\n전체 검증 완료")
        return 0

    except Exception as e:
        print("[FAIL]", e)
        return 1

    finally:
        conn.close()

if __name__ == "__main__":
    sys.exit(main())
