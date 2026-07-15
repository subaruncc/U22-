/*

    /// --- 走行ログ確認画面（LogUI）のセットアップ ---
    void SetupLogUI()
    {
        var root = uiDocument.rootVisualElement;
        if (root == null) return;

        // 🛠️ 1. UIの中から「日付を表示するラベル」を見つける
        Label logDateLabel = root.Q<Label>("LogDateLabel");

        if (logDateLabel != null)
        {
            // 🛠️ 2. 動画ファイルから日付を取得する（ここでは模擬的に本日の日付を取得）
            // 将来的に、選択された動画ファイルの作成日時（File.GetCreationTimeなど）に差し替えます
            DateTime videoDateTime = GetVideoSavedDate(); 

            // 🛠️ 3. 取得した日付を「〇〇年〇月〇日」の形式にしてUIに反映！
            logDateLabel.text = videoDateTime.ToString("yyyy年M月d日");
            
            Debug.Log($"[LogUI] 走行日を更新しました: {logDateLabel.text}");
        }

        // 🛠️ 1. UIの中から「走行時間を表示するラベル」を見つける
        Label logRunTimeLabel = root.Q<Label>("LogRunTimeLabel");

        if (logRunTimeLabel != null)
        {
            // 🛠️ 2. 動画の長さ（秒）を取得する（ここでは模擬的に300秒＝5分を取得）
            // 将来的に、Unityの VideoPlayer.length などから本物の再生時間を取得して渡します
            float videoDurationSeconds = GetVideoDurationSeconds();

            // 🛠️ 3. 秒数を「分」に変換する（例: 300秒 / 60 = 5）
            // ※端数が出た場合に切り上げるか、綺麗に割るために Mathf.FloorToInt や Mathf.CeilToInt を使うと便利です
            int minutes = Mathf.FloorToInt(videoDurationSeconds / 60f);

            // 🛠️ 4. ラベルに「〇分」という形式で反映！
            logRunTimeLabel.text = $"{minutes}分";

            Debug.Log($"[LogUI] 走行時間を更新しました: {logRunTimeLabel.text}");
        }

        // 🛠️ 3. UIの中から「AI検知数を表示するラベル」を見つける
        Label logAICountLabel = root.Q<Label>("LogAICountLabel");
        if (logAICountLabel != null)
        {
            // 🛠️ 動画データと一緒に受け取る予定の count をダミー関数から取得（ここでは模擬的に12件を取得）
            int aiCount = GetVideoAICount();

            // 🛠️ ラベルに「〇〇件」という形式で反映！
            logAICountLabel.text = $"{aiCount}件";
            Debug.Log($"[LogUI] AI検知数を更新しました: {logAICountLabel.text}");
        }
        else
        {
            Debug.LogWarning("[LogUI] 警告: LogAICountLabel という名前のLabelが見つかりません。");
        }

        // 🛠️ ビデオコントロール用UIの取得
        videoSlider = root.Q<Slider>("VideoSlider");
        videoTimeLabel = root.Q<Label>("VideoTimeLabel");
        playProgressBtn = root.Q<VisualElement>("PlayProgressButton");

        // 🛠️ 再生/一時停止ボタンのクリックイベント
        if (playProgressBtn != null)
        {
            playProgressBtn.RegisterCallback<ClickEvent>(evt => TogglePlayPause());
        }

        // 🛠️ スライダーをユーザーが手動で動かしたときのイベント（シーク機能）
        if (videoSlider != null)
        {
            videoSlider.label = "";// スライダーのラベルを非表示にする
            // スライダーの値が変更されたとき
            videoSlider.RegisterValueChangedCallback(evt => {
                // ユーザーがドラッグして動かしている場合のみ動画の再生位置を変える
                if (videoPlayer.isPrepared && isDraggingSlider)
                {
                    videoPlayer.time = evt.newValue;
                }
            });

            // ドラッグ開始と終了の検知（Update処理と衝突してガタつくのを防ぐ）
            videoSlider.RegisterCallback<PointerDownEvent>(evt => isDraggingSlider = true);
            videoSlider.RegisterCallback<PointerUpEvent>(evt => isDraggingSlider = false);
        }

        // 戻るボタンの設定（既存の処理）
        VisualElement backBtn = root.Q<VisualElement>("BackButton");
        if (backBtn != null)
        {
            backBtn.RegisterCallback<ClickEvent>(evt => {
                if (homeVisualTree != null)
                {
                    currentScreen = ScreenState.Home; 
                    uiDocument.visualTreeAsset = homeVisualTree; 
                    SetupHomeUI(); 
                }
            });
        }
    }

    // 🛠️ 再生と一時停止を切り替える関数
    void TogglePlayPause()
    {
        if (videoPlayer == null) return;

        if (videoPlayer.isPlaying)
        {
            videoPlayer.Pause();
            Debug.Log("動画を一時停止しました。");
            // 💡 ここでボタンの見た目を「▶」アイコン等に変える処理を入れるとさらに良くなります
        }
        else
        {
            videoPlayer.Play();
            Debug.Log("動画を再生しました。");
            // 💡 ここでボタンの見た目を「||」アイコン等に変える処理を入れるとさらに良くなります
        }
    }

    // 🛠️ 毎フレーム動画の進行状況をUIに同期させる関数
    void UpdateVideoProgress()
    {
        if (videoPlayer == null || !videoPlayer.isPrepared) return;

        // スライダーの最大値を動画の総再生時間（秒）に合わせる
        if (videoSlider != null && !isDraggingSlider)
        {
            videoSlider.highValue = (float)videoPlayer.length;
            videoSlider.value = (float)videoPlayer.time; // 現在の再生時間をスライダーに反映
        }

        // 時間テキスト（01:23 / 05:00）の表示更新
        if (videoTimeLabel != null)
        {
            string currentTime = FormatTime(videoPlayer.time);
            string totalTime = FormatTime(videoPlayer.length);
            videoTimeLabel.text = $"{currentTime} / {totalTime}";
        }
    }

    // 秒数を「00:00」の文字列に変換するお助け関数
    string FormatTime(double timeSeconds)
    {
        int minutes = Mathf.FloorToInt((float)timeSeconds / 60f);
        int seconds = Mathf.FloorToInt((float)timeSeconds % 60f);
        return $"{minutes:D2}:{seconds:D2}";
    }
    
    // 💡動画の保存日時を取得する関数（仮実装）
    private DateTime GetVideoSavedDate()
    {
        // 現時点では、テストとして「アプリを実行している今日の日付」を返します
        // 実際の動画システムと繋ぎ込むときは、ここに「動画ファイルのパス」を渡して
        // System.IO.File.GetCreationTime(filePath) などを実行するように書き換えます
        return DateTime.Now;
    }

    // 💡動画の長さ（秒）を取得する関数（仮実装）
    private float GetVideoDurationSeconds()
    {
        // 現時点では、テストデータとして「300秒（5分）」を返します
        // 実際の動画システムと繋ぐときは、VideoPlayerコンポーネントなどから 
        // (float)videoPlayer.length を取得するようにここを書き換えます
        return 300f; 
    }

    // 💡動画に紐づくAI検知数を取得する関数（仮実装）
    private int GetVideoAICount()
    {
        // 現時点では、見本画像に合わせたテストデータとして「12」を返します
        // 将来的に動画のメタデータや、API等から引っ張ってきた count 変数をここにぶち込みます
        return 12;
    }
}
*/
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.UIElements;
using UnityEngine.Video;

public class HomeController : MonoBehaviour
{
    private UIDocument uiDocument;
    private Label TimeLabel;
    private Label BatteryLabel;
    private Label LocationLabel;

    private enum ScreenState { Home, Drive, Log }
    private ScreenState currentScreen = ScreenState.Home;

    // 💡 ビデオプレイヤーのコンポーネント用
    private VideoPlayer videoPlayer;
    private Slider videoSlider;
    private Label videoTimeLabel;
    private VisualElement playProgressBtn;
    private bool isDraggingSlider = false; // スライダーをドラッグ中かどうかのフラグ

    private string currentLocationText = "位置情報取得中...";
    //移動していないときはAPI通信を節約するために、前回の緯度経度を保持しておく
    private float lastLatitude = 0f;
    private float lastLongitude = 0f;

    [SerializeField] private VisualTreeAsset homeVisualTree; 
    [SerializeField] private VisualTreeAsset driveVisualTree; 
    [SerializeField] private VisualTreeAsset logVisualTree; 


    void Start()
    {
        uiDocument = GetComponent<UIDocument>();

        // 💡 同じオブジェクト、またはカメラなどにある VideoPlayer を取得
        videoPlayer = GetComponent<VideoPlayer>();
        if (videoPlayer == null)
        {
            // なければ自動で追加（テスト用）
            videoPlayer = gameObject.AddComponent<VideoPlayer>();
        }

        StartCoroutine(StartLocationService());

        // 画面切り替えによる OnEnable の誤作動を防ぐガード
        if (currentScreen == ScreenState.Home)
        {
            SetupHomeUI();
        }
    }

    void Update()
    {
        if (currentScreen == ScreenState.Home)
        {
            UpdateTime();
            UpdateBattery();
            UpdateLocationUI();
        }

        // 💡 ログ画面のときだけ、動画の進行状況をバーに毎フレーム反映する
        if (currentScreen == ScreenState.Log)
        {
            UpdateVideoProgress();
        }
    }

    // --- 🏠 ホーム画面のセットアップ ---
    void SetupHomeUI()
    {
        var root = uiDocument.rootVisualElement;
        if (root == null) return;
        
        // 走行開始ボタンの設定
        Button startButton = root.Q<Button>("StartButton");
        if (startButton != null)
        {
            startButton.clicked += OnStartButtonClicked;
        }

        // 🔄 【新フッター対応】各フッターボタンの取得とイベント登録
        VisualElement navDriveButton = root.Q<VisualElement>("NavDriveButton");
        VisualElement logButton = root.Q<VisualElement>("LogButton");
        VisualElement navSettingsButton = root.Q<VisualElement>("NavSettingsButton");

        // ホーム画面にいるので「走行」ボタンは何もしない、またはログ等に遷移させる設定
        logButton?.RegisterCallback<ClickEvent>(evt => OnLogButtonClicked());
        navSettingsButton?.RegisterCallback<ClickEvent>(evt => Debug.Log("設定画面へ（未実装）"));

        TimeLabel = root.Q<Label>("HomeTimeLabel");
        UpdateTime(); 

        BatteryLabel = root.Q<Label>("HomeBatteryLabel");
        UpdateBattery();

        LocationLabel = root.Q<Label>("HomeLocationLabel");
        UpdateLocationUI();
    }
    

    void UpdateTime()
    {
        if (TimeLabel != null)
        {
            TimeLabel.text = DateTime.Now.ToString("HH:mm");
        }
    }

    void UpdateBattery()
    {
        if (BatteryLabel != null)
        {
            // SystemInfo.batteryLevel は 0.0〜1.0 (例: 0.85 = 85%) で取得できる
            float batteryLevel = SystemInfo.batteryLevel;

            if (batteryLevel < 0)
            {
                // エディタ上（PC）など、残量が取得できない環境のときは「100%」か「--%」をダミー表示
                BatteryLabel.text = "100%";
            }
            else
            {
                // パーセント表記に変換（例: 0.85 -> 85）して文字列にする
                int batteryPercent = Mathf.FloorToInt(batteryLevel * 100f);
                BatteryLabel.text = $"{batteryPercent}%";
            }
        }
    }

    // 💡【追加】GPSサービスを起動して経度・緯度を取得するコルーチン
    IEnumerator StartLocationService()
    {
    #if UNITY_ANDROID || UNITY_IOS
        // ユーザーが端末の位置情報機能をONにしているかチェック
        if (!Input.location.isEnabledByUser)
        {
            currentLocationText = "位置情報がOFFです";
            yield break;
        }
    #endif

        // 位置情報サービスを開始（初期化）
        Input.location.Start(10f, 10f); // 引数は（最小更新距離メートル, 最小更新精度メートル）

        // 初期化が完了するまで最大20秒待機
        int maxWait = 20;
        while (Input.location.status == LocationServiceStatus.Initializing && maxWait > 0)
        {
            yield return new WaitForSeconds(1);
            maxWait--;
        }

        // 20秒経っても起動しなかった場合、またはエラーの場合
        if (maxWait < 1 || Input.location.status == LocationServiceStatus.Failed)
        {
            currentLocationText = "GPS起動エラー";
            yield break;
        }

        // 💡 起動に成功したら、1秒ごとにデータを監視してテキストを更新するループ
        while (true)
        {
            if (Input.location.status == LocationServiceStatus.Running)
            {
                float latitude = Input.location.lastData.latitude;
                float longitude = Input.location.lastData.longitude;
                
                if (Mathf.Abs(latitude - lastLatitude) > 0.001f || Mathf.Abs(longitude - lastLongitude) > 0.001f)
                {
                    lastLatitude = latitude;
                    lastLongitude = longitude;
                    
                    // 💡 数字の座標から地名を取得する通信関数（コルーチン）を呼び出す！
                    StartCoroutine(FetchAddressFromCoordinates(latitude, longitude));
                }
            
            }
            else
            {
                currentLocationText = "GPS信号を検索中...";
            }
            yield return new WaitForSeconds(5f); // 1秒ごとに更新
        }
    }
    // 💡【新設】無料の逆ジオコーディングAPI通信を行い、地名を取得する処理
    IEnumerator FetchAddressFromCoordinates(float lat, float lng)
    {
        // 誰でも無料で使えるOpenStreetMapの「Nominatim API」を利用（日本語指定）
        string url = $"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lng}&accept-language=ja&zoom=14";

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            // APIの利用規約（ユーザーエージェントに識別情報を入れるルール）をクリアするためのヘッダー
            webRequest.SetRequestHeader("User-Agent", "Unity-ChariEye-App-Test");

            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.Success)
            {
                string jsonResult = webRequest.downloadHandler.text;

                // 簡単な文字の切り出し（JsonUtilityのセットアップを省くための簡易抽出）
                // 本格的にやる場合はJSONパースクラスを作成しますが、まずはこれで「市区町村・都道府県」の住所をぶっこ抜きます
                int startIdx = jsonResult.IndexOf("\"display_name\":\"");
                if (startIdx != -1)
                {
                    startIdx += "\"display_name\":\"".Length;
                    int endIdx = jsonResult.IndexOf("\"", startIdx);
                    string fullAddress = jsonResult.Substring(startIdx, endIdx - startIdx);

                    // 取得できる住所は後ろの方に「日本, 〒...」と続くので、扱いやすいように「市区町村」の周辺だけを前に持ってきます
                    string[] parts = fullAddress.Split(',');
                    if (parts.Length >= 3)
                    {
                        // 例：「東京都 渋谷区」のような短い形式に整形
                        currentLocationText = $"{parts[parts.Length - 3].Trim()} {parts[parts.Length - 4].Trim()}";
                    }
                    else
                    {
                        currentLocationText = parts[0]; // 短い住所の場合
                    }
                }
            }
            else
            {
                // 通信エラー（電波がない、オフラインなど）の時は座標を代わりに表示しておくセーフティ
                currentLocationText = $"北緯:{lat:F2} / 東経:{lng:F2}";
                Debug.LogWarning($"地名取得に失敗: {webRequest.error}");
            }
        }
    }
    
    //【取得した現在地テキストをラベルに反映する関数
    void UpdateLocationUI()
    {
        if (LocationLabel != null)
        {
            // パソコン（Unityエディタ）上ではGPSが動かないため、ダミーのテキストを補助表示
    #if UNITY_EDITOR
            LocationLabel.text = "新潟県新潟市中央区（エディタ模擬）";
    #else
            LocationLabel.text = currentLocationText;
    #endif
        }
    }

    // --- 🚴 走行開始が押されたとき ---
    void OnStartButtonClicked()
    {
        if (driveVisualTree != null)
        {
            TimeLabel = null;
            BatteryLabel = null;
            LocationLabel = null;
            currentScreen = ScreenState.Drive; 
            uiDocument.visualTreeAsset = driveVisualTree;
            SetupDriveUI();
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
        }
    }

    // --- 🚴 走行中（DriveUI）画面のセットアップ ---
    void SetupDriveUI()
    {
        var root = uiDocument.rootVisualElement;
        Button stopButton = root.Q<Button>("StopButton");
        if (stopButton != null)
        {
            stopButton.clicked += OnStopButtonClicked;
        }
    }

    // --- 🛑 録画終了が押されたとき ---
    void OnStopButtonClicked()
    {
        if (homeVisualTree != null)
        {
            currentScreen = ScreenState.Home; 
            uiDocument.visualTreeAsset = homeVisualTree;
            SetupHomeUI();
            Screen.sleepTimeout = SleepTimeout.SystemSetting;
        }
    }

    // --- 📊 ログ確認（またはフッターのログボタン）が押されたとき ---
    void OnLogButtonClicked()
    {
        if (logVisualTree != null)
        {
            TimeLabel = null; 
            BatteryLabel = null;
            LocationLabel = null;
            currentScreen = ScreenState.Log; 
            uiDocument.visualTreeAsset = logVisualTree; 
            
            // LogUIの初期化とボタン登録処理を呼び出す
            SetupLogUI();
        }
    }

    // --- 🏠 フッターの走行ボタン等でホームに戻るとき ---
    void OnHomeBackTriggered()
    {
        if (homeVisualTree != null)
        {
            currentScreen = ScreenState.Home; 
            uiDocument.visualTreeAsset = homeVisualTree; 
            SetupHomeUI(); 
        }
    }

    /// --- 📊 走行ログ確認画面（LogUI）のセットアップ ---
    void SetupLogUI()
    {
        var root = uiDocument.rootVisualElement;
        if (root == null) return;

        // 🛠️ 1. 各種データの反映（既存のロジックをそのまま維持）
        Label logDateLabel = root.Q<Label>("LogDateLabel");
        if (logDateLabel != null)
        {
            DateTime videoDateTime = GetVideoSavedDate(); 
            logDateLabel.text = videoDateTime.ToString("yyyy年M月d日");
        }

        Label logRunTimeLabel = root.Q<Label>("LogRunTimeLabel");
        if (logRunTimeLabel != null)
        {
            float videoDurationSeconds = GetVideoDurationSeconds();
            int minutes = Mathf.FloorToInt(videoDurationSeconds / 60f);
            logRunTimeLabel.text = $"{minutes}分";
        }

        Label logAICountLabel = root.Q<Label>("LogAICountLabel");
        if (logAICountLabel != null)
        {
            int aiCount = GetVideoAICount();
            logAICountLabel.text = $"{aiCount}件";
        }

        // ビデオコントロール用UIの取得
        videoSlider = root.Q<Slider>("VideoSlider");
        videoTimeLabel = root.Q<Label>("VideoTimeLabel");
        playProgressBtn = root.Q<VisualElement>("PlayProgressButton");

        if (playProgressBtn != null)
        {
            playProgressBtn.RegisterCallback<ClickEvent>(evt => TogglePlayPause());
        }

        if (videoSlider != null)
        {
            videoSlider.label = "";
            videoSlider.RegisterValueChangedCallback(evt => {
                if (videoPlayer.isPrepared && isDraggingSlider)
                {
                    videoPlayer.time = evt.newValue;
                }
            });
            videoSlider.RegisterCallback<PointerDownEvent>(evt => isDraggingSlider = true);
            videoSlider.RegisterCallback<PointerUpEvent>(evt => isDraggingSlider = false);
        }

        // 🔄 【新フッター対応】ログ画面側のフッターボタンにもイベントを仕込む
        VisualElement navDriveButton = root.Q<VisualElement>("NavDriveButton");
        VisualElement navSettingsButton = root.Q<VisualElement>("NavSettingsButton");

        // ログ画面にいるときに「走行」ボタンを押したらホーム画面に戻す
        navDriveButton?.RegisterCallback<ClickEvent>(evt => OnHomeBackTriggered());
        navSettingsButton?.RegisterCallback<ClickEvent>(evt => Debug.Log("設定画面へ（未実装）"));

        // 左上の戻るボタン（既存の処理も予備として残す）
        VisualElement backBtn = root.Q<VisualElement>("BackButton");
        if (backBtn != null)
        {
            backBtn.RegisterCallback<ClickEvent>(evt => OnHomeBackTriggered());
        }
    }

    // 🛠️ 再生と一時停止を切り替える関数（変更なし）
    void TogglePlayPause()
    {
        if (videoPlayer == null) return;
        if (videoPlayer.isPlaying) videoPlayer.Pause();
        else videoPlayer.Play();
    }

    // 🛠️ 毎フレーム動画の進行状況をUIに同期させる関数（変更なし）
    void UpdateVideoProgress()
    {
        if (videoPlayer == null || !videoPlayer.isPrepared) return;
        if (videoSlider != null && !isDraggingSlider)
        {
            videoSlider.highValue = (float)videoPlayer.length;
            videoSlider.value = (float)videoPlayer.time;
        }
        if (videoTimeLabel != null)
        {
            videoTimeLabel.text = $"{FormatTime(videoPlayer.time)} / {FormatTime(videoPlayer.length)}";
        }
    }

    string FormatTime(double timeSeconds)
    {
        int minutes = Mathf.FloorToInt((float)timeSeconds / 60f);
        int seconds = Mathf.FloorToInt((float)timeSeconds % 60f);
        return $"{minutes:D2}:{seconds:D2}";
    }
    
    private DateTime GetVideoSavedDate() => DateTime.Now;
    private float GetVideoDurationSeconds() => 300f; 
    private int GetVideoAICount() => 12;
}

