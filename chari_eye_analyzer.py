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
COLOR_WHITE_LINE = [255, 255, 255] # ★強調する白線の色

# 2. モデルと動画の読み込み
model = YOLO(MODEL_PATH, task='segment')

# ★ デバッグ用：AIが認識している「クラスIDと名前」を出力して確認
print("\n--- 🔍 AIモデルのクラス設定確認 ---")
print(model.names)
print("※もし 0が車道、1が歩道 になっていたら、下の処理部分で数値を入れ替えてください。\n")

cap = cv2.VideoCapture(INPUT_VIDEO)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- 🚲 Chari-Eye 走行動画解析（影対策＆白線強調アップデート版） ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

# モルフォロジー変換用のカーネル
kernel_size = 15
morph_kernel = np.ones((kernel_size, kernel_size), np.uint8)

# 3. メイン処理
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    # ――― ★【影対策】CLAHEによる明るさの均一化 ―――
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    
    # L（明度）チャンネルを平滑化して影の影響を和らげる
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cl = clahe.apply(l)
    
    limg = cv2.merge((cl, a, b))
    frame_shadow_reduced = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
    # ――――――――――――――――――――――――――――――――――――――――

    # AIの入力には「影対策済み」の画像を渡す
    resized_frame = cv2.resize(frame_shadow_reduced, (640, 640))
    results = model(resized_frame, verbose=False)
    
    # 車道用と歩道用のキャンバス
    road_mask_total = np.zeros((height, width), dtype=np.uint8)
    side_mask_total = np.zeros((height, width), dtype=np.uint8)

    for result in results:
        if result.masks is None:
            continue

        for mask, cls_id, conf in zip(result.masks.data, result.boxes.cls, result.boxes.conf):
            cls = int(cls_id.item())
            score = float(conf.item())

            # ★ 閾値の調整：歩道が過剰に反応しないよう、どちらも 0.50 で均等に判定させる
            if cls == 1 and score < 0.50: continue
            elif cls == 0 and score < 0.50: continue
            elif cls not in [0, 1]: continue

            # マスクをリサイズ
            mask_np = mask.cpu().numpy()
            mask_np = cv2.resize(mask_np, (width, height))
            binary_mask = (mask_np > 0).astype(np.uint8)

            # キャンバスへの振り分け（※クラスIDが逆だった場合はここの 1 と 0 を入れ替える）
            if cls == 1:
                road_mask_total = cv2.bitwise_or(road_mask_total, binary_mask)
            elif cls == 0:
                side_mask_total = cv2.bitwise_or(side_mask_total, binary_mask)

    # モルフォロジー変換によるノイズ除去と平滑化
    road_mask_clean = cv2.morphologyEx(road_mask_total, cv2.MORPH_OPEN, morph_kernel)
    side_mask_clean = cv2.morphologyEx(side_mask_total, cv2.MORPH_OPEN, morph_kernel)

    road_mask_clean = cv2.morphologyEx(road_mask_clean, cv2.MORPH_CLOSE, morph_kernel)
    side_mask_clean = cv2.morphologyEx(side_mask_clean, cv2.MORPH_CLOSE, morph_kernel)

    # ――― ★【白線抽出の改善】バイラテラルフィルタ ―――
    # エッジ検出の精度を上げるため、こちらにも影対策済みの画像を使用
    gray = cv2.cvtColor(frame_shadow_reduced, cv2.COLOR_BGR2GRAY)
    
    # ぼかし処理をバイラテラルフィルタに変更（影の境界をごまかし、白線を残す）
    blurred = cv2.bilateralFilter(gray, 9, 75, 75)
    edges = cv2.Canny(blurred, 50, 150)

    # 画面の手前（下半分）の車道領域の中にあるエッジだけを「白線」として切り出す
    lane_mask = np.zeros_like(edges)
    lane_mask[int(height * 0.45):, :] = 1
    extracted_lines = cv2.bitwise_and(edges, edges, mask=cv2.bitwise_and(road_mask_clean, lane_mask))

    # 白線を少し太くする
    line_kernel = np.ones((3, 3), np.uint8)
    extracted_lines = cv2.dilate(extracted_lines, line_kernel, iterations=1)
    # ――――――――――――――――――――――――――――――――――――――――

    # 色塗り用のオーバーレイ作成（表示結果は自然に見えるよう元の画像 frame を使用）
    overlay = frame.copy()

    # ① 車道と歩道が重なっている場所（紫）
    mixed_mask = cv2.bitwise_and(road_mask_clean, side_mask_clean)
    overlay[mixed_mask > 0] = COLOR_MIXED

    # ② 車道だけがある場所（青）から白線を型抜き
    road_only = cv2.bitwise_and(road_mask_clean, cv2.bitwise_not(mixed_mask))
    road_only = cv2.bitwise_and(road_only, cv2.bitwise_not(extracted_lines))
    overlay[road_only > 0] = COLOR_ROADWAY

    # ③ 歩道だけがある場所（赤）
    side_only = cv2.bitwise_and(side_mask_clean, cv2.bitwise_not(mixed_mask))
    overlay[side_only > 0] = COLOR_SIDEWALK

    # 元の映像と合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)

    # 型抜きした白線の部分を上塗り
    combined_frame[extracted_lines > 0] = COLOR_WHITE_LINE

    # ④ 自転車が走るべき安全な「緑のナビゲーションライン」の制御
    bottom_side_pixels = np.sum(side_mask_clean[int(height * 0.7):, :])
    max_possible_pixels = width * (height * 0.3)

    if bottom_side_pixels < (max_possible_pixels * 0.15):
        for h_row in range(int(height * 0.55), int(height * 0.95), 25):
            road_pixels = np.where(road_mask_clean[h_row, :] > 0)[0]
            
            if len(road_pixels) > 20:
                left_edge = road_pixels[0]
                right_edge = road_pixels[-1]
                
                target_x = int(left_edge + (right_edge - left_edge) * 0.25)
                
                if 0 < target_x < width:
                    cv2.circle(combined_frame, (target_x, h_row), 7, COLOR_LINE, -1)
                    cv2.circle(combined_frame, (target_x, h_row), 14, COLOR_LINE, 2)

    # 1フレーム書き込み
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")