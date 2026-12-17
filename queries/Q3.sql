-- Q3. 진단 수정 1건이 영향을 주는 데이터셋 버전 확인

WITH diagnosis_history AS (
	SELECT
		v.pt_id, v.viscode2, d.diag_id, d.diagnosis, d.update_stamp,
		MAX(d.update_stamp) OVER (PARTITION BY d.vst_id) AS latest_stamp
	FROM diag d
	JOIN vst v ON d.vst_id = v.vst_id
	WHERE v.pt_id = 'S003' AND v.viscode2 = 'bl' -- 예시
)
SELECT
	h.pt_id, h.viscode2, h.diag_id, h.diagnosis, h.update_stamp,
	ds.dataset_ver, dd.img_id, dd.split,
	CASE
		WHEN ds.dataset_ver IS NULL THEN ''
		WHEN h.update_stamp < h.latest_stamp THEN '수정 전'
		ELSE '수정 후'
	END AS impact
FROM diagnosis_history h
LEFT JOIN dataset_dtl dd ON h.diag_id = dd.diag_id
LEFT JOIN dataset ds ON dd.dataset_id = ds.dataset_id
ORDER BY h.update_stamp, ds.dataset_ver;