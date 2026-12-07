# SqLitesam ファイル構成

``` text
SqLitesam/
│
├── apps/
│   ├── __init__.py
│   ├── app.py
│   ├── models.py
│   ├── settings.py
│   ├── crud.py
│   │
│   └── services/
│       ├── __init__.py
│       ├── speed.py
│       ├── location.py
│       ├── detection.py
│       ├── gif.py
│       └── image.py
│
├── uploads/
│   ├── temp/           # 受信した写真の一時保存
│   └── processed/      # AI処理などが完了した写真
│
├── static/
│   ├── images/         # 最終的に保存・表示する写真
│   └── gifs/           # 生成したGIF
│
├── migrations/         # データベースの変更履歴
├── venv_webapp/        # Python仮想環境
├── .env                # 環境変数
└── app.sqlite          # SQLiteデータベース
```

## ファイルの役割

  ファイル・フォルダ             役割
  ------------------------------ ----------------------------------------------------
  `apps/app.py`                  Flaskの起動、URL（ルーティング）、各処理の呼び出し
  `apps/models.py`               SQLiteのテーブル定義
  `apps/settings.py`             アプリやデータベースの設定
  `apps/crud.py`                 データベースへの保存・取得・更新・削除
  `apps/services/speed.py`       停止判定
  
  `apps/services/detection.py`   AIによる標識検知
  `apps/services/gif.py`         写真からGIFを生成
  `apps/services/image.py`       写真の保存・管理
  `uploads/temp/`                受信した写真の一時保存
  `uploads/processed/`           AI処理などが完了した写真の保存
  `static/images/`               最終的に保存・表示する写真
  `static/gifs/`                 生成したGIFの保存
  `migrations/`                  データベースの変更履歴
  `venv_webapp/`                 Python仮想環境
  `.env`                         環境変数
  `app.sqlite`                   SQLiteデータベース

## 基本的な処理の流れ

1.  `app.py` で写真や位置情報などを受信する。
2.  `services/` 内の各ファイルで、画像処理・AI検知・速度計算などを行う。
3.  `crud.py` を使って、処理結果をSQLiteに保存する。
4.  必要に応じて写真をGIF化し、フロント側で表示する。

> 補足：この構成は開発時点での案です。実際のコードや保存方法に合わせて、フォルダやファイルを追加・変更してください。
