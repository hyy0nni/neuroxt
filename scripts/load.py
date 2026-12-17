import sqlite3
import json
import csv
from pathlib import Path
from datetime import datetime

# --------------------------------------------------
# 기본 셋팅

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DB_PATH = BASE_DIR / "soohyun.db"
SERIES_DIR = DATA_DIR / "series"
CLINICAL_FILE = DATA_DIR / "clinical" / "diagnosis.csv"
DERIVED_V1_DIR = DATA_DIR / "derived" / "v1.0"
CHANGES_DIAGNOSIS_FILE = DATA_DIR / "changes" / "diagnosis.csv"
DERIVED_V11_DIR = DATA_DIR / "changes" / "derived" / "v1.1"

MAX_DATE_DIFF_DAYS = 90

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

# schema.sql 실행
with open(BASE_DIR / "schema.sql", encoding="utf-8") as f:
	conn.executescript(f.read())

# --------------------------------------------------
# 날짜 형태 변환

def normalize_date(value):
	value = str(value).strip()
	if len(value) == 8 and value.isdigit():
		return f"{value[:4]}-{value[4:6]}-{value[6:8]}"
	return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%Y-%m-%d")

# --------------------------------------------------
# series JSON -> pt, img

def ensure_pt(pt_id, rid=None):
	conn.execute(
		"INSERT OR IGNORE INTO pt (pt_id, rid) VALUES (?, ?)",
		(pt_id, rid)
	)

	current = conn.execute(
		"SELECT rid FROM pt WHERE pt_id = ?", (pt_id,)
	).fetchone()
	
	if current[0] is None and rid is not None:
		conn.execute("UPDATE pt SET rid = ? WHERE pt_id = ?", (rid, pt_id))
	elif rid is not None and current[0] != rid:
		raise ValueError(f"RID 서로 다름: {pt_id}, 기존={current[0]}, 입력={rid}")

def load_series():
	count = 0
	for file in sorted(SERIES_DIR.glob("*.json")):
		with open(file, encoding="utf-8") as f:
			data = json.load(f)

		pt_id = data["PatientID"]
		ensure_pt(pt_id)

		modality = data["Modality"].strip().upper()
		description = data["SeriesDescription"].upper()

		if modality == "PT":
			img_type = "PET"
		elif "DWI" in description or "DTI" in description:
			img_type = "DWI"
		elif "MPRAGE" in description or "IR-FSPGR" in description:
			img_type = "T1"
		else:
			img_type = "UNKNOWN"

		values = (
			data["ImageID"], pt_id, normalize_date(data["StudyDate"]),
			data["StudyInstanceUID"], data["SeriesInstanceUID"],
			data["SeriesDescription"], modality, img_type,
			data.get("Manufacturer"), data.get("ManufacturerModelName"),
			data.get("Radiopharmaceutical")
		)

		old = conn.execute(
			"SELECT pt_id, study_dt, study_uid, series_uid, series_desc, modality, img_type "
			"FROM img WHERE img_id = ?", (data["ImageID"],)
		).fetchone()

		if old is None:
			conn.execute(
				"""INSERT INTO img (
					img_id, pt_id, study_dt, study_uid, series_uid,
					series_desc, modality, img_type, manufacturer,
					manufacturer_model_nm, radiopharmaceutical
				) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
				values
			)
			count += 1
		else:
			expected = values[1:8]

			if old != expected:
				raise ValueError(f"series JSON 기존 정보와 다름: {data['ImageID']}")

	print(f"series JSON: 신규 img {count}건 적재")

# --------------------------------------------------
# diagnosis CSV -> vst, diag

def insert_diag(vst_id, diagnosis, update_stamp):
	old = conn.execute(
		"SELECT diag_id, diagnosis FROM diag WHERE vst_id = ? AND update_stamp = ?",
		(vst_id, update_stamp)
	).fetchone()

	if old is not None:
		if old[1] != diagnosis:
			raise ValueError(
				f"diag 서로 다름: vst_id={vst_id}, update_stamp={update_stamp}, 기존={old[1]}, 입력={diagnosis}"
			)
		return old[0]

	cur = conn.execute(
		"INSERT INTO diag (vst_id, diagnosis, update_stamp) VALUES (?, ?, ?)",
		(vst_id, diagnosis, update_stamp)
	)
	return cur.lastrowid

def load_diagnosis_file(csv_path, label):
	inserted = 0
	with open(csv_path, encoding="utf-8-sig", newline="") as f:
		reader = csv.DictReader(f)

		for row in reader:
			pt_id = row["PTID"].strip()
			rid = int(row["RID"])
			viscode = row["VISCODE"].strip()
			viscode2 = row["VISCODE2"].strip()
			exam_dt = normalize_date(row["EXAMDATE"])
			diagnosis = row["DIAGNOSIS"].strip()
			update_stamp = row["update_stamp"].strip()

			ensure_pt(pt_id, rid)

			visit = conn.execute(
				"""SELECT vst_id, viscode, exam_dt
				   FROM vst WHERE pt_id = ? AND viscode2 = ?""",
				(pt_id, viscode2)
			).fetchone()

			if visit is None:
				cur = conn.execute(
					"""INSERT INTO vst (pt_id, viscode, viscode2, exam_dt)
					   VALUES (?, ?, ?, ?)""",
					(pt_id, viscode, viscode2, exam_dt)
				)
				vst_id = cur.lastrowid
			else:
				vst_id = visit[0]
				if visit[1] != viscode or visit[2] != exam_dt:
					raise ValueError(
						f"diag CSV 기존 정보와 다름: {pt_id}/{viscode2}, 기존=({visit[1]}, {visit[2]}), 입력=({viscode}, {exam_dt})"
					)

			before = conn.total_changes
			insert_diag(vst_id, diagnosis, update_stamp)
			if conn.total_changes > before:
				inserted += 1

	print(f"{label}: 신규 diag {inserted}건 적재")

def load_diagnosis():
	load_diagnosis_file(CLINICAL_FILE, "clinical diagnosis")

def load_changes_diagnosis():
	load_diagnosis_file(CHANGES_DIAGNOSIS_FILE, "changes diagnosis")

# --------------------------------------------------
# derived JSON -> preprocessing

def load_derived_folder(folder, label):
	count = 0
	for file in sorted(folder.glob("*.json")):
		with open(file, encoding="utf-8") as f:
			data = json.load(f)

		outputs = {item["role"]: item for item in data["Outputs"]}
		img_id = data["SourceImageID"]

		src = conn.execute(
			"SELECT series_uid FROM img WHERE img_id = ?", (img_id,)
		).fetchone()
		if src is None:
			raise ValueError(f"원본 영상 없음: {img_id} ({file.name})")
		if src[0] != data["SourceSeriesInstanceUID"]:
			raise ValueError(f"SourceSeriesInstanceUID 가 img.series_uid 와 다름: {img_id}")

		values = (
			img_id, data["SourceSeriesInstanceUID"], data["PipelineName"],
			data["PipelineVersion"], data["CodeCommit"],
			outputs["image"]["path"], outputs["image"]["sha256"],
			outputs["mask"]["path"], outputs["mask"]["sha256"]
		)

		old = conn.execute(
			"""SELECT preproc_id, series_uid, pipeline_nm, code_commit,
					  image_path, image_sha256, mask_path, mask_sha256
			   FROM preprocessing WHERE img_id = ? AND pipeline_ver = ?""",
			(img_id, data["PipelineVersion"])
		).fetchone()

		if old is None:
			conn.execute(
				"""INSERT INTO preprocessing (
					img_id, series_uid, pipeline_nm, pipeline_ver, code_commit,
					image_path, image_sha256, mask_path, mask_sha256
				) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
				values
			)
			count += 1
		else:
			expected = (
				values[1], values[2], values[4], values[5], values[6], values[7], values[8]
			)
			if old[1:] != expected:
				raise ValueError(
					f"기존 영상/전처리의 데이터와 다름: {img_id}, {data['PipelineVersion']}"
				)

	print(f"{label}: 신규 preprocessing {count}건 적재")

def load_derived():
	load_derived_folder(DERIVED_V1_DIR, "derived v1.0")

def load_changes_derived():
	load_derived_folder(DERIVED_V11_DIR, "changes derived v1.1")

# --------------------------------------------------
# img_vst_map: T1 영상 1개마다 1행
#   - DWI, PET: 같은 대상자의 DWI / PET 중 T1 촬영일과 가장 가까운 영상 (90일 이내, 같은 거리면 촬영일이 이른 영상)
#   - 방문: 같은 대상자의 방문 중 T1 촬영일과 가장 가까운 방문 (90일 이내, 같은 거리면 평가일이 늦은 방문)
#   - 차이 일수: dwi/pet_diff_days = DWI/PET 촬영일 - T1 촬영일, vst_diff_days = T1 촬영일 - 평가일

def build_map():
	t1_images = conn.execute(
			"""SELECT img_id, pt_id, study_dt
			   FROM img
			   WHERE img_type = 'T1'
			   ORDER BY img_id"""
		).fetchall()

	inserted = 0
	for t1_img_id, pt_id, t1_study_dt in t1_images:
		t1_date = datetime.strptime(t1_study_dt, "%Y-%m-%d").date()

		image_candidates = conn.execute(
			"""SELECT img_id, study_dt, img_type
			   FROM img
			   WHERE pt_id = ?
				 AND img_type IN ('DWI', 'PET')
			   ORDER BY img_id""",
			(pt_id,)
		).fetchall()

		selected = {"DWI": None, "PET": None}

		for img_id, study_dt, img_type in image_candidates:
			image_date = datetime.strptime(study_dt, "%Y-%m-%d").date()
			diff = (image_date - t1_date).days

			if abs(diff) > MAX_DATE_DIFF_DAYS:
				continue

			candidate = (abs(diff), image_date, img_id, diff)
			current = selected[img_type]

			if current is None or (candidate[0], candidate[1]) < (current[0], current[1]):
				selected[img_type] = candidate

		dwi = selected["DWI"]
		pet = selected["PET"]

		dwi_img_id = dwi[2] if dwi else None
		dwi_diff_days = dwi[3] if dwi else None
		pet_img_id = pet[2] if pet else None
		pet_diff_days = pet[3] if pet else None

		visits = conn.execute(
			"SELECT vst_id, exam_dt FROM vst WHERE pt_id = ?",
			(pt_id,)
		).fetchall()

		visit_candidates = []
		for vst_id, exam_dt in visits:
			exam_date = datetime.strptime(exam_dt, "%Y-%m-%d").date()
			diff = (t1_date - exam_date).days

			if abs(diff) <= MAX_DATE_DIFF_DAYS:
				visit_candidates.append((abs(diff), exam_date, vst_id, diff))

		visit_candidates.sort(key=lambda x: (x[0], -x[1].toordinal()))

		if visit_candidates:
			_, _, vst_id, vst_diff_days = visit_candidates[0]
		else:
			vst_id = None
			vst_diff_days = None

		expected = (
			pt_id, dwi_img_id, dwi_diff_days,
			pet_img_id, pet_diff_days,
			vst_id, vst_diff_days
		)

		old = conn.execute(
			"""SELECT pt_id, dwi_img_id, dwi_diff_days,
					  pet_img_id, pet_diff_days, vst_id, vst_diff_days
			   FROM img_vst_map
			   WHERE t1_img_id = ?""",
			(t1_img_id,)
		).fetchone()

		if old is None:
			conn.execute(
				"""INSERT INTO img_vst_map (
					   t1_img_id, pt_id, dwi_img_id, dwi_diff_days,
					   pet_img_id, pet_diff_days, vst_id, vst_diff_days
				   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
				(t1_img_id, *expected)
			)
			inserted += 1
		elif old != expected:
			raise ValueError(f"기존 매핑 정보와 다름: {t1_img_id}")

	print(f"img_vst_map: 신규 {inserted}건 생성")

# --------------------------------------------------
# base 데이터 적재

def load_base_data():
	load_series()
	load_diagnosis()
	load_derived()
	build_map()

if __name__ == "__main__":
	try:
		load_base_data()
		conn.commit()
		print("---base 데이터 적재 완료---")

	except Exception as e:
		conn.rollback()
		print("\n오류:", e)
		raise

	finally:
		conn.close()