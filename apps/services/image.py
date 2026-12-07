import shutil
import uuid
from pathlib import Path

from werkzeug.utils import secure_filename

from apps.crud import update_info

#==========================
# 保存先フォルダの設定
#==========================
BASE_DIR = Path(__file__).resolve().parents[2]

print(BASE_DIR)
#写真の保存先
TEMP_DIR = BASE_DIR / "uploads" / "temp"
PROCESSED_DIR = BASE_DIR / "uploads" / "processed"
IMAGE_DIR = BASE_DIR / "static" / "images"
GIFS_DIR = BASE_DIR / "static"/  "gifs"

# 削除対象のフォルダ
DELETE_DIR = [
    TEMP_DIR,
    PROCESSED_DIR
]

#==========================
# フォルダの作成
#==========================
def create_directories():
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)

#==========================
# 写真の一時保存
#==========================
def save_temp_image(file, file_id):
    """
    受信した写真をupload/tempに保存する。
    file: Flaskで受信したファイル
    return: 保存したファイル名
    """

    if file is None or not file.filename:
        raise ValueError("写真が指定されていません")

    # ファイル名を安全な形式にする
    original_name = secure_filename(file.filename)

    if not original_name:
        raise ValueError("ファイル名が不正です")

    # 拡張子を取得
    extension = Path(original_name).suffix.lower()

    # 使用できる画像形式
    allowed_extensions = {".jpg",".jpeg", ".png", ".webp"}

    if extension not in allowed_extensions:
        raise ValueError("対応していない画像形式です")

    # UUIDを使って重複しないファイル名を作成
    filename = f"{uuid.uuid4().hex}{extension}"

    # フォルダを作成
    create_directories()

    # 一時保存
    save_path = TEMP_DIR / filename
    file.save(str(save_path))

    update_info(info_id=file_id, filename=filename)

    return filename


#==========================
# 処理完了フォルダへ保存
#==========================
def move_to_processed(image_bytes, filename):
    """
    AI処理後の画像をprocessedフォルダへ保存する。
    """

    filename = Path(filename).name
    destination = PROCESSED_DIR / filename

    if destination.exists():
        raise FileExistsError("移動先に同じファイル名が存在します")

    destination.write_bytes(image_bytes)

    return destination.name

#==========================
# 最終保存フォルダへ移動
#==========================
def move_to_final(filename):
    """
    processedからimagesへ移動する。
    """

    filename = Path(filename).name

    source = PROCESSED_DIR / filename
    destination = IMAGE_DIR / filename

    if not source.is_file():
        raise FileNotFoundError("移動元の写真が見つかりません")

    if destination.exists():
        raise FileExistsError("移動先に同じファイル名が存在します")

    shutil.move(str(source), str(destination))

    return destination.name

#==========================
# ファイルの中身を削除
#==========================

def cleanup_files():

    for directory in DELETE_DIR:

        # 削除対象を確認
        print(f"削除対象フォルダ: {directory}")

        if not directory.exists():
            continue

        for file_path in directory.iterdir():

            try:
                if file_path.is_file():
                    print(f"ファイル削除: {file_path}")
                    file_path.unlink()

                elif file_path.is_dir():
                    print(f"フォルダ削除: {file_path}")
                    shutil.rmtree(file_path)

            except PermissionError as e:
                print(f"削除失敗: {file_path}")
                print(f"原因: {e}")
