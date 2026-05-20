import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# 1. 設定
MODEL_PATH = 'dourohantei2.onnx'
INPUT_VIDEO = 'videoplayback2.mp4'
OUTPUT_VIDEO = 'output_cycling_eye_fixed.mp4'
ALPHA = 0.5  # 半透明度

# 色の設定 (BGR形式)
COLOR_ROADWAY = [255, 0, 0]   # 車道：青
COLOR_SIDEWALK = [0, 0, 255]  # 歩道：赤
COLOR_MIXED = [255, 0, 255]   # 車道＋歩道：紫
COLOR_LINE = [0, 255, 0]      # 走行可能ライン：緑

# 2. モデルと動画の読み込み
model = YOLO(MODEL_PATH, task='segment')
cap = cv2.VideoCapture(INPUT_VIDEO)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- Chari-Eye 走行動画解析（ノイズ除去・モルフォロジー補正版） ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

# モルフォロジー変換用のカーネル（ノイズ除去の強さ。大きくするとより滑らかになります）
kernel_size = 15
morph_kernel = np.ones((kernel_size, kernel_size), np.uint8)

# 3. メイン処理
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    # AIの入力サイズ(640x640)にリサイズ
    resized_frame = cv2.resize(frame, (640, 640))
    results = model(resized_frame, verbose=False)
    
    # 車道用と歩道用の「白黒キャンバス」を用意
    road_mask_total = np.zeros((height, width), dtype=np.uint8)
    side_mask_total = np.zeros((height, width), dtype=np.uint8)

    for result in results:
        if result.masks is None:
            continue

        for mask, cls_id, conf in zip(result.masks.data, result.boxes.cls, result.boxes.conf):
            cls = int(cls_id.item())
            score = float(conf.item())

            # 閾値の判定
            if cls == 1 and score < 0.50: continue  # 車道の合格ライン
            elif cls == 0 and score < 0.35: continue  # 歩道の合格ライン
            elif cls not in [0, 1]: continue

            # マスクを動画サイズにリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))
            binary_mask = (mask_np > 0).astype(np.uint8)

            # キャンバスへの振り分け
            if cls == 1:
                road_mask_total = cv2.bitwise_or(road_mask_total, binary_mask)
            elif cls == 0:
                side_mask_total = cv2.bitwise_or(side_mask_total, binary_mask)

    # ――― ★【改善版】モルフォロジー変換によるノイズ除去と平滑化 ―――
    # 1. オープニング処理 (小さな点状の誤認識ノイズを消去)
    road_mask_clean = cv2.morphologyEx(road_mask_total, cv2.MORPH_OPEN, morph_kernel)
    side_mask_clean = cv2.morphologyEx(side_mask_total, cv2.MORPH_OPEN, morph_kernel)

    # 2. クロージング処理 (領域内にできた小さな穴を埋める)
    road_mask_clean = cv2.morphologyEx(road_mask_clean, cv2.MORPH_CLOSE, morph_kernel)
    side_mask_clean = cv2.morphologyEx(side_mask_clean, cv2.MORPH_CLOSE, morph_kernel)
    # ――――――――――――――――――――――――――――――――――――――――――――――――

    # --- 色塗りとライン描画のブレンド処理 ---
    overlay = frame.copy()

    # ① 車道と歩道が重なっている場所（紫）
    mixed_mask = cv2.bitwise_and(road_mask_clean, side_mask_clean)
    overlay[mixed_mask > 0] = COLOR_MIXED

    # ② 車道だけがある場所（青）
    road_only = cv2.bitwise_and(road_mask_clean, cv2.bitwise_not(mixed_mask))
    overlay[road_only > 0] = COLOR_ROADWAY

    # ③ 歩道だけがある場所（赤）
    side_only = cv2.bitwise_and(side_mask_clean, cv2.bitwise_not(mixed_mask))
    overlay[side_only > 0] = COLOR_SIDEWALK

    # 元の映像と色付きレイヤーを合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)

    # ④ 自転車が走るべき安全な「緑のナビゲーションライン」の制御
    # 自転車の足元（画面下部30%）にどれだけ歩道（赤）が広がっているかをカウント
    bottom_side_pixels = np.sum(side_mask_clean[int(height * 0.7):, :])
    max_possible_pixels = width * (height * 0.3)

    # 足元が歩道（赤）で埋め尽くされていない（＝車道を走っている）場合のみ緑ラインを描画
    if bottom_side_pixels < (max_possible_pixels * 0.15):
        
        # 画面中央の正面を垂直方向にスキャン（奥から手前へ）
        for h_row in range(int(height * 0.55), int(height * 0.95), 25):
            # ラインの計算にはノイズ除去済みのマスクを使用
            road_pixels = np.where(road_mask_clean[h_row, :] > 0)[0]
            
            if len(road_pixels) > 20:
                left_edge = road_pixels[0]
                right_edge = road_pixels[-1]
                
                # 日本の左側通行（キープレフト：左端から25%の位置）を計算
                target_x = int(left_edge + (right_edge - left_edge) * 0.25)
                
                # 画面外への飛び出し防止ガード
                if 0 < target_x < width:
                    # ナビゲーション用の「緑の丸と光の輪」を描く
                    cv2.circle(combined_frame, (target_x, h_row), 7, COLOR_LINE, -1)
                    cv2.circle(combined_frame, (target_x, h_row), 14, COLOR_LINE, 2)

    # 1フレーム書き込み
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")