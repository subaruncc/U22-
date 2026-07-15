using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Networking;
using System.IO;
using System.Collections;
using System;

public class Rokuga : MonoBehaviour
{
    // 他のスクリプトから簡単にアクセスできるようにするための設定（シングルトン）
    public static Rokuga Instance { get; private set; }

    [Header("Cloudflare Tunnel URL")]
    // ⚠️ AI解析を行う外部サーバーの送信先URL（環境に応じて書き換える）
    public string serverUrl = "https://button-extra-segment-now.trycloudflare.com/api/upload";

    [Header("Camera Display (RawImage)")]
    // カメラの映像を画面に映し出すためのUnityの画面パーツ
    public RawImage cameraDisplay;

    private WebCamTexture webCamTexture;   // スマホ等のカメラ映像を扱うUnityの機能
    private bool isRunning = false;          // カメラシステム自体が動いているかのフラグ
    private bool isRecordingVideo = false;   // 【重要】現在「録画中」であるかを表すフラグ
    private string videoSavePath;            // 撮影した画像を保存するフォルダの場所（パス）

    // Android端末の負荷を下げるための、推奨されるカメラ解像度設定
    private int videoWidth = 640;
    private int videoHeight = 480;

    private float nextCaptureTime = 0f;
    private float captureInterval = 0.4f; // ★0.4秒ごとに1回、画像を切り出してサーバーに送る間隔

    // 【渋滞防止策】サーバー通信中に次の通信が重なってアプリが固まるのを防ぐためのロックフラグ
    private bool isProcessingAI = false;

    void Awake()
    {
        // プロジェクト内でこの「Rokuga」が2つ作られないように守るお決まりの処理
        if (Instance == null) Instance = this;
        else Destroy(gameObject);
    }

    void Start()
    {
        // --- 📷 使用可能なカメラデバイスの準備 ---
        if (WebCamTexture.devices.Length > 0)
        {
            bool foundBackCamera = false;
            // スマホの「背面カメラ（isFrontFacingではないもの）」を優先的に探すループ
            foreach (WebCamDevice device in WebCamTexture.devices)
            {
                if (!device.isFrontFacing)
                {
                    webCamTexture = new WebCamTexture(device.name, videoWidth, videoHeight, 24);
                    foundBackCamera = true;
                    break;
                }
            }

            // もし背面カメラがなければ、最初に見つかったカメラ（インカメラなど）を使う
            if (!foundBackCamera)
            {
                webCamTexture = new WebCamTexture(WebCamTexture.devices[0].name, videoWidth, videoHeight, 24);
            }

            // 画面のRawImageパーツに、カメラの映像を流し込む設定
            if (cameraDisplay != null) cameraDisplay.texture = webCamTexture;
        }
        else
        {
            Debug.LogError("[Rokuga] Camera Error: カメラデバイスが見つかりません。");
            return;
        }

        // カメラ映像の再生を開始する
        StartSystem();

        // --- 🚴 UI側から「すぐ録画して！」のデータが渡されていた場合の処理 ---
        if (Seni.shouldStartRecordingImmediately)
        {
            AutoStartRecording();                // 自動録画スタート
            Seni.shouldStartRecordingImmediately = false; // フラグをリセットして次回に備える
        }
    }

    // カメラの起動処理
    private void StartSystem()
    {
        if (webCamTexture == null || isRunning) return;
        isRunning = true;
        webCamTexture.Play(); // カメラ映像の再生スタート

        Debug.Log("[Rokuga] System Status: Ready");
    }

    // 録画（保存用フォルダの作成）を自動で開始するメソッド
    private void AutoStartRecording()
    {
        if (isRecordingVideo) return; // すでに録画中なら何もしない

        // 「年年月月日時時分分秒秒」の形でフォルダ名に使う文字を作る
        string finalTimestamp = DateTime.Now.ToString("yyyyMMdd_HHmmss");
        // アプリごとに安全に書き込める端末内の隠しフォルダの場所を取得
        string baseDir = Application.persistentDataPath;
        // 今回の走行データを保存するための専用フォルダのフルパスを決定
        videoSavePath = Path.Combine(baseDir, $"DriveLog_{finalTimestamp}");

        try
        {
            // 指定した名前のフォルダが端末内にまだ無ければ、新しく作成する
            if (!Directory.Exists(videoSavePath))
            {
                Directory.CreateDirectory(videoSavePath);
            }
            isRecordingVideo = true; // 録画中フラグをONにする！
            nextCaptureTime = Time.time;
            Debug.Log($"[Rokuga] Recording Started. Save Path: {videoSavePath}");
        }
        catch (Exception ex)
        {
            Debug.LogError($"[Rokuga] Init Error (Failed to create log directory): {ex.Message}");
        }
    }

    void Update()
    {
        // 以下の条件がすべて揃っているときだけ、定期処理を行う
        // ①現在録画中である
        // ②カメラが正常に動いて再生中である
        // ③【超重要】前回のAI通信がまだ終わっていない（通信渋滞していない）状態である
        if (isRecordingVideo && webCamTexture != null && webCamTexture.isPlaying && !isProcessingAI)
        {
            // 前回の撮影から0.4秒以上が経過しているかチェック
            if (Time.time >= nextCaptureTime && webCamTexture.width > 16)
            {
                isProcessingAI = true; // 🚧 ここでロックをかけ、通信が終わるまで次の撮影を禁止する
                ExecuteAIAndSave();   // 通信と保存のメイン処理へ
                nextCaptureTime = Time.time + captureInterval; // 次回実行する時間を0.4秒後に設定
            }
        }
    }

    // コルーチン（一時停止しながら裏で非同期に動く処理）を起動するためのトリガー
    private void ExecuteAIAndSave()
    {
        // 通信の待ち時間でゲーム画面全体がカクつくのを防ぐため、コルーチンとして実行
        StartCoroutine(UploadAndSaveCoroutine());
    }

    // 🔴【このアプリの心臓部】サーバーへ画像を送り、返ってきた加工画像を端末に保存する処理
    IEnumerator UploadAndSaveCoroutine()
    {
        // Unityが画面の絵を描き終わる一瞬のタイミングを待って、カメラ映像をバッチリ確定させる
        yield return new WaitForEndOfFrame();

        byte[] jpgBytes = null;
        // 画像ファイル名につける用の「時分秒_ミリ秒」の文字を作る
        string timestamp = DateTime.Now.ToString("HHmmss_fff");

        // --- 🛠️ 1. 動いているカメラ映像から「写真（JPG）」を作る処理 ---
        try
        {
            Texture2D snapshotTexture = new Texture2D(webCamTexture.width, webCamTexture.height, TextureFormat.RGB24, false);
            snapshotTexture.SetPixels(webCamTexture.GetPixels()); // カメラのピクセルデータをコピー
            snapshotTexture.Apply();

            // 通信速度を上げるため、画質を「70%」に少しだけ落として超軽量なJPGデータに変換
            jpgBytes = snapshotTexture.EncodeToJPG(70);
            Destroy(snapshotTexture); // 使い終わったメモリ上のテクスチャを即座に破棄して節約
        }
        catch (Exception ex)
        {
            Debug.LogError($"[Rokuga] テクスチャ生成エラー: {ex.Message}");
            isProcessingAI = false; // エラーが起きたらロックを解除してあげる
            yield break;
        }

        // --- 🌐 2. ネットの海を渡らせるための「送信フォーム」を作成 ---
        WWWForm form = new WWWForm();
        // 作成したJPGデータを「file」という名前をつけてフォームに入れる
        form.AddBinaryData("file", jpgBytes, "snapshot.jpg", "image/jpeg");

        // --- 🚀 3. Pythonサーバー（Cloudflare）へ向けて送信開始！ ---
        using (UnityWebRequest request = UnityWebRequest.Post(serverUrl, form))
        {
            // サーバーから返事が返ってくるまで、ここの行で裏でジッと待機する（画面はフリーズしません）
            yield return request.SendWebRequest();

            // 無事にサーバーと通信が成功した場合の処理
            if (request.result == UnityWebRequest.Result.Success)
            {
                // 🛑 4. サーバーが仕込んできた「AIの判定結果（X-Resultヘッダー）」を読み取る
                string aiResult = request.GetResponseHeader("X-Result");

                // 🖼️ 5. サーバーから送り返されてきた「検出枠（赤線）などが書き込まれた加工済みの画像データ」を取得
                byte[] analyzedImageBytes = request.downloadHandler.data;

                // 保存する際のファイル名の基本形（時分秒_ミリ秒）
                string finalFileName = timestamp;

                // もしAIの判定結果が「stop（止まれの標識あり）」だった場合
                if (aiResult == "stop")
                {
                    // 後から証拠として見つけやすいように、ファイル名の頭に「stop_」をくっつける！
                    finalFileName = $"stop_{timestamp}";
                    Debug.LogWarning("[Rokuga] AI Detection: 【止まれ】検知！");
                }
                else
                {
                    Debug.Log("[Rokuga] AI Detection: 安全");
                }

                // --- 💾 6. 加工された画像をスマホのローカルフォルダに保存する ---
                try
                {
                    // 保存先フォルダの中に「ファイル名.jpg」のパスを組み立てる
                    string path = Path.Combine(videoSavePath, finalFileName + ".jpg");
                    // 端末にバイトデータを画像ファイルとして書き出す
                    File.WriteAllBytes(path, analyzedImageBytes);
                }
                catch (Exception ex)
                {
                    Debug.LogError($"[Rokuga] ファイルの保存に失敗: {ex.Message}");
                }
            }
            // 通信に失敗（ネット障害やサーバーダウンなど）した場合の処理
            else
            {
                Debug.LogError($"[Rokuga] サーバー通信エラー: {request.error}");
                Debug.LogError("[Rokuga] AI Detection: 通信エラー");
            }
        }

        // 🔓 すべての「送信 ➔ 判定 ➔ 保存」が終わったのでロックを解除！
        // これにより、次の0.4秒後にUpdate関数が新しい撮影を行うことを許可します。
        isProcessingAI = false;
    }

    // 録画のみを終了するメソッド（あなたの想定の「録画終了ボタンが押されたとき」に呼び出す）
    public void StopRecording()
    {
        if (!isRecordingVideo) return; // すでに止まっているなら何もしない
        isRecordingVideo = false;      // 録画中フラグをOFFにして定期撮影を止める

        Debug.Log("[Rokuga] Saved Successfully!");
        Debug.Log($"[Rokuga] Folder Location: {videoSavePath}");
    }

    // カメラシステムも含めて、完全にすべてをシャットダウンするメソッド
    public void StopSystem()
    {
        // もし録画中なら、先に録画を安全に終了させる
        if (isRecordingVideo) StopRecording();

        isRunning = false;
        isRecordingVideo = false;

        // カメラが動きっぱなしなら、カメラを止めてバッテリー消費を防ぐ
        if (webCamTexture != null && webCamTexture.isPlaying) webCamTexture.Stop();
    }

    // このスクリプト（またはシーン）が破棄されたときに、自動でシステムを安全に停止させる保険の処理
    private void OnDestroy() => StopSystem();
}