import sqlite3
import random
from datetime import datetime

from publish_common import (
	BASE_DIR, DB_PATH,
	get_dataset_rows, build_release_files, insert_dataset, save_release, print_summary,
)

# --------------------------------------------------
# 기본 셋팅

RELEASE_DIR = BASE_DIR / "releases" / "v1"

RANDOM_SEED = 42

# --------------------------------------------------
# 환자 단위로 train / val / test 분할

def make_splits(pt_ids):
	pt_ids = sorted(set(pt_ids))

	random.seed(RANDOM_SEED)
	random.shuffle(pt_ids)

	total = len(pt_ids)
	train_end = round(total * 0.6)
	val_end = train_end + round(total * 0.2)

	if total >= 3:
		train_end = max(1, min(train_end, total - 2))
		val_end = max(train_end + 1, min(val_end, total - 1))

	split_by_pt = {}
	for i, pt_id in enumerate(pt_ids):
		if i < train_end:
			split_by_pt[pt_id] = "train"
		elif i < val_end:
			split_by_pt[pt_id] = "val"
		else:
			split_by_pt[pt_id] = "test"

	return split_by_pt

# --------------------------------------------------
# v1 발행

def publish_v1():
	conn = sqlite3.connect(DB_PATH)
	conn.row_factory = sqlite3.Row
	conn.execute("PRAGMA foreign_keys = ON")

	try:
		exists = conn.execute(
			"SELECT dataset_id FROM dataset WHERE dataset_ver = 'v1'"
		).fetchone()

		if exists:
			raise ValueError("중복 발행")

		rows = get_dataset_rows(conn)
		split_by_pt = make_splits([row["pt_id"] for row in rows])
		for row in rows:
			row["split"] = split_by_pt[row["pt_id"]]

		files = build_release_files("v1", rows)
		created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
		insert_dataset(conn, "v1", rows, created_at, files)

		save_release(RELEASE_DIR, files)
		conn.commit()

		print_summary(rows, RELEASE_DIR, "v1", files)

	except Exception:
		conn.rollback()
		raise

	finally:
		conn.close()

if __name__ == "__main__":
	publish_v1()
