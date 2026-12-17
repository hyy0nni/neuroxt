from load import (
	conn,
	load_changes_diagnosis,
	load_changes_derived,
	build_map,
)

try:
	load_changes_diagnosis()
	load_changes_derived()
	build_map()

	conn.commit()
	print("---changes 데이터 적재 완료---")

except Exception as e:
	conn.rollback()
	print("\n오류:", e)
	raise

finally:
	conn.close()