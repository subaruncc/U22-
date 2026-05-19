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

print(f"--- Chari-Eye 走行動画解析（左右端補正・緑ライン搭載 完全版） ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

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

            # 実際の動画（データセット）に合わせてIDの役割をチェック
            if cls == 1:    # 車道(Roadway)
                if score < 0.50: continue  # 車道の合格ライン
                
            elif cls == 0:  # 歩道(Sidewalk)
                if score < 0.35: continue  # 歩道の合格ライン
                
            else:
                continue

            # マスクを動画サイズにリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))
            binary_mask = (mask_np > 0).astype(np.uint8)

            # キャンバスへの振り分け
            if cls == 1:    # 車道
                road_mask_total = cv2.bitwise_or(road_mask_total, binary_mask)
            elif cls == 0:  # 歩道
                side_mask_total = cv2.bitwise_or(side_mask_total, binary_mask)

    # ――― ★【新機能】画面の左右両端の誤検知を「歩道」へ強制補正 ―――
    # 画面の左端15% と 右端15% のエリアを示すマスク領域（境界線）を作成
    edge_zone = np.zeros((height, width), dtype=np.uint8)
    left_limit = int(width * 0.15)
    right_limit = int(width * 0.85)
    
    edge_zone[:, :left_limit] = 1   # 左端エリアを有効化
    edge_zone[:, right_limit:] = 1  # 右端エリアを有効化

    # 画面の左右両端で「車道（青）」と判定されてしまった領域をビット演算で抽出
    mistaken_road = cv2.bitwise_and(road_mask_total, edge_zone)

    # 誤検知された部分を車道マスクから引き算（削除）し、歩道マスクへ足し算（結合）
    road_mask_total = cv2.bitwise_and(road_mask_total, cv2.bitwise_not(mistaken_road))
    side_mask_total = cv2.bitwise_or(side_mask_total, mistaken_road)
    # ――――――――――――――――――――――――――――――――――――――――

    # --- 色塗りとライン描画のブレンド処理 ---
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

    # 元の映像と色付きレイヤーを合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)

    # ④ 自転車が走るべき安全な「緑のナビゲーションライン」を計算して描画
    contours, _ = cv2.findContours(road_only, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        # 画面の下半分（自転車の目の前）に走行ガイドを描画
        for h_row in range(int(height * 0.6), int(height * 0.95), 20):
            road_pixels = np.where(road_only[h_row, :] > 0)[0]
            
            if len(road_pixels) > 10:
                left_edge = road_pixels[0]
                right_edge = road_pixels[-1]
                
                # 日本の左側通行（キープレフト：左から25%の位置）を狙う
                target_x = int(left_edge + (right_edge - left_edge) * 0.25)
                
                # ナビゲーション用の「緑の丸と光の輪」を描く
                cv2.circle(combined_frame, (target_x, h_row), 6, COLOR_LINE, -1)
                cv2.circle(combined_frame, (target_x, h_row), 12, COLOR_LINE, 2)

    # 1フレーム書き込み
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")