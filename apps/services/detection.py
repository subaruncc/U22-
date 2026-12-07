
import os
from pathlib import Path

import cv2
import numpy as np


# ONNXモデルの保存場所
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "hyousiki5.onnx"

# AIモデル
net = None


# シグモイド関数
def sigmoid(x):
    return 1 / (1 + np.exp(-x))


# ① ONNXモデルの読み込み
def load_model():
    global net

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"ONNXモデルが見つかりません: {MODEL_PATH}"
        )

    print("MODEL_PATH:", MODEL_PATH)
    print("EXISTS:", MODEL_PATH.exists())
    print("FILE SIZE:", MODEL_PATH.stat().st_size)

    print("OpenCV Version:", cv2.__version__)
    print("Current Directory:", os.getcwd())

    # ファイルをバイナリとして読み込む
    with open(MODEL_PATH, "rb") as f:
        model_data = f.read()

    print("Read Bytes:", len(model_data))

    # OpenCVにバイトデータを渡す
    net = cv2.dnn.readNetFromONNX(model_data)

    # CPUで動作させる
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

    print("AIモデルの読み込みに成功しました")


# ② 画像のAI判定と加工
def detect_image(image_bytes):
    """
    画像をAIで判定し、加工した画像と判定結果を返す。

    image_bytes : 画像のバイナリデータ

    return:
        analyzed_img_bytes : 加工済み画像
        result_string      : 検出されたクラス名、または safe
    """

    if net is None:
        raise RuntimeError("AIモデルが読み込まれていません")

    # ① 画像バイナリをOpenCV形式に変換
    file_bytes = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)

    if img is None:
        raise ValueError("画像データが不正です")

    # ② AI推論の実行
    blob = cv2.dnn.blobFromImage(
        img,
        scalefactor=1.0 / 255.0,
        size=(640, 640),
        mean=(0, 0, 0),
        swapRB=True,
        crop=False
    )
    print("----- AI推論開始 -----")
    print("画像データのサイズ:", len(image_bytes))
    print("blobの形状:", blob.shape)
    print("blobのデータ型:", blob.dtype)

    net.setInput(blob)
    print("net.setInput() 成功")
    outputs = net.forward()
    print("net.forward() 成功")

    # ③ AIの出力結果を解析
    pred = outputs[0]

    # クラス番号とクラス名
    class_names = {
        0: "crosswalk",
        1: "speedlimit",
        2: "stop",
        3: "trafficlight"
    }

    # 検出確率のしきい値
    confidence_threshold = 0.6

    # ④ クラスごとのスコアを取得
    if pred.shape[0] == 8400:
        class_scores = pred[:, 4:8]
    else:
        class_scores = pred[4:8, :].T

    # ⑤ スコアがロジットの場合は確率に変換
    if np.any((class_scores > 1.0) | (class_scores < 0.0)):
        class_scores = sigmoid(class_scores)

    # ⑥ クラスごとの最大確率を取得
    max_scores = np.max(class_scores, axis=0)

    # ⑦ 最も検出確率が高いクラスを取得
    max_score = float(np.max(max_scores))

    if max_score > confidence_threshold:

        # 最も確率が高いクラスの番号
        class_index = int(np.argmax(max_scores))

        # クラス名を取得
        result_string = class_names[class_index]

    else:
        # 何も検出されなかった場合
        result_string = "safe"

    # ⑧ AIの検出結果をログに表示
    # print(f"[AIログ] 検出結果: {result_string}")
    # print(f"[AIログ] 検出確率: {max_score * 100:.1f}%")

    # ⑨ 画像に判定結果を描画
    display_text = result_string

    if result_string == "stop":
        text_color = (0, 0, 255)
    else:
        text_color = (0, 255, 0)

    cv2.putText(
        img,
        display_text,
        (30, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        text_color,
        2
    )

    # ⑩ 加工した画像をJPEGに変換
    success, encoded_img = cv2.imencode(
        ".jpg",
        img,
        [int(cv2.IMWRITE_JPEG_QUALITY), 70]
    )

    if not success:
        raise RuntimeError("画像のJPEG変換に失敗しました")

    analyzed_img_bytes = encoded_img.tobytes()

    # ⑪ 加工画像と判定結果を返す
    return analyzed_img_bytes, result_string