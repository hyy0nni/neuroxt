-- Q1. v1과 v2의 차이 (추가, 삭제, 변경된 파일과 진단)

WITH version_data AS (
	SELECT
		ds.dataset_ver, dd.img_id, dd.diag_id, d.diagnosis,
		p.pipeline_ver, p.image_sha256, p.mask_sha256
	FROM dataset ds
	JOIN dataset_dtl dd ON ds.dataset_id = dd.dataset_id
	JOIN diag d ON dd.diag_id = d.diag_id
	JOIN preprocessing p ON dd.preproc_id = p.preproc_id
	WHERE ds.dataset_ver IN ('v1', 'v2')
),
comparison AS (
	SELECT
		img_id,
		MAX(CASE WHEN dataset_ver = 'v1' THEN diag_id END) AS v1_diag_id,
		MAX(CASE WHEN dataset_ver = 'v2' THEN diag_id END) AS v2_diag_id,
		MAX(CASE WHEN dataset_ver = 'v1' THEN diagnosis END) AS v1_diagnosis,
		MAX(CASE WHEN dataset_ver = 'v2' THEN diagnosis END) AS v2_diagnosis,
		MAX(CASE WHEN dataset_ver = 'v1' THEN pipeline_ver END) AS v1_pipeline_ver,
		MAX(CASE WHEN dataset_ver = 'v2' THEN pipeline_ver END) AS v2_pipeline_ver,
		MAX(CASE WHEN dataset_ver = 'v1' THEN image_sha256 || mask_sha256 END) AS v1_files,
		MAX(CASE WHEN dataset_ver = 'v2' THEN image_sha256 || mask_sha256 END) AS v2_files
	FROM version_data
	GROUP BY img_id
)
SELECT
	img_id,
	CASE
		WHEN v1_diag_id IS NULL THEN '추가'
		WHEN v2_diag_id IS NULL THEN '삭제'
		ELSE '변경'
	END AS status,
	v1_diagnosis, v2_diagnosis, v1_pipeline_ver, v2_pipeline_ver,
	CASE WHEN v1_diag_id <> v2_diag_id THEN '진단 변경' ELSE '' END AS diagnosis_change,
	CASE WHEN v1_files <> v2_files THEN '파일 변경' ELSE '' END AS file_change
FROM comparison
WHERE v1_diag_id IS NULL
	OR v2_diag_id IS NULL
	OR v1_diag_id <> v2_diag_id
	OR v1_files <> v2_files
ORDER BY img_id;