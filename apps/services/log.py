from datetime import datetime
from pathlib import Path

from apps.crud import get_all_info

BASE_DIR = Path(__file__).resolve().parents[2]
# logの保存先
LOG_DIR = BASE_DIR / "log"

#==========================
# データベースの記録をテキスト化
#==========================
def save_info_text():
    # データベースのデータを全取得
    infos = get_all_info()

    #==========================
    # フォルダの作成
    #==========================
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    now = datetime.now().strftime("%Y%m%d_%H%M%S")

    file_path = LOG_DIR / f"{now}.txt"

    # テキストファイルを作成
    with open(file_path, "w", encoding="utf-8") as file:

        # 見出し
        file.write("ID, Filename, Timestamp, Detection, Speed, Is Stopped\n")

        file.writelines(
            f"{info.id}, "
            f"{info.filename}, "
            f"{info.timestamp}, "
            f"{info.detection}, "
            f"{info.speed}, "
            f"{info.is_stopped}\n" for info in infos
        )
