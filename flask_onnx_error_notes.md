# Flaskアプリの起動時に発生したエラーと対処法

## 1. 概要

Flaskアプリケーションを読み込む際に、複数のエラーが順番に発生した。
調査と修正を行い、最終的にONNX形式のAIモデルをOpenCVで読み込めることを確認した。

主な原因は次の3点。

1.  Pythonファイル間の循環インポート
2.  `db` インスタンスのインポート元・定義場所の不統一
3.  OpenCV 5.0.0でのONNXモデル読み込み時のネイティブクラッシュ

------------------------------------------------------------------------

## 2. 発生したエラーと対処法

### 2-1. 循環インポート（Circular Import）

#### 発生したエラー

``` text
ImportError: cannot import name 'update_info' from partially initialized module
'apps.services.image' (most likely due to a circular import)
```

#### 原因

`apps/services/image.py` が、自分自身をインポートしていた。

``` python
# image.py 内の誤った記述例
from apps.services.image import update_info
```

自分自身の初期化が完了する前に、そのモジュールから関数を読み込もうとしたためエラーになった。

その後、`update_info` のインポート先を `apps.crud`
に変更したところ、別の循環インポートが判明した。

``` text
apps/__init__.py
    ↓
apps.models
    ↓
apps.app
    ↓
apps.services.image
    ↓
apps.crud
    ↓
apps.models
```

`models.py` が `app.py` から `db` を読み込み、`app.py`
はサービスを読み込み、サービスから `crud.py`、さらに `models.py`
が読み込まれる構造になっていた。

#### 対処法

データベースインスタンスを `app.py` から独立させ、`extensions.py`
に定義する構成に変更した。

`apps/extensions.py`

``` python
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
```

`apps/models.py`

``` python
from apps.extensions import db
```

`apps/crud.py`

``` python
from apps.extensions import db
from apps.models import Info
```

`apps/app.py`

``` python
from apps.extensions import db
```

また、`apps/__init__.py`
でモデルを無条件にインポートしていた場合は、循環インポートを起こさないよう読み込み構造を整理する。

#### 学んだこと

-   モジュール同士が互いをインポートすると、循環インポートが発生することがある。
-   `models.py` から `app.py` をインポートする構造は避ける。
-   拡張機能のインスタンスは `extensions.py`
    などに分離すると管理しやすい。

------------------------------------------------------------------------

### 2-2. `db` をインポートできないエラー

#### 発生したエラー

``` text
ImportError: cannot import name 'db' from 'apps'
```

#### 原因

`crud.py` に次の記述があった。

``` python
from apps import db
```

しかし、`db` は `apps/__init__.py` ではなく、`apps/extensions.py`
に定義する構成へ変更していた。

#### 対処法

インポート元を統一した。

``` python
from apps.extensions import db
```

#### 追加で確認したこと

`app.py` では、次のように `db` を再生成しない。

``` python
# 誤り：extensions.py の db とは別のインスタンスになる
db = SQLAlchemy()
```

代わりに、`extensions.py`
からインポートした同じインスタンスを初期化する。

``` python
from apps.extensions import db

app = Flask(__name__)
app.config.from_pyfile('settings.py')

db.init_app(app)
```

#### 学んだこと

Flask-SQLAlchemyの `SQLAlchemy()`
は、アプリ全体で共有するインスタンスを一度だけ生成する。各ファイルで新しく生成せず、同じインスタンスをインポートして使用する。

------------------------------------------------------------------------

### 2-3. ONNXモデルが見つからないエラー

#### 発生したエラー

``` text
FileNotFoundError: ONNXモデルが見つかりません:
...\\SqLitesam\\hyousiki5.onnx
```

#### 原因

プログラムがプロジェクト直下の `hyousiki5.onnx`
を探していたが、実際の保存場所は次のとおりだった。

``` text
SqLitesam/
└── apps/
    └── services/
        ├── detection.py
        └── models/
            └── hyousiki5.onnx
```

#### 対処法

`detection.py` の場所を基準にして、モデルのパスを指定した。

``` python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "hyousiki5.onnx"
```

`Path(__file__).resolve().parent` は、`detection.py` が置かれている
`apps/services` を表す。

そのため、最終的なパスは `apps/services/models/hyousiki5.onnx` になる。

#### 確認方法

``` python
print("MODEL_PATH:", MODEL_PATH)
print("EXISTS:", MODEL_PATH.exists())
print("FILE SIZE:", MODEL_PATH.stat().st_size if MODEL_PATH.exists() else "Not Found")
```

`EXISTS: True` となれば、指定した場所にファイルが存在する。

------------------------------------------------------------------------

### 2-4. OpenCVでONNXモデルを読み込めないエラー

#### 発生したエラー

``` text
cv2.error: OpenCV(5.0.0) ...
Can't read ONNX file: ...
```

モデルファイルは存在し、ファイルサイズも約12.3MBだったが、次の処理でエラーになった。

``` python
net = cv2.dnn.readNetFromONNX(str(MODEL_PATH))
```

#### 最初に行った確認

ONNXライブラリをインストールした。

``` powershell
pip install onnx
```

モデルの構造を検証した。

``` powershell
python -c "import onnx; model = onnx.load('apps/services/models/hyousiki5.onnx'); onnx.checker.check_model(model); print('ONNX Model OK')"
```

結果：

``` text
ONNX Model OK
```

これにより、ONNXの構造検証には成功した。

モデル情報も確認した。

``` powershell
python -c "import onnx; m=onnx.load('apps/services/models/hyousiki5.onnx'); print('IR VERSION:', m.ir_version); print('OPSET:', [(x.domain, x.version) for x in m.opset_import])"
```

確認結果：

``` text
IR VERSION: 9
OPSET: [('', 20)]
```

#### OpenCVのバージョン確認

``` powershell
python -c "import cv2; print(cv2.__version__)"
```

結果：

``` text
5.0.0
```

#### OpenCV単体での確認

次のコマンドでは、モデルの読み込みに成功したように見える結果が得られた。

``` powershell
python -c "import cv2; net=cv2.dnn.readNetFromONNX('apps/services/models/hyousiki5.onnx'); print('OpenCV Load OK')"
```

しかし、別の読み込みテストでは `START`
の後に処理が終了し、PowerShellで次の終了コードが確認された。

``` powershell
echo $LASTEXITCODE
```

``` text
-1073741819
```

これはWindowsの例外コード
`0xC0000005`（アクセス違反）に相当する。通常のPython例外ではなく、OpenCVなどのネイティブ処理がクラッシュした可能性を示す。

#### 対処法

OpenCV 5.0.0をアンインストールし、OpenCV 4.10.0.84をインストールした。

アンインストール：

``` powershell
pip uninstall opencv-python opencv-contrib-python opencv-python-headless opencv-contrib-python-headless -y
```

インストール：

``` powershell
pip install opencv-python==4.10.0.84
```

バージョン確認：

``` powershell
python -c "import cv2; print(cv2.__version__)"
```

その後、ONNXモデルの読み込みを再確認した。

``` powershell
python -c "import cv2; net=cv2.dnn.readNetFromONNX('apps/services/models/hyousiki5.onnx'); print('OpenCV Load OK')"
```

結果として、OpenCV 4.10.0ではモデルを読み込めるようになった。

#### 学んだこと

-   ファイルが存在することと、ライブラリがファイルを正常に処理できることは別である。
-   ONNXの構造検証に成功しても、OpenCVでの読み込みが必ず成功するとは限らない。
-   ネイティブライブラリのクラッシュは、通常のPython例外とは異なる形で発生することがある。
-   ライブラリのバージョンを変更して互換性を検証することも有効な切り分け方法である。

なお、今回の結果からOpenCV
5.0.0と対象モデルの読み込み処理との相性が原因だった可能性が高いが、根本的な内部原因まで特定できたわけではない。

------------------------------------------------------------------------

## 3. 最終的に確認できた設定

### ONNXモデルのパス

``` python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "hyousiki5.onnx"
```

### データベースインスタンス

`apps/extensions.py`

``` python
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
```

`apps/app.py`

``` python
from flask import Flask
from flask_migrate import Migrate
from apps.extensions import db

app = Flask(__name__)
app.config.from_pyfile('settings.py')

db.init_app(app)
migrate = Migrate(app, db)
```

`app.py` で `db = SQLAlchemy()` を再度実行しない。

### AIモデルの読み込み

``` python
def load_model():
    global net

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"ONNXモデルが見つかりません: {MODEL_PATH}"
        )

    net = cv2.dnn.readNetFromONNX(str(MODEL_PATH))

    # CPUで動作させる
    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

    print("AIモデルの読み込みに成功しました")
```

### requirements.txtへの記録

今回動作確認できたOpenCVのバージョンを固定する。

``` text
opencv-python==4.10.0.84
```

これにより、別の環境で仮想環境を作り直す場合も、同じOpenCVのバージョンをインストールしやすくなる。

------------------------------------------------------------------------

## 4. 今後のエラー調査で意識すること

今回の経験から、エラーが発生した場合は次の順番で確認するとよい。

1.  Tracebackの最後の行を確認し、エラーの種類と発生箇所を特定する。
2.  インポートエラーなら、ファイル間の依存関係と循環インポートを確認する。
3.  ファイルが見つからない場合は、実際の保存場所と `Path`
    の組み立て方を確認する。
4.  外部ライブラリの読み込みエラーなら、ファイル自体の正常性とライブラリの対応状況を分けて調べる。
5.  通常のTracebackではなくプロセスが強制終了する場合は、ネイティブライブラリのクラッシュも疑う。
6.  一度に多くの箇所を変更せず、単体テストで原因を切り分ける。

## 5. まとめ

今回のトラブルでは、循環インポート、データベースインスタンスの管理、ONNXモデルのパス指定、OpenCVのバージョンという複数の問題に順番に対処した。

特に重要だったのは、エラーが発生した箇所だけを修正するのではなく、実行結果を確認しながら原因を一つずつ切り分けたことである。

最終的に、OpenCVを `4.10.0.84`
に変更することで、ONNXモデルを読み込めるようになった。
