-- =====================================================================
-- 테이블
-- pt, vst, img, diag, img_vst_map, preprocessing, dataset, dataset_dtl
-- =====================================================================

PRAGMA foreign_keys = ON;

-- pt: 대상자
CREATE TABLE IF NOT EXISTS pt (
	pt_id  TEXT PRIMARY KEY,                       -- PatientID / PTID
	rid    INTEGER                                 -- RID
);

-- vst: 방문 정보
CREATE TABLE IF NOT EXISTS vst (
	vst_id    INTEGER PRIMARY KEY,                 -- 순차적 ID 부여
	pt_id     TEXT NOT NULL REFERENCES pt(pt_id),
	viscode   TEXT NOT NULL,                       -- VISCODE
	viscode2  TEXT NOT NULL,                       -- VISCODE2
	exam_dt   DATE NOT NULL,                       -- EXAMDATE (YYYY-MM-DD)
	UNIQUE(pt_id, viscode2)
);

-- img: 영상 정보
CREATE TABLE IF NOT EXISTS img (
	img_id                 TEXT PRIMARY KEY,       -- ImageID
	pt_id                  TEXT NOT NULL REFERENCES pt(pt_id),
	study_dt               DATE NOT NULL,          -- StudyDate (YYYY-MM-DD)
	study_uid              TEXT NOT NULL,          -- StudyInstanceUID
	series_uid             TEXT NOT NULL UNIQUE,   -- SeriesInstanceUID
	series_desc            TEXT NOT NULL,          -- SeriesDescription
	modality               TEXT NOT NULL,          -- Modality (MR | PT)
	img_type               TEXT NOT NULL,          -- T1 | DWI | PET
	manufacturer           TEXT,                   -- Manufacturer
	manufacturer_model_nm  TEXT,                   -- ManufacturerModelName
	radiopharmaceutical    TEXT                    -- Radiopharmaceutical
);

-- diag: 진단 정보
CREATE TABLE IF NOT EXISTS diag (
	diag_id       INTEGER PRIMARY KEY,             -- 내부 ID
	vst_id        INTEGER NOT NULL REFERENCES vst(vst_id),
	diagnosis     TEXT NOT NULL,                   -- DIAGNOSIS (CN | MCI | Dementia)
	update_stamp  DATETIME NOT NULL,               -- update_stamp
	UNIQUE(vst_id, update_stamp)
);

-- img_vst_map: T1 영상 <-> DWI / PET / 방문 매핑 (T1 영상 1개당 1행)
-- 규칙: 같은 대상자 안에서 T1 촬영일과 가장 가까운 DWI, PET, 방문 (각각 90일 이내)
CREATE TABLE IF NOT EXISTS img_vst_map (
	map_id          INTEGER PRIMARY KEY,
	pt_id           TEXT NOT NULL REFERENCES pt(pt_id),
	t1_img_id       TEXT NOT NULL UNIQUE REFERENCES img(img_id),
	dwi_img_id      TEXT REFERENCES img(img_id),
	dwi_diff_days   INTEGER,                       -- DWI study_dt - T1 study_dt
	pet_img_id      TEXT REFERENCES img(img_id),
	pet_diff_days   INTEGER,                       -- PET study_dt - T1 study_dt
	vst_id          INTEGER REFERENCES vst(vst_id),
	vst_diff_days   INTEGER                        -- T1 study_dt - exam_dt
);

-- preprocessing: T1 전처리 정보
CREATE TABLE IF NOT EXISTS preprocessing (
	preproc_id    INTEGER PRIMARY KEY,             -- 내부 ID
	img_id        TEXT NOT NULL REFERENCES img(img_id),   -- SourceImageID
	series_uid    TEXT NOT NULL,                   -- SourceSeriesInstanceUID
	pipeline_nm   TEXT NOT NULL,                   -- PipelineName
	pipeline_ver  TEXT NOT NULL,                   -- PipelineVersion
	code_commit   TEXT NOT NULL,                   -- CodeCommit
	image_path    TEXT NOT NULL,                   -- Outputs[role=image].path
	image_sha256  TEXT NOT NULL,                   -- Outputs[role=image].sha256
	mask_path     TEXT NOT NULL,                   -- Outputs[role=mask].path
	mask_sha256   TEXT NOT NULL,                   -- Outputs[role=mask].sha256
	UNIQUE(img_id, pipeline_ver)
);

-- dataset: 데이터셋 발행 정보
CREATE TABLE IF NOT EXISTS dataset (
	dataset_id       INTEGER PRIMARY KEY,
	dataset_ver      TEXT NOT NULL UNIQUE,         -- v1, v2 (데이터셋 식별자)
	created_at       DATETIME NOT NULL,            -- 발행일
	manifest_sha256  TEXT NOT NULL,                -- releases/<ver>/manifest.csv 의 sha256
	train_sha256     TEXT NOT NULL,                -- releases/<ver>/train.csv 의 sha256
	val_sha256       TEXT NOT NULL,                -- releases/<ver>/val.csv 의 sha256
	test_sha256      TEXT NOT NULL                 -- releases/<ver>/test.csv 의 sha256
);

-- dataset_dtl: 각 데이터셋 상세
CREATE TABLE IF NOT EXISTS dataset_dtl (
	dataset_dtl_id  INTEGER PRIMARY KEY,
	dataset_id      INTEGER NOT NULL REFERENCES dataset(dataset_id),
	img_id          TEXT NOT NULL REFERENCES img(img_id),                     -- 사용된 영상
	preproc_id      INTEGER NOT NULL REFERENCES preprocessing(preproc_id),   -- 전처리 정보
	diag_id         INTEGER NOT NULL REFERENCES diag(diag_id),               -- 연결된 진단 이력
	split           TEXT NOT NULL CHECK (split IN ('train','val','test')),   -- 데이터 분할
	UNIQUE(dataset_id, img_id)
);
