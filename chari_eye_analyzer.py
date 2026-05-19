import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

# .ptではなく .onnx を読み込むように指定
# task='segment' を明示すると確実です
model = YOLO('dourohantei2.onnx', task='segment')

input_video_path = 'videoplayback.mp4'
output_video_path = 'output_cycling_eye.mp4'

cap = cv2.VideoCapture(input_video_path)

# 動画情報の取得
fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))   # 修正：WIDTHを取得
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

# コーデック設定
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))

print(f"動画処理を開始します... 全{total_frames}フレーム")

for _ in tqdm(range(total_frames)):
    ret, frame = cap.read()
    if not ret:
        break

    # ONNXモデルで推論
    results = model(frame, verbose=False)

    overlay = frame.copy()

    for result in results:
        if result.masks is not None:
            # マスクデータを取得
            for i, mask in enumerate(result.masks.data):
                cls = int(result.boxes.cls[i])

                # CPUに転送してnumpyに変換
                mask_np = mask.cpu().numpy()
                # 動画の元のサイズ(width, height)に合わせてリサイズ
                mask_np = cv2.resize(mask_np, (width, height))

                # 色設定 (0: road -> 青, 1: sidewalk -> 赤)
                color = [255, 0, 0] if cls == 0 else [0, 0, 255]
                
                # 0.5以上の確率の部分を塗りつぶし
                overlay[mask_np > 0.5] = color

    # 透明度を設定して合成
    alpha = 0.5
    combined_frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)

    out.write(combined_frame)

cap.release()
out.release()
print(f"完了！保存先：{output_video_path}")