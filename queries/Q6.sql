-- Q6. S001의 임상 방문마다 대응하는 T1, DWI, PET 확인

SELECT
	v.viscode2,	v.exam_dt,
	m.t1_img_id, m.vst_diff_days,
	m.dwi_img_id, m.dwi_diff_days,
	m.pet_img_id, m.pet_diff_days
FROM vst v
LEFT JOIN img_vst_map m ON v.vst_id = m.vst_id
WHERE v.pt_id = 'S001'
ORDER BY v.exam_dt;