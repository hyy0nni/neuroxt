import csv
import hashlib
import io
from pathlib import Path

# --------------------------------------------------
# v1, v2 발행에서 같이 쓰는 규칙과 CSV 저장

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "soohyun.db"

MANIFEST_COLUMNS = [
	"dataset_ver", "split", "pt_id", "img_id", "study_dt",
	"series_uid", "series_desc", "diagnosis", "pipeline_ver",
	"image_path", "image_uri", "image_sha256",
	"mask_path", "mask_uri", "mask_sha256",
]

RELEASE_FILES = ("manifest", "train", "val", "test")

def version_key(version):
	return tuple(int(part) for part in str(version).split("."))

def storage_uri(pipeline_ver, path):
	return f"derived/v{pipeline_ver}/{path}"

def sha256_bytes(data):
	return hashlib.sha256(data).hexdigest()

# --------------------------------------------------
# 영상 조회

def get_dataset_rows(conn):
	query = """
		SELECT
			i.img_id, i.pt_id, i.study_dt, i.series_uid, i.series_desc, m.vst_id,
			d.diag_id, d.diagnosis, d.update_stamp, p.preproc_id, p.pipeline_ver,
			p.image_path, p.image_sha256, p.mask_path, p.mask_sha256
		FROM img i
		JOIN img_vst_map m
			ON m.t1_img_id = i.img_id
		JOIN diag d
			ON d.diag_id = (
				SELECT d2.diag_id
				FROM diag d2
				WHERE d2.vst_id = m.vst_id
				ORDER BY d2.update_stamp DESC
				LIMIT 1
			)
		JOIN preprocessing p
			ON p.img_id = i.img_id
		WHERE i.img_type = 'T1'
		ORDER BY i.img_id
	"""

	selected = {}
	for row in conn.execute(query).fetchall():
		img_id = row["img_id"]
		current = selected.get(img_id)

		if current is None or version_key(row["pipeline_ver"]) > version_key(current["pipeline_ver"]):
			selected[img_id] = dict(row)

	if not selected:
		raise ValueError("발행할 영상 없음")

	return [selected[k] for k in sorted(selected)]

# --------------------------------------------------
# CSV

def csv_bytes(rows):
	buf = io.StringIO(newline="")
	writer = csv.DictWriter(buf, fieldnames=MANIFEST_COLUMNS, extrasaction="ignore")
	writer.writeheader()
	writer.writerows(rows)
	return buf.getvalue().encode("utf-8-sig")

def build_release_files(dataset_ver, rows):
	out_rows = []
	for row in rows:
		out_rows.append({
			**row,
			"dataset_ver": dataset_ver,
			"image_uri": storage_uri(row["pipeline_ver"], row["image_path"]),
			"mask_uri": storage_uri(row["pipeline_ver"], row["mask_path"]),
		})

	files = {"manifest": csv_bytes(out_rows)}
	for split_name in ("train", "val", "test"):
		files[split_name] = csv_bytes([row for row in out_rows if row["split"] == split_name])
	return files

def save_release(release_dir, files):
	release_dir.mkdir(parents=True, exist_ok=True)
	for name in RELEASE_FILES:
		(release_dir / f"{name}.csv").write_bytes(files[name])

def print_summary(rows, release_dir, dataset_ver, files):
	print(f"전체 영상 수: {len(rows)}")

	for split_name in ("train", "val", "test"):
		split_rows = [r for r in rows if r["split"] == split_name]
		patient_count = len({r["pt_id"] for r in split_rows})
		print(f"{split_name}: 영상 {len(split_rows)}건 / 환자 {patient_count}명")

	versions = sorted({r["pipeline_ver"] for r in rows})
	print(f"preprocessing ver: {', '.join(versions)}")
	print(f"manifest.csv sha256: {sha256_bytes(files['manifest'])}")
	print(f"CSV 저장 위치: {release_dir}")
	print(f"---{dataset_ver} 발행 완료---")

# --------------------------------------------------
# dataset, dataset_dtl 기록

def insert_dataset(conn, dataset_ver, rows, created_at, files):
	cur = conn.execute(
		"""
		INSERT INTO dataset
			(dataset_ver, created_at, manifest_sha256, train_sha256, val_sha256, test_sha256)
		VALUES (?, ?, ?, ?, ?, ?)
		""",
		(dataset_ver, created_at, *(sha256_bytes(files[name]) for name in RELEASE_FILES))
	)
	dataset_id = cur.lastrowid

	for row in rows:
		conn.execute(
			"""
			INSERT INTO dataset_dtl
				(dataset_id, img_id, preproc_id, diag_id, split)
			VALUES (?, ?, ?, ?, ?)
			""",
			(dataset_id, row["img_id"], row["preproc_id"], row["diag_id"], row["split"])
		)

	return dataset_id
