import cv2
import numpy as np
from ultralytics import YOLO
from tqdm import tqdm

model = YOLO('dourohantei.pt')

input_video_path = 'input_cycling.mp4'
output_video_path = 'output_cycling_eye.mp4'

cap = cv2.VideoCapture(input_video_path)

fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(output_video_path, fourcc, fps, (width, height))

print(f"動画処理を開始します... 全{total_frames}フレーム")

for _ in tqdm(range(total_frames)):
    ret, frame = cap.read()
    if not ret:
        break

    results = model(frame, verbose=False)

    overlay = frame.copy()

    for result in results:
        if result.masks is not None:
            for i, mask in enumerate(result.masks.data):
                cls = int(result.boxes.cls[i])

                mask_np = mask.cpu().numpy()
                mask_np = cv2.resize(mask_np, (width, height))

                color = [255, 0, 0] if cls == 0 else[0, 0, 255]
                overlay[mask_np > 0.5] = color


    alpha = 0.5
    combined_frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)

    out.write(combined_frame)

cap.release()
out.release()
print(f"完了！保存先：{output_video_path}")