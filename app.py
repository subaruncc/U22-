from flask import Flask, request, make_response
import os
import cv2
import numpy as np

app = Flask(__name__)

# --- 🤖 [準備] サーバー起動時にONNXモデルを読み込む ---
MODEL_PATH = "hyousiki5.onnx"
net = None

if not os.path.exists(MODEL_PATH):
    print(f"⚠️ エラー: {MODEL_PATH} が見つかりません！同じフォルダに配置してください。")
else:
    # OpenCVのDNNモジュールでONNXを読み込み
    net = cv2.dnn.readNetFromONNX(MODEL_PATH)
    # CPUで動作させる設定 (Android実機よりPCのCPUの方が遥かに高速です)
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    print("🤖 ONNXモデル（標識AI）の読み込みに成功しました！")

# シグモイド関数（Unity側のMathf.Exp計算を再現）
def sigmoid(x):
    return 1 / (1 + np.exp(-x))

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if net is None:
        return "AI Model not loaded", 500
        
    if 'file' not in request.files:
        return "No file part", 400
    
    file = request.files['file']
    
    # 1. Unityから届いた画像バイナリをOpenCV形式（BGR画像）にデコード
    file_bytes = np.frombuffer(file.read(), np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    if img is None:
        return "Invalid image data", 400

    # 2. 【AI推論の実行】
    # Unity側の設定(640x640)に合わせて画像をBlobデータに変換 (0~1に正規化、RGB入れ替え)
    blob = cv2.dnn.blobFromImage(img, scalefactor=1.0/255.0, size=(640, 640), mean=(0,0,0), swapRB=True, crop=False)
    net.setInput(blob)
    outputs = net.forward() # 推論実行

    # 3. 【Unityの判定ロジックを完全再現してパース】
    # outputsの形状は通常 (1, 8, 8400) または (1, 8400, 8)
    pred = outputs[0] 
    num_predictions = 8400
    stop_class_index = 2 # 止まれのインデックス
    confidence_threshold = 0.6 # Unity側と同じ0.6を適用

    # データの並び順（転置）をチェックして「止まれ」のスコア配列を抽出
    if pred.shape[0] == num_predictions:  # (8400, 8) の場合
        stop_scores = pred[:, 4 + stop_class_index]
    else:                                 # (8, 8400) の場合
        stop_scores = pred[4 + stop_class_index, :]

    # スコアがロジット（生データ）の場合はシグモイド関数で0〜1の確率に変換
    # 配列内に0未満、または1より大きい値が1つでもあればシグモイドを適用
    if np.any((stop_scores > 1.0) | (stop_scores < 0.0)):
        stop_scores = sigmoid(stop_scores)

    # 8400個の予測の中から、最も高い「止まれ」の確率を取得
    max_score = float(np.max(stop_scores))
    print(f"[AIログ] 止まれの最大確率: {max_score * 100:.1f}%")

    # 閾値（0.6）を超えているかで最終判定
    is_stop_detected = max_score > confidence_threshold

    # 4. 【分析した写真の加工】
    if is_stop_detected:
        result_string = "stop"
        display_text = f"STOP SIGN DETECTED ({max_score*100:.1f}%)"
        # 画像の上部に赤い文字で警告を描画
        cv2.putText(img, display_text, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
    else:
        result_string = "safe"
        display_text = "SAFE"
        # 画像の上部に緑の文字で安全を描画
        cv2.putText(img, display_text, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)

    # 5. 加工した画像を再びJPG（バイナリデータ）に圧縮
    _, encoded_img = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    analyzed_img_bytes = encoded_img.tobytes()

    # 6. Unityへ返すレスポンスの作成
    response = make_response(analyzed_img_bytes)
    response.headers.set('Content-Type', 'image/jpeg')
    
    # カスタムヘッダー「X-Result」に "stop" または "safe" を乗せる
    response.headers.set('X-Result', result_string)

    print(f"[Server] 判定: {result_string} ➡ 加工済みの写真を返却しました。")
    return response

if __name__ == '__main__':
    # 5000番ポートで起動
    app.run(host='0.0.0.0', port=5000)