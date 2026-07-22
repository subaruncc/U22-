using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;
using UnityEngine.Video;

public class HomeController : MonoBehaviour
{
    public static bool shouldStartRecordingImmediately = false;

    private UIDocument uiDocument;
    private Label TimeLabel;
    private Label BatteryLabel;
    private Label LocationLabel;
    private Label WeatherLabel; // 天気Label

    private string currentWeatherText = "天気取得中...";

    private enum ScreenState { Home, Drive, Log }
    private ScreenState currentScreen = ScreenState.Home;

    // 💡 ビデオプレイヤーのコンポーネント用
    private VideoPlayer videoPlayer;
    private Slider videoSlider;
    private Label videoTimeLabel;
    private VisualElement playProgressBtn;
    private bool isDraggingSlider = false;

    private string currentLocationText = "位置情報取得中...";
    private float lastLatitude = 0f;
    private float lastLongitude = 0f;

    [SerializeField] private VisualTreeAsset homeVisualTree; 
    [SerializeField] private VisualTreeAsset driveVisualTree; 
    [SerializeField] private VisualTreeAsset logVisualTree; 

    // 💡 Open-MeteoからのJSONレスポンス用構造体
    [Serializable]
    private class OpenMeteoResponse
    {
        public CurrentWeather current_weather;
    }

    [Serializable]
    private class CurrentWeather
    {
        public float temperature; // 気温
        public int weathercode;    // 天気コード
    }

    void Start()
    {
        uiDocument = GetComponent<UIDocument>();

        videoPlayer = GetComponent<VideoPlayer>();
        if (videoPlayer == null)
        {
            videoPlayer = gameObject.AddComponent<VideoPlayer>();
        }

        StartCoroutine(StartLocationService());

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
            UpdateWeatherUI();
        }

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
        
        Button startButton = root.Q<Button>("StartButton");
        if (startButton != null)
        {
            startButton.clicked += OnStartButtonClicked;
        }

        VisualElement navDriveButton = root.Q<VisualElement>("NavDriveButton");
        VisualElement logButton = root.Q<VisualElement>("LogButton");
        VisualElement navSettingsButton = root.Q<VisualElement>("NavSettingsButton");

        logButton?.RegisterCallback<ClickEvent>(evt => OnLogButtonClicked());
        navSettingsButton?.RegisterCallback<ClickEvent>(evt => Debug.Log("設定画面へ（未実装）"));

        TimeLabel = root.Q<Label>("HomeTimeLabel");
        UpdateTime(); 

        BatteryLabel = root.Q<Label>("HomeBatteryLabel");
        UpdateBattery();

        LocationLabel = root.Q<Label>("HomeLocationLabel");
        UpdateLocationUI();

        WeatherLabel = root.Q<Label>("HomeWeatherLabel");
        UpdateWeatherUI();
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
            float batteryLevel = SystemInfo.batteryLevel;

            if (batteryLevel < 0)
            {
                BatteryLabel.text = "100%";
            }
            else
            {
                int batteryPercent = Mathf.FloorToInt(batteryLevel * 100f);
                BatteryLabel.text = $"{batteryPercent}%";
            }
        }
    }

    void UpdateWeatherUI()
    {
        if (WeatherLabel != null)
        {
            WeatherLabel.text = currentWeatherText;
        }
    }

    // 💡 GPSサービスを起動して経度・緯度を取得するコルーチン
    IEnumerator StartLocationService()
    {
#if UNITY_EDITOR
        // エディタ（PC）ではGPSが動かないためダミー座標（新潟市）で1回だけAPICallするテスト処理
        float dummyLat = 37.9161f;
        float dummyLng = 139.0364f;
        currentLocationText = "新潟県新潟市中央区（エディタ模擬）";
        StartCoroutine(FetchWeatherFromCoordinates(dummyLat, dummyLng));
        yield break;
#else
        if (!Input.location.isEnabledByUser)
        {
            currentLocationText = "位置情報がOFFです";
            yield break;
        }

        Input.location.Start(10f, 10f);

        int maxWait = 20;
        while (Input.location.status == LocationServiceStatus.Initializing && maxWait > 0)
        {
            yield return new WaitForSeconds(1);
            maxWait--;
        }

        if (maxWait < 1 || Input.location.status == LocationServiceStatus.Failed)
        {
            currentLocationText = "GPS起動エラー";
            yield break;
        }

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
                    
                    StartCoroutine(FetchAddressFromCoordinates(latitude, longitude));
                    StartCoroutine(FetchWeatherFromCoordinates(latitude, longitude));
                }
            }
            else
            {
                currentLocationText = "GPS信号を検索中...";
            }
            yield return new WaitForSeconds(5f);
        }
#endif
    }

    IEnumerator FetchAddressFromCoordinates(float lat, float lng)
    {
        string url = $"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lng}&accept-language=ja&zoom=14";

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            webRequest.SetRequestHeader("User-Agent", "Unity-ChariEye-App-Test");
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.Success)
            {
                string jsonResult = webRequest.downloadHandler.text;
                int startIdx = jsonResult.IndexOf("\"display_name\":\"");
                if (startIdx != -1)
                {
                    startIdx += "\"display_name\":\"".Length;
                    int endIdx = jsonResult.IndexOf("\"", startIdx);
                    string fullAddress = jsonResult.Substring(startIdx, endIdx - startIdx);

                    string[] parts = fullAddress.Split(',');
                    if (parts.Length >= 3)
                    {
                        currentLocationText = $"{parts[parts.Length - 3].Trim()} {parts[parts.Length - 4].Trim()}";
                    }
                    else
                    {
                        currentLocationText = parts[0];
                    }
                }
            }
            else
            {
                currentLocationText = $"北緯:{lat:F2} / 東経:{lng:F2}";
                Debug.LogWarning($"地名取得に失敗: {webRequest.error}");
            }
        }
    }

    // 💡【追加】Open-Meteo API通信を行い、天気イラスト文字と気温を取得する処理
    IEnumerator FetchWeatherFromCoordinates(float lat, float lng)
    {
        string url = $"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current_weather=true";

        using (UnityWebRequest webRequest = UnityWebRequest.Get(url))
        {
            yield return webRequest.SendWebRequest();

            if (webRequest.result == UnityWebRequest.Result.Success)
            {
                string jsonResult = webRequest.downloadHandler.text;
                OpenMeteoResponse response = JsonUtility.FromJson<OpenMeteoResponse>(jsonResult);

                if (response != null && response.current_weather != null)
                {
                    string icon = GetWeatherIcon(response.current_weather.weathercode);
                    float temp = response.current_weather.temperature;

                    // 例: "☀️ 24.5°C"
                    currentWeatherText = $"{icon} {temp:F1}°C";
                }
            }
            else
            {
                Debug.LogWarning($"天気取得に失敗: {webRequest.error}");
                currentWeatherText = "--°C";
            }
        }
    }

    // 💡 WMO天気コードを絵文字イラストに変換するヘルパー関数
    string GetWeatherIcon(int code)
    {
        return code switch
        {
            0 => "☀️",                  // 快晴
            1 or 2 or 3 => "⛅",        // 晴れ〜薄曇り
            45 or 48 => "🌫️",          // 霧
            51 or 53 or 55 or 61 or 63 or 65 => "🌧️", // 雨
            71 or 73 or 75 => "❄️",      // 雪
            95 or 96 or 99 => "⚡",      // 雷雨
            _ => "☁️"                   // くもり
        };
    }

    void UpdateLocationUI()
    {
        if (LocationLabel != null)
        {
            LocationLabel.text = currentLocationText;
        }
    }

    // --- 🚴 走行開始が押されたとき ---
    void OnStartButtonClicked()
    {
        Debug.Log("[HomeController] 走行開始 - UIを切り替えて録画を起動します");
        if (driveVisualTree != null)
        {
            currentScreen = ScreenState.Drive; 
            uiDocument.visualTreeAsset = driveVisualTree;
            SetupDriveUI(); 
            Screen.sleepTimeout = SleepTimeout.NeverSleep;

            TimeLabel = null;
            BatteryLabel = null;
            LocationLabel = null;
            WeatherLabel = null; // 💡 追加

            if (Rokuga.Instance != null)
            {
                Rokuga.Instance.StartRecordingFromHome(); 
            }
            else
            {
                Debug.LogError("Rokuga のインスタンスが見つかりません。");
            }
        }
    }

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
        if (Rokuga.Instance != null)
        {
            Rokuga.Instance.StopRecording();
        }
        else
        {
            Debug.LogWarning("[HomeController] Rokuga.Instance が見つかりません。");
        }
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
            WeatherLabel = null; // 💡 追加
            currentScreen = ScreenState.Log; 
            uiDocument.visualTreeAsset = logVisualTree; 
            
            SetupLogUI();
        }
    }

    void OnHomeBackTriggered()
    {
        if (homeVisualTree != null)
        {
            currentScreen = ScreenState.Home; 
            uiDocument.visualTreeAsset = homeVisualTree; 
            SetupHomeUI(); 
        }
    }

    void SetupLogUI()
    {
        var root = uiDocument.rootVisualElement;
        if (root == null) return;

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

        VisualElement navDriveButton = root.Q<VisualElement>("NavDriveButton");
        VisualElement navSettingsButton = root.Q<VisualElement>("NavSettingsButton");

        navDriveButton?.RegisterCallback<ClickEvent>(evt => OnHomeBackTriggered());
        navSettingsButton?.RegisterCallback<ClickEvent>(evt => Debug.Log("設定画面へ（未実装）"));

        VisualElement backBtn = root.Q<VisualElement>("BackButton");
        if (backBtn != null)
        {
            backBtn.RegisterCallback<ClickEvent>(evt => OnHomeBackTriggered());
        }
    }

    void TogglePlayPause()
    {
        if (videoPlayer == null) return;
        if (videoPlayer.isPlaying) videoPlayer.Pause();
        else videoPlayer.Play();
    }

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
