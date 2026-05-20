import cv2
import numpy as np
from ultralytics import YOLO

# ==========================================
# 1. 設定
# ==========================================
MODEL_PATH = 'hyousiki.onnx'       # 標識モデル
INPUT_IMAGE = 'sign_test.jpg'      # 実験したい画像
OUTPUT_IMAGE = 'output_sign_result.jpg' # 結果画像の保存先
OUTPUT_TXT = 'output_sign_result.txt'   # ★結果テキストの保存先（DBの代わり）

# ==========================================
# 2. モデルと画像の読み込み
# ==========================================
model = YOLO(MODEL_PATH, task='detect')

frame = cv2.imread(INPUT_IMAGE)
if frame is None:
    print(f"エラー: 画像ファイル 『{INPUT_IMAGE}』 が見つかりません。")
    exit()

height, width = frame.shape[:2]
print(f"--- Chari-Eye 標識認識実験（スタンドアロン版） ---")

# ==========================================
# 3. AI推論の実行
# ==========================================
resized_frame = cv2.resize(frame, (640, 640))
results = model(resized_frame, verbose=False)

COLOR_BOX = [0, 255, 0]
COLOR_TEXT = [255, 255, 255]

# ==========================================
# 4. 検出結果の解析・描画・テキスト記録
# ==========================================
sign_count = 0
detected_logs = []  # テキストファイルに書き出す用のリスト

for result in results:
    if result.boxes is None:
        continue

    for box in result.boxes:
        # 元の画像サイズに座標を引き戻す
        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
        x1, y1 = int(x1 * width / 640), int(y1 * height / 640)
        x2, y2 = int(x2 * width / 640), int(y2 * height / 640)
        
        cls_id = int(box.cls[0].item())
        score = float(box.conf[0].item())

        # 確信度40%未満はカット
        if score < 0.40:
            continue

        sign_count += 1
        
        # クラス名（標識のID番号。例: '326'＝一時停止 など）
        class_name = model.names[cls_id] if cls_id in model.names else f"Unknown({cls_id})"
        label = f"ID:{class_name} ({score:.2f})"
        
        print(f"検出 [{sign_count}]: {label}")

        # ★テキストログ用に行を追加 (標識名, 確信度, 座標をカンマ区切りで記録)
        detected_logs.append(f"{class_name},{score:.2f},{x1},{y1},{x2},{y2}\n")

        # ① 画像に四角い枠を描画
        cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_BOX, 3)

        # ② 背景付きラベルテキストの描画
        (text_w, text_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(frame, (x1, y1 - text_h - 10), (x1 + text_w, y1), COLOR_BOX, -1)
        cv2.putText(frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_TEXT, 2)

# ==========================================
# 5. データの保存処理（完全ローカル完結）
# ==========================================
if sign_count > 0:
    # 1. 結果画像を保存
    cv2.imwrite(OUTPUT_IMAGE, frame)
    
    # 2. ★結果テキストファイルを保存 (DBを使わない代わりのログ保存)
    with open(OUTPUT_TXT, 'w', encoding='utf-8') as f:
        f.writelines(detected_logs)
        
    print(f"\n解析完了: {sign_count}個の標識を認識しました。")
    print(f"画像保存先: {OUTPUT_IMAGE}")
    print(f"テキスト保存先: {OUTPUT_TXT} (Unity等との連携に使えます)")
else:
    print("\n標識は検出されませんでした。")