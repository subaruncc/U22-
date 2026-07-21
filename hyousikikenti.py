import cv2
from ultralytics import YOLO

# ==========================================
# 1. 設定
# ==========================================
MODEL_PATH = "hyousiki5.onnx"          # 標識モデル
INPUT_IMAGE = "tomare.png"             # 入力画像
OUTPUT_IMAGE = "output_sign_result.jpg"
OUTPUT_TXT = "output_sign_result.txt"

# ==========================================
# 2. モデルと画像の読み込み
# ==========================================
model = YOLO(MODEL_PATH, task="detect")

frame = cv2.imread(INPUT_IMAGE)

if frame is None:
    print(f"エラー: {INPUT_IMAGE} が見つかりません。")
    exit()

height, width = frame.shape[:2]

print("===== Chari-Eye 標識認識 =====")

# ==========================================
# 3. AI推論
# ==========================================
resized_frame = cv2.resize(frame, (640, 640))
results = model(resized_frame, verbose=False)

BOX_COLOR = (0, 255, 0)       # 緑
TEXT_COLOR = (255, 255, 255)  # 白
FONT = cv2.FONT_HERSHEY_SIMPLEX

sign_count = 0
detected_logs = []

# ==========================================
# 4. 検出結果
# ==========================================
for result in results:

    if result.boxes is None:
        continue

    for box in result.boxes:

        score = float(box.conf[0].item())

        # 20%未満は無視
        if score < 0.20:
            continue

        sign_count += 1

        # 座標取得
        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()

        x1 = int(x1 * width / 640)
        y1 = int(y1 * height / 640)
        x2 = int(x2 * width / 640)
        y2 = int(y2 * height / 640)

        cls_id = int(box.cls[0].item())

        if cls_id in model.names:
            class_name = model.names[cls_id]
        else:
            class_name = f"Unknown({cls_id})"

        # ％表示
        confidence = score * 100

        label = f"{class_name} {confidence:.1f}%"

        print(f"検出[{sign_count}] {label}")

        detected_logs.append(
            f"{class_name},{confidence:.1f},{x1},{y1},{x2},{y2}\n"
        )

        # ===================================
        # □を描画
        # ===================================
        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            BOX_COLOR,
            3
        )

        # ===================================
        # ラベル背景
        # ===================================
        (text_w, text_h), baseline = cv2.getTextSize(
            label,
            FONT,
            0.7,
            2
        )

        cv2.rectangle(
            frame,
            (x1, y1 - text_h - 10),
            (x1 + text_w + 10, y1),
            BOX_COLOR,
            -1
        )

        # ===================================
        # ラベル表示
        # ===================================
        cv2.putText(
            frame,
            label,
            (x1 + 5, y1 - 5),
            FONT,
            0.7,
            TEXT_COLOR,
            2
        )

# ==========================================
# 5. 保存
# ==========================================
if sign_count > 0:

    cv2.imwrite(OUTPUT_IMAGE, frame)

    with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
        f.writelines(detected_logs)

    print("\n===== 認識完了 =====")
    print(f"検出数 : {sign_count}")
    print(f"画像保存 : {OUTPUT_IMAGE}")
    print(f"ログ保存 : {OUTPUT_TXT}")

else:
    print("標識は検出されませんでした。")