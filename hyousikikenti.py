import cv2
from ultralytics import YOLO

# ==========================================
# 1. 設定
# ==========================================
MODEL_PATH = "hyousiki5.onnx"
INPUT_VIDEO = "Video.806307560.465097_6983.mp4"
OUTPUT_VIDEO = "output_sign_result.mp4"
OUTPUT_TXT = "output_sign_result.txt"


# ==========================================
# 2. モデル・動画読み込み
# ==========================================
model = YOLO(MODEL_PATH, task="detect")

# クラス一覧を表示
print("検出可能なクラス:")
print(model.names)

cap = cv2.VideoCapture(INPUT_VIDEO)

if not cap.isOpened():
    print(f"エラー: {INPUT_VIDEO} が開けません。")
    exit()

# 動画情報取得
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
fps = cap.get(cv2.CAP_PROP_FPS)

# 出力動画
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
writer = cv2.VideoWriter(
    OUTPUT_VIDEO,
    fourcc,
    fps,
    (width, height)
)

BOX_COLOR = (0, 255, 0)
TEXT_COLOR = (255, 255, 255)
FONT = cv2.FONT_HERSHEY_SIMPLEX

detected_logs = []
frame_num = 0
sign_count = 0

print("===== Chari-Eye 標識認識開始 =====")

# ==========================================
# 3. 動画処理
# ==========================================
while cap.isOpened():

    ret, frame = cap.read()

    if not ret:
        break

    frame_num += 1

    resized = cv2.resize(frame, (640, 640))

    results = model(resized, verbose=False)

    for result in results:

        if result.boxes is None:
            continue

        for box in result.boxes:

            score = float(box.conf[0].item())

            if score < 0.60:
                continue

            sign_count += 1

            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()

            x1 = int(x1 * width / 640)
            y1 = int(y1 * height / 640)
            x2 = int(x2 * width / 640)
            y2 = int(y2 * height / 640)

            cls_id = int(box.cls[0].item())

            # ===================================
            # stop標識(ID:2)以外は無視
            # ===================================
            if cls_id != 2:
                continue

            class_name = model.names.get(cls_id, f"Unknown({cls_id})")

            confidence = score * 100

            label = f"{class_name} {confidence:.1f}%"

            print(f"Frame {frame_num}: {label}")

            detected_logs.append(
                f"{frame_num},{class_name},{confidence:.1f},{x1},{y1},{x2},{y2}\n"
            )

            # □を描画
            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                BOX_COLOR,
                3
            )

            # ラベル背景
            (tw, th), _ = cv2.getTextSize(
                label,
                FONT,
                0.7,
                2
            )

            cv2.rectangle(
                frame,
                (x1, y1 - th - 10),
                (x1 + tw + 10, y1),
                BOX_COLOR,
                -1
            )

            # ラベル表示
            cv2.putText(
                frame,
                label,
                (x1 + 5, y1 - 5),
                FONT,
                0.7,
                TEXT_COLOR,
                2
            )

    # 出力動画へ保存
    writer.write(frame)

    # 画面表示
    cv2.imshow("Chari-Eye", frame)

    # qキーで終了
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# ==========================================
# 4. 保存
# ==========================================
cap.release()
writer.release()
cv2.destroyAllWindows()

with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
    f.writelines(detected_logs)

print("\n===== 認識完了 =====")
print(f"総検出数 : {sign_count}")
print(f"動画保存 : {OUTPUT_VIDEO}")
print(f"ログ保存 : {OUTPUT_TXT}")