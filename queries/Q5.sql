-- Q5. 특정 영상에 어떤 진단 기록이 왜 연결됐는지 확인

SELECT
	ds.dataset_ver,	i.img_id, i.pt_id, i.study_dt,
	v.viscode2,	v.exam_dt, m.vst_diff_days,
	d.diag_id, d.diagnosis, d.update_stamp
FROM dataset_dtl dd
JOIN dataset ds ON dd.dataset_id = ds.dataset_id
JOIN img i ON dd.img_id = i.img_id
JOIN img_vst_map m ON dd.img_id = m.t1_img_id
JOIN diag d ON dd.diag_id = d.diag_id
JOIN vst v ON d.vst_id = v.vst_id
ORDER BY ds.dataset_ver;