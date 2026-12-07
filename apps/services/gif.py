
import uuid
from pathlib import Path

from PIL import Image, ImageOps

# フォルダの設定
BASE_DIR = Path(__file__).resolve().parents[2]

IMAGE_DIR = BASE_DIR / "static" / "images"
GIF_DIR = BASE_DIR / "static" / "gifs"


# GIF保存フォルダの作成
def create_directories():
    GIF_DIR.mkdir(parents=True, exist_ok=True)


# GIFの生成
def create_gif(image_filenames, duration=500, loop=0):
    """
    複数の写真からGIFを生成する。

    image_filenames : 写真のファイル名リスト
    duration        : 1枚の写真を表示する時間（ミリ秒）
    loop            : 0なら無限ループ

    return          : 生成したGIFのファイル名
    """

    if len(image_filenames) < 2:
        raise ValueError("GIFの生成には2枚以上の写真が必要です")

    create_directories()

    frames = []

    # 画像を読み込む
    for filename in image_filenames:

        # ファイル名だけを取得して安全性を確保
        filename = Path(filename).name
        image_path = IMAGE_DIR / filename

        if not image_path.is_file():
            raise FileNotFoundError(
                f"写真が見つかりません: {filename}"
            )

        # 画像を開いてRGB形式に変換
        with Image.open(image_path) as image:
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")

            # 最初の写真のサイズに合わせる
            if not frames:
                canvas_size = image.size

            # 縦横比を維持してサイズを調整
            image = ImageOps.contain(
                image,
                canvas_size,
                method=Image.Resampling.LANCZOS
            )

            # 背景を白色にする
            canvas = Image.new("RGB", canvas_size, "white")

            # 画像を中央に配置
            x = (canvas_size[0] - image.width) // 2
            y = (canvas_size[1] - image.height) // 2

            canvas.paste(image, (x, y))

            frames.append(canvas)

    # GIFのファイル名を作成
    gif_filename = f"{uuid.uuid4().hex}.gif"
    gif_path = GIF_DIR / gif_filename

    # GIFとして保存
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=loop,
        optimize=True
    )

    # 使用した画像を閉じる
    for frame in frames:
        frame.close()

    return gif_filename


        