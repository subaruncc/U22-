import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# 1. 設定
MODEL_PATH = 'dourohantei3.onnx'  # 新しい白線モデル
INPUT_VIDEO = 'videoplayback.mp4'
OUTPUT_VIDEO = 'output_cycling_eye.mp4'
ALPHA = 0.4  # ハイライトの半透明度

# 色の設定 (BGR形式)
COLOR_LANE_0 = [0, 255, 255]   # クラス0（例：実線/黄線）：黄色
COLOR_LANE_1 = [255, 100, 0]  # クラス1（例：破線/白線）：水色
COLOR_LINE = [0, 255, 0]       # 走行可能ライン：緑

# 2. モデルと動画の読み込み
# 【修正】taskを 'detect' (物体検出) に切り替え
model = YOLO(MODEL_PATH, task='detect')
cap = cv2.VideoCapture(INPUT_VIDEO)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, fps, (width, height))

print(f"--- Chari-Eye 走行動画解析（白線検出・物体検出版） ---")
print(f"総フレーム数: {total_frames} | 解像度: {width}x{height}")

# 3. メイン処理
for _ in tqdm(range(total_frames), desc="解析中"):
    ret, frame = cap.read()
    if not ret:
        break

    # ONNXモデルの入力サイズ(640x640)にリサイズ
    resized_frame = cv2.resize(frame, (640, 640))
    results = model(resized_frame, verbose=False)
    
    overlay = frame.copy()
    
    # 走行ラインを計算するための「左右の白線の位置」を記録する変数
    left_lanes_x = []
    right_lanes_x = []

    for result in results:
        # 【修正】masks ではなく boxes から枠のデータを取り出す
        if result.boxes is None:
            continue

        for box in result.boxes:
            # 座標、クラスID、確信度を取得
            # 640x640の座標系から元の動画サイズ(width, height)に引き戻す
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            x1 = int(x1 * width / 640)
            y1 = int(y1 * height / 640)
            x2 = int(x2 * width / 640)
            y2 = int(y2 * height / 640)
            
            cls = int(box.cls[0].item())
            score = float(box.conf[0].item())

            # 確信度が45%未満の怪しい検出はカット
            if score < 0.45:
                continue

            # クラスIDごとに色を切り替え
            color = COLOR_LANE_0 if cls == 0 else COLOR_LANE_1

            # ① 検出した白線・レーンを半透明の四角形でハイライト表示
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
            # 輪郭の線も少し強めに入れる
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # ② 画面の手前側（下半分）にある白線の横位置を記憶する
            if y2 > int(height * 0.5):
                center_x = (x1 + x2) // 2
                # 画面の左側にある白線か、右側にある白線かで分類
                if center_x < (width // 2):
                    left_lanes_x.append(center_x)
                else:
                    right_lanes_x.append(center_x)

    # 元の映像と半透明ハイライトを合成
    combined_frame = cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0)

    # ③ ★【白線ベース】自転車が走るべき安全なナビゲーションラインを計算
    # 左右にそれぞれ白線が見つかっている場合、その間をターゲットにする
    if left_lanes_x or right_lanes_x:
        # 見つかった白線の平均位置（なければ画面の端を仮定）
        avg_left = int(np.mean(left_lanes_x)) if left_lanes_x else int(width * 0.05)
        avg_right = int(np.mean(right_lanes_x)) if right_lanes_x else int(width * 0.95)
        
        # 左右の白線の幅から、日本の左側通行（キープレフト：左から30%の位置）を導き出す
        target_x = int(avg_left + (avg_right - avg_left) * 0.30)

        # 画面の目の前（下部）にAR風の誘導ドットを描く
        for h_row in range(int(height * 0.6), int(height * 0.9), 30):
            # 遠近感を出すために、奥に行くほど少し左にカーブする演出（簡易型）
            offset_x = target_x - int((height - h_row) * 0.1)
            if 0 < offset_x < width:
                cv2.circle(combined_frame, (offset_x, h_row), 8, COLOR_LINE, -1)
                cv2.circle(combined_frame, (offset_x, h_row), 16, COLOR_LINE, 2)

    # 1フレーム書き込み
    out.write(combined_frame)

# 4. 後片付け
cap.release()
out.release()
print(f"\n解析が完了しました！保存先: {OUTPUT_VIDEO}")