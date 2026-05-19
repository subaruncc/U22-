import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# 1. 設定
MODEL_PATH = 'dourohantei2.onnx'
INPUT_VIDEO = 'videoplayback.mp4'
OUTPUT_VIDEO = 'output_cycling_eye.mp4'
ALPHA = 0.5  # 半透明度

# 色の設定 (BGR形式)
COLOR_ROADWAY = [255, 0, 0]   # 車道：青
COLOR_SIDEWALK = [0, 0, 255]  # 歩道：赤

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

# 3. メイン処理
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    # 【対策1】AIの目のサイズ(640x640)にリサイズした画像をしっかり作る
    resized_frame = cv2.resize(frame, (640, 640))

    # AIで推論（リサイズした画像を渡す）
    results = model(resized_frame, verbose=False)
    overlay = frame.copy()

    for result in results:
        if result.masks is None:
            continue

        # マスクデータ、クラスID、確信度（Conf）を同時にループ処理
        for mask, cls_id, conf in zip(result.masks.data, result.boxes.cls, result.boxes.conf):
            
            # 【重要】.item() を使って、Tensor型から純粋なPythonの数値に確実に変換する
            cls = int(cls_id.item())
            score = float(conf.item())

            # 【対策】AIの自信（確信度）が 60% 未満の怪しい判定は、ノイズとみなして一切塗らない
            if score < 0.60:
                continue

            # マスクを元の動画サイズにリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))

            # クラスIDごとに厳密に色を割り振る
            if cls == 0:
                color = COLOR_ROADWAY     # 車道（青）
            elif cls == 1:
                color = COLOR_SIDEWALK    # 歩道（赤）
            else:
                # 2番以降（階段、小道、その他）のクラスは一切色を塗らずに無視！
                continue

            # 確率が0.5以上のピクセルを指定した色で塗りつぶし
            overlay[mask_np > 0.5] = color

    # 元のフレームと色付きレイヤーを合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")