-- Q2. v1에 포함된 전처리 파일 목록과 연결된 진단 기록 시점

SELECT
	dd.split, v.pt_id, dd.img_id, p.pipeline_ver,
	p.image_path, p.image_sha256, p.mask_path, p.mask_sha256,
	v.viscode2, v.exam_dt, d.diagnosis, d.update_stamp AS diagnosis_recorded_at
FROM dataset_dtl dd
JOIN dataset ds ON dd.dataset_id = ds.dataset_id
JOIN preprocessing p ON dd.preproc_id = p.preproc_id
JOIN diag d ON dd.diag_id = d.diag_id
JOIN vst v ON d.vst_id = v.vst_id
WHERE ds.dataset_ver = 'v1'
ORDER BY v.pt_id, dd.img_id;