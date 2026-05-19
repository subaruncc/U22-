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
COLOR_LINE = [0, 255, 0]      # ★走行可能ライン：緑

# 2. モデルと動画の読み込み
model = YOLO(MODEL_PATH, task='segment')
cap = cv2.VideoCapture(INPUT_VIDEO)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- Chari-Eye 走行動画解析（緑のナビゲーションライン搭載） ---")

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

            # クラスごとに最適な合格ラインを設定
            if cls == 0:    # 車道
                if score < 0.50: continue
            elif cls == 1:  # 歩道
                if score < 0.35: continue
            else:
                continue

            # マスクを動画サイズにリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))
            binary_mask = (mask_np > 0).astype(np.uint8)

            if cls == 0:
                road_mask_total = cv2.bitwise_or(road_mask_total, binary_mask)
            elif cls == 1:
                side_mask_total = cv2.bitwise_or(side_mask_total, binary_mask)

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

    # 元の映像と色付きレイヤーを合成（ここで一旦道路を半透明で塗る）
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)

    # ④ ★【新機能】自転車が走るべき安全な「緑のセンターライン」を計算して描画
    # 「車道だけがある場所」の輪郭（エッジ）を見つける
    contours, _ = cv2.findContours(road_only, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        # 画面の下半分（自転車の目の前）に限定してラインを引く
        # 車道エリアの左右の境界線の「真ん中（重心）」を計算して線を繋ぐ
        for h_row in range(int(height * 0.6), int(height * 0.95), 20):
            # 特定の高さ（h_row）における車道の横ピクセル（幅）を取得
            road_pixels = np.where(road_only[h_row, :] > 0)[0]
            
            # 車道が存在し、ある程度の幅がある場合のみ中心点を計算
            if len(road_pixels) > 10:
                left_edge = road_pixels[0]
                right_edge = road_pixels[-1]
                
                # 自転車は左側通行なので、車道の「左寄り（左端から1/4〜1/3の位置）」を走行ラインにする
                target_x = int(left_edge + (right_edge - left_edge) * 0.25)
                
                # ナビゲーション用の「緑の丸（光るドット）」を等間隔で描く
                cv2.circle(combined_frame, (target_x, h_row), 6, COLOR_LINE, -1)
                
                # 少しサイバー感を出すために、ドットの周りに薄い光の輪を重ねる
                cv2.circle(combined_frame, (target_x, h_row), 12, COLOR_LINE, 2)

    # 1フレーム書き込み
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")