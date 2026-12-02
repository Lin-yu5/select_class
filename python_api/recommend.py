import json
import os
import sys
import mysql.connector
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def output_error(message: str) -> None:
    """統一輸出 JSON 格式的錯誤訊息給 Laravel 解析"""
    print(json.dumps({"success": False, "error": message}, ensure_ascii=True))
    sys.exit(0)


def load_env_file() -> None:
    """讀取專案根目錄 .env 供本機獨立執行時使用"""
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ.setdefault(key.strip(), val.strip().strip("'\""))
    except Exception:
        pass


def compute_weights(user_scores: tuple[float, ...], power_rows: list[tuple], mode: str) -> tuple[list[float], list[str]]:
    """依 strong/weak 模式計算 6 大職能權重與候選課程 ID"""
    candidate_ids: list[str] = []
    weights: list[float] = []

    for i, raw_score in enumerate(user_scores):
        val = float(raw_score)
        matched = (val >= 5.0) if mode == "strong" else (val < 6.0)
        if matched:
            weights.append(val if mode == "strong" else 11.0 - val)
            for row in power_rows:
                if row[i] is not None:
                    candidate_ids.append(str(row[i]))
        else:
            weights.append(0.0)

    return weights, list(set(candidate_ids))


def rank_courses(db_rows: list[tuple], weights: list[float], limit: int = 10) -> list[dict]:
    """計算課程內積並正規化至 20~100 分後取前 N 筆"""
    if not db_rows:
        return []

    weight_arr = np.array(weights, dtype=float)
    scored: list[tuple[float, dict]] = []

    for row in db_rows:
        course_scores = np.array(row[9:], dtype=float)
        raw_score = float(np.dot(weight_arr, course_scores))
        scored.append((raw_score, {
            "class_id": str(row[0]),
            "department": row[1] or "未知系所",
            "class_name": row[2] or "未知課程名稱",
            "class_name_en": row[3] or "",
            "teacher": row[4] or "未定",
            "credits": row[5] or "0",
            "class_time": row[6] or "未定",
            "outline": row[7] or "暫無大綱",
            "course_url": row[8] or "",
        }))

    raw_values = [s for s, _ in scored]
    old_min, old_max = min(raw_values), max(raw_values)

    results: list[dict] = []
    for raw_score, info in scored:
        if old_max == old_min:
            norm_score = 60.0
        else:
            norm_score = (raw_score - old_min) / (old_max - old_min) * 80.0 + 20.0
        info["match_score"] = round(norm_score, 2)
        results.append(info)

    results.sort(key=lambda item: item["match_score"], reverse=True)
    return results[:limit]


def main() -> None:
    load_env_file()

    if len(sys.argv) < 8 or sys.argv[1] not in ("strong", "weak"):
        output_error("參數格式錯誤，用法: recommend.py <strong|weak> <6項分數>")

    mode = sys.argv[1]
    try:
        user_scores = tuple(float(sys.argv[i]) for i in range(2, 8))
    except ValueError as e:
        output_error(f"分數格式錯誤，必須是數字：{e}")

    db = None
    cursor = None
    try:
        db = mysql.connector.connect(
            host=os.environ.get("DB_HOST", "127.0.0.1"),
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USERNAME", "root"),
            password=os.environ.get("DB_PASSWORD", ""),
            database=os.environ.get("DB_DATABASE", "select_class_db"),
            use_pure=True,
        )
        cursor = db.cursor(buffered=True)

        cursor.execute("SELECT * FROM course_power")
        power_rows = cursor.fetchall()

        weights, candidate_ids = compute_weights(user_scores, power_rows, mode)
        if sum(weights) == 0:
            msg = (
                "各項能力數值皆未達強項門檻 (>=5)，無法進行課程推薦"
                if mode == "strong"
                else "各項能力數值皆未達弱項門檻 (<6)，無需進行弱項補強推薦"
            )
            output_error(msg)

        if not candidate_ids:
            output_error("沒有符合條件的課程，請確認課程資料庫是否有資料")

        placeholders = ",".join(["%s"] * len(candidate_ids))
        query = f"""
            SELECT
                p.class_id, d.department, d.class_name_chinese, d.class_name_english,
                d.teacher_name, d.credits, d.classtime_classroom, d.course_outline,
                d.course_url, p.execution_power, p.leadership_power, p.affability_power,
                p.innovation_power, p.adaptability_power, p.sensitivity_power
            FROM course_plus p
            LEFT JOIN course_detail d ON p.class_id = d.class_id
            WHERE p.class_id IN ({placeholders})
        """
        cursor.execute(query, tuple(candidate_ids))
        db_rows = cursor.fetchall()

        ranked = rank_courses(db_rows, weights)
        if not ranked:
            output_error("計算後沒有任何課程結果，請確認資料庫資料")

        print(json.dumps({"success": True, "data": ranked}, ensure_ascii=True))
    except mysql.connector.Error as err:
        output_error(f"資料庫錯誤: {err}")
    except Exception as e:
        output_error(f"發生未預期的錯誤: {e}")
    finally:
        if cursor is not None:
            cursor.close()
        if db is not None and db.is_connected():
            db.close()


if __name__ == "__main__":
    main()
