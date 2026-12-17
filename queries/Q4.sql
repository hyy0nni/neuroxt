-- Q4. 학습 / 검증 / 평가 데이터 오염 확인

SELECT
	i.pt_id,
	GROUP_CONCAT(DISTINCT ds.dataset_ver || ':' || dd.split) AS splits
FROM dataset_dtl dd
JOIN dataset ds ON dd.dataset_id = ds.dataset_id
JOIN img i ON dd.img_id = i.img_id
GROUP BY i.pt_id
HAVING COUNT(DISTINCT dd.split) > 1;
