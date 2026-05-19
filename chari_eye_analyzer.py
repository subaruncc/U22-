import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# 1. 設定
MODEL_PATH = 'dourohantei2.onnx'
INPUT_VIDEO = 'videoplayback.mp4'
OUTPUT_VIDEO = 'output_cycling_eye.mp4'  # 大文字で統一
ALPHA = 0.5  # 半透明度

# 色の設定 (BGR形式)
COLOR_ROADWAY = [255, 0, 0]   # 車道：青
COLOR_SIDEWALK = [0, 0, 255]  # 歩道：赤
COLOR_MIXED = [255, 0, 255]   # 車道＋歩道（重複エリア）：紫

# 2. モデルと動画の読み込み
model = YOLO(MODEL_PATH, task='segment')
cap = cv2.VideoCapture(INPUT_VIDEO)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

# 動画保存用の設定（小文字の『output_video』から『OUTPUT_VIDEO』へ修正）
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- Chari-Eye 走行動画解析（重複エリア：紫モード） ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

# 3. メイン処理
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    # AIの入力サイズ(640x640)にリサイズ
    resized_frame = cv2.resize(frame, (640, 640))

    # AI推論
    results = model(resized_frame, verbose=False)
    
    # 車道用と歩道用の「白黒キャンバス」を毎フレーム白紙の状態で用意
    road_mask_total = np.zeros((height, width), dtype=np.uint8)
    side_mask_total = np.zeros((height, width), dtype=np.uint8)

    for result in results:
        if result.masks is None:
            continue

        for mask, cls_id, conf in zip(result.masks.data, result.boxes.cls, result.boxes.conf):
            cls = int(cls_id.item())
            score = float(conf.item())

            # 【修正】クラスごとに最適な確信度の合格ライン（しきい値）を設定
            if cls == 0:  # 車道（Roadway）
                if score < 0.50:  # 車道は50%以上で合格
                    continue
                color = COLOR_ROADWAY
                
            elif cls == 1:  # 歩道（Sidewalk）
                if score < 0.35:  # 歩道は少し優しく35%以上で合格（これで復活します！）
                    continue
                color = COLOR_SIDEWALK
                
            else:
                # 階段や小道、その他のクラスは無視
                continue

            # マスクを動画サイズにリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))
            
            binary_mask = (mask_np > 0).astype(np.uint8)

            # それぞれのキャンバスに形を記録
            if cls == 0:
                road_mask_total = cv2.bitwise_or(road_mask_total, binary_mask)
            elif cls == 1:
                side_mask_total = cv2.bitwise_or(side_mask_total, binary_mask)

    # --- 色塗りのブレンド処理 ---
    overlay = frame.copy()

    # ① 車道と歩道が重なっている場所（紫）
    mixed_mask = cv2.bitwise_and(road_mask_total, side_mask_total)
    overlay[mixed_mask > 0] = COLOR_MIXED

    # ② 車道だけがある場所（青）
    road_only = cv2.bitwise_and(road_mask_total, cv2.bitwise_not(mixed_mask))
    overlay[road_only > 0] = COLOR_ROADWAY

    # ③ 歩道だけがある場所（赤）
    side_only = cv2.bitwise_and(side_mask_total, cv2.bitwise_not(mixed_mask))
    overlay[side_only > 0] = COLOR_SIDEWALK

    # 元の映像と合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")