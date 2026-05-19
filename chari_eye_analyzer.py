import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# 1. 設定（変数にまとめて見やすく）
MODEL_PATH = 'dourohantei2.onnx'
INPUT_VIDEO = 'videoplayback.mp4'
OUTPUT_VIDEO = 'output_cycling_eye.mp4'
ALPHA = 0.5  # 半透明度（0.0 〜 1.0）

# 色の設定 (BGR形式)
COLOR_ROADWAY = [255, 0, 0]   # 車道：青
COLOR_SIDEWALK = [0, 0, 255]  # 歩道：赤
COLOR_DEFAULT = [0, 255, 255] # その他（階段や小道）：黄

# 2. モデルと動画の読み込み
model = YOLO(MODEL_PATH, task='segment')
cap = cv2.VideoCapture(INPUT_VIDEO)

# 動画情報の取得
fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

# 動画保存用の設定
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- Chari-Eye 走行動画解析 ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

# 3. メイン処理（1フレームずつ解析）
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    resized_frame = cv2.resize(frame, (640, 640))

    # AIで推論
    results = model(resized_frame, verbose=False)

    overlay = frame.copy()

    for result in results:
        if result.masks is None:
            continue

        # 【超重要】マスクデータと、それに対応する正しいクラスIDを「zip」でガッチリ組み合わせる
        for mask, cls_id in zip(result.masks.data, result.boxes.cls):
            cls = int(cls_id)  # 正しいクラスIDを取得

            # マスクをNumPy配列にして、元の動画サイズ（フルHDなど）にリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))

            # クラスIDごとに厳密に色を割り振る (BGR形式)
            if cls == 0:
                # Roadway（車道） = 青
                color = [255, 0, 0]
            elif cls == 1:
                # Sidewalk（歩道） = 赤
                color = [0, 0, 255]
            else:
                # 階段や小道など、その他の誤検知は「色を塗らない（無視）」
                continue

            # 確率が0.5以上のピクセルだけを指定した色で塗りつぶす
            overlay[mask_np > 0.5] = color

    # 元のフレームと色付きレイヤーを合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")