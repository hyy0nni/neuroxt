import sqlite3
from datetime import datetime

from publish_common import (
	BASE_DIR, DB_PATH,
	get_dataset_rows, build_release_files, insert_dataset, save_release, print_summary,
)

# --------------------------------------------------
# 기본 셋팅

RELEASE_DIR = BASE_DIR / "releases" / "v2"

# --------------------------------------------------
# v1 기준 데이터 분할 정보 확인

def get_v1_splits(conn):
	query = """
		SELECT i.pt_id, d.split
		FROM dataset_dtl d
		JOIN dataset ds
			ON d.dataset_id = ds.dataset_id
		JOIN img i
			ON d.img_id = i.img_id
		WHERE ds.dataset_ver = 'v1'
	"""

	rows = conn.execute(query).fetchall()
	split_by_pt = {}

	for row in rows:
		split_by_pt[row["pt_id"]] = row["split"]

	if not split_by_pt:
		raise ValueError("v1 없음")

	return split_by_pt

# --------------------------------------------------
# v2 발행

def publish_v2():
	conn = sqlite3.connect(DB_PATH)
	conn.row_factory = sqlite3.Row
	conn.execute("PRAGMA foreign_keys = ON")

	try:
		exists = conn.execute(
			"SELECT dataset_id FROM dataset WHERE dataset_ver = 'v2'"
		).fetchone()

		if exists:
			raise ValueError("중복 발행")

		split_by_pt = get_v1_splits(conn)
		rows = get_dataset_rows(conn)
		for row in rows:
			row["split"] = split_by_pt[row["pt_id"]]

		files = build_release_files("v2", rows)
		created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
		insert_dataset(conn, "v2", rows, created_at, files)

		save_release(RELEASE_DIR, files)
		conn.commit()

		print_summary(rows, RELEASE_DIR, "v2", files)

	except Exception:
		conn.rollback()
		raise

	finally:
		conn.close()

if __name__ == "__main__":
	publish_v2()
