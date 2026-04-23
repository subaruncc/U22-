Chari-Eye プログラム詳細設計仕様書

1. ソフトウェアアーキテクチャ

本アプリは、UIとビジネスロジックを担当する Flutter(Dart)、重い画像解析を行う C++/TFLite、および3D描画を行う Unity(C#) のハイブリッド構成とする。

2. モジュール構成 (Module Structure)

2.1 UI/App Logic (Flutter)

NavigationService: Google Maps APIと連携し、経路探索とGPS位置情報の監視を行う。

HapticService: 状況に応じたバイブレーションパターンの生成と実行を行う。

TripManager: 走行開始から終了までのライフサイクル管理、ログの蓄積を行う。

2.2 AI Engine (TensorFlow Lite / Platform Channel)

ImageProcessor: カメラストリームをAIモデルの入力サイズ（640x640等）にリサイズ・正規化する。

InferenceEngine: YOLOv8 (標識/車両) および DeepLabV3+ (道路領域) の推論を実行。

EventDetector: 推論結果と走行状況（位置・速度）を照合し、違反や接近を判定する。

2.3 AR Replay (Unity)

MapGenerator: Flutterから渡されたGPSログ（JSON）を元に、3D空間に走行ルートを生成。

AnnotationSystem: ログに含まれる違反イベント地点に、警告アイコンを配置。

3. 主要アルゴリズム・ロジック

3.1 非注視型判定ループ (Non-Gaze Detection Loop)

毎秒 15〜30回実行されるメインループの処理フロー。

1. Camera Frame 取得
2. [AI推論] 物体検出 (標識・信号・歩行者)
3. [AI推論] 領域セグメンテーション (車道・歩道・白線)
4. 状況判定:
   IF 標識 == "止まれ" AND 自車速度 > 5km/h AND 標識距離 < 5m:
     -> TRIGGER: 振動(パターン: 連続強)
   IF 自車位置 == "右側通行" AND 走行継続時間 > 2s:
     -> TRIGGER: 振動(パターン: 短-短-長)
5. ログ記録: 判定結果、座標、現在時刻をメモリに保持


3.2 触覚フィードバック優先度制御 (Haptic Priority Queue)

複数の事象が重なった場合、最も重要な情報を優先する。

事象タイプ

優先度

重複時の処理

逆走警告 (緊急)

1 (最高)

他の振動をキャンセルして即実行

一時停止警告

2

実行中のナビ振動を中断

ナビゲーション指示

3

警告がない場合のみ実行

スコア加点通知

4

落ち着いたタイミングで実行

3.3 走行後スコアリング計算

TripManager が終了時に実行する計算式。

double calculateFinalScore(List<TripEvent> events) {
  double score = 100.0;
  for (var event in events) {
    switch (event.type) {
      case EventType.stopSignIgnored: score -= 15.0; break;
      case EventType.wrongWayDriving: score -= 10.0; break;
      case EventType.sidewalkSpeeding: score -= 5.0; break;
      case EventType.redLightViolation: score -= 20.0; break;
    }
  }
  return score.clamp(0.0, 100.0);
}


4. データ構造 (Data Models)

4.1 TripLog (Firestore 保存形式)

{
  "trip_id": "string",
  "user_id": "string",
  "start_time": "timestamp",
  "end_time": "timestamp",
  "score": "float",
  "total_distance": "float",
  "route_points": [
    {"lat": "float", "lng": "float", "alt": "float", "ts": "long"}
  ],
  "violations": [
    {"type": "string", "lat": "float", "lng": "float", "severity": "int"}
  ]
}


5. UI/UX 画面仕様（プログラム制御）

5.1 走行モード (Driving Screen)

状態A (静止時): 地図、目的地、開始ボタンを表示。

状態B (走行中: Speed > 5km/h):

Overlay を表示し、画面全体を黒(#000000)にする。

CPU負荷を減らすため地図のレンダリングを停止。

中央に「走行中：前方に集中してください」のテキストを微発光(Opacity 0.3)で表示。

5.2 振り返りARモード (AR Mode)

Input: TripLog オブジェクト。

Logic:

ARPlaneManager で床面を検知。

LineRenderer で走行軌跡を描画。

違反地点には Instantiate で警告プレハブを生成。

6. エラーハンドリング

GPSロスト: 最後に取得した位置を保持し、3秒以上更新がない場合は「GPS信号が弱いです」と音声通知。

AI過負荷: デバイス温度が40度を超えた場合、InferenceEngine の解析頻度を半分に落とし、通知の即時性を優先する。