using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Networking;
using System.IO;
using System.Collections;
using System;
using TMPro;

public class Rokuga : MonoBehaviour
{
    public static Rokuga Instance { get; private set; }

    [Header("Cloudflare Tunnel URL")]
    // ⚠️ ここにCloudflareから発行されたURLを入力してください
    public string serverUrl = "https://sit-vocals-publishers-offer.trycloudflare.com/api/upload";

    [Header("Camera Display (RawImage)")]
    public RawImage cameraDisplay;

    [Header("Status Text (TMP)")]
    public TextMeshProUGUI statusText;

    [Header("Save Path Text (TMP)")]
    public TextMeshProUGUI savePathText;

    [Header("AI Detection UI")]
    public TextMeshProUGUI detectionResultText;

    private WebCamTexture webCamTexture;
    private bool isRunning = false;
    private bool isRecordingVideo = false;
    private string videoSavePath;

    // Android向け解像度設定
    private int videoWidth = 640;
    private int videoHeight = 480;

    private float nextCaptureTime = 0f;
    private float captureInterval = 0.4f; // 0.4秒間隔

    // 重複処理を完全に防止するためのロックフラグ
    private bool isProcessingAI = false;

    void Awake()
    {
        if (Instance == null) Instance = this;
        else Destroy(gameObject);
    }

    void Start()
    {
        // 💡 ローカルAIエンジン(Sentis)の初期化コードはすべて不要になったため削除しました

        if (WebCamTexture.devices.Length > 0)
        {
            bool foundBackCamera = false;
            foreach (WebCamDevice device in WebCamTexture.devices)
            {
                if (!device.isFrontFacing)
                {
                    webCamTexture = new WebCamTexture(device.name, videoWidth, videoHeight, 24);
                    foundBackCamera = true;
                    break;
                }
            }

            if (!foundBackCamera)
            {
                webCamTexture = new WebCamTexture(WebCamTexture.devices[0].name, videoWidth, videoHeight, 24);
            }

            if (cameraDisplay != null) cameraDisplay.texture = webCamTexture;
        }
        else
        {
            if (statusText != null) statusText.text = "Camera Error";
            return;
        }

        StartSystem();

        if (Seni.shouldStartRecordingImmediately)
        {
            AutoStartRecording();
            Seni.shouldStartRecordingImmediately = false;
        }
    }

    private void StartSystem()
    {
        if (webCamTexture == null || isRunning) return;
        isRunning = true;
        webCamTexture.Play();

        if (statusText != null) statusText.text = "Ready";
        if (savePathText != null) savePathText.text = "";
    }

    private void AutoStartRecording()
    {
        if (isRecordingVideo) return;

        string finalTimestamp = DateTime.Now.ToString("yyyyMMdd_HHmmss");
        string baseDir = Application.persistentDataPath;
        videoSavePath = Path.Combine(baseDir, $"DriveLog_{finalTimestamp}");

        try
        {
            if (!Directory.Exists(videoSavePath))
            {
                Directory.CreateDirectory(videoSavePath);
            }
            isRecordingVideo = true;
            nextCaptureTime = Time.time;
        }
        catch (Exception ex)
        {
            Debug.LogError($"[Chari-Eye] Failed to create log directory: {ex.Message}");
            if (statusText != null) statusText.text = "Init Error";
        }
    }

    void Update()
    {
        // 録画中かつ、通信処理が現在実行中でなければ処理を行う（渋滞の完全防止）
        if (isRecordingVideo && webCamTexture != null && webCamTexture.isPlaying && !isProcessingAI)
        {
            if (Time.time >= nextCaptureTime && webCamTexture.width > 16)
            {
                isProcessingAI = true; // ロックをかける
                ExecuteAIAndSave();
                nextCaptureTime = Time.time + captureInterval;
            }
        }
    }

    // 0.4秒ごとに呼び出される通信兼保存トリガー
    private void ExecuteAIAndSave()
    {
        // 画面のカクつきを防ぎ、通信の終了を待つためにコルーチンを起動
        StartCoroutine(UploadAndSaveCoroutine());
    }

    // 【メイン処理】サーバーへ送信し、戻ってきた加工画像を名前を変えて保存する
    IEnumerator UploadAndSaveCoroutine()
    {
        // フレームの描画終了まで待機してカメラ映像を確定させる
        yield return new WaitForEndOfFrame();

        byte[] jpgBytes = null;
        string timestamp = DateTime.Now.ToString("HHmmss_fff");

        // 1. 現在のWebCamTextureからJPGバイナリを作成
        try
        {
            Texture2D snapshotTexture = new Texture2D(webCamTexture.width, webCamTexture.height, TextureFormat.RGB24, false);
            snapshotTexture.SetPixels(webCamTexture.GetPixels());
            snapshotTexture.Apply();

            jpgBytes = snapshotTexture.EncodeToJPG(70); // 画質70で軽量化
            Destroy(snapshotTexture);
        }
        catch (Exception ex)
        {
            Debug.LogError($"テクスチャ生成エラー: {ex.Message}");
            isProcessingAI = false;
            yield break;
        }

        // 2. サーバーへ送信するためのフォーム（MultipartForm）を作成
        WWWForm form = new WWWForm();
        form.AddBinaryData("file", jpgBytes, "snapshot.jpg", "image/jpeg");

        // 3. Pythonサーバー（Cloudflare TunnelのURL）へPOSTリクエスト
        using (UnityWebRequest request = UnityWebRequest.Post(serverUrl, form))
        {
            yield return request.SendWebRequest();

            if (request.result == UnityWebRequest.Result.Success)
            {
                // 4. サーバーからのカスタムヘッダー「X-Result」を受け取る ("stop" や "safe" など)
                string aiResult = request.GetResponseHeader("X-Result");

                // 5. サーバーから戻ってきた「加工済み（赤文字入り）の画像バイナリ」を取得
                byte[] analyzedImageBytes = request.downloadHandler.data;

                // 保存する際のファイル名を決定するロジック
                string finalFileName = timestamp;

                if (aiResult == "stop")
                {
                    // 「stop」と返ってきたら、ファイル名の頭に「stop_」を付与
                    finalFileName = $"stop_{timestamp}";

                    if (detectionResultText != null)
                    {
                        detectionResultText.text = "<color=red>【止まれ】検知！</color>";
                    }
                }
                else
                {
                    if (detectionResultText != null) detectionResultText.text = "安全";
                }

                // 6. 画像を端末（Androidなど）のローカルフォルダに保存
                try
                {
                    string path = Path.Combine(videoSavePath, finalFileName + ".jpg");
                    File.WriteAllBytes(path, analyzedImageBytes);
                }
                catch (Exception ex)
                {
                    Debug.LogError($"ファイルの保存に失敗: {ex.Message}");
                }
            }
            else
            {
                Debug.LogError($"サーバー通信エラー: {request.error}");
                if (detectionResultText != null) detectionResultText.text = "通信エラー";
            }
        }

        // すべての処理（通信 ＋ 保存）が終わったらロックを解除し、次の0.4秒後の処理を許可する
        isProcessingAI = false;
    }

    public void StopRecording()
    {
        if (!isRecordingVideo) return;
        isRecordingVideo = false;

        if (statusText != null) statusText.text = "<color=green>Saved Successfully!</color>";
        if (savePathText != null) savePathText.text = $"[Folder Location]\n{videoSavePath}";
    }

    public void StopSystem()
    {
        if (isRecordingVideo) StopRecording();

        isRunning = false;
        isRecordingVideo = false;

        if (webCamTexture != null && webCamTexture.isPlaying) webCamTexture.Stop();
    }

    private void OnDestroy() => StopSystem();
}