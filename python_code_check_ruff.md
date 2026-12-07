# Pythonプロジェクト全体のコードチェック方法（Ruff）

## 1. 目的

Pythonプロジェクト内のファイルをまとめて確認し、次のような問題を早めに見つける。

-   import文の順番や書式の乱れ
-   使用していない変数やimport
-   Pythonのファイル操作モードの指定ミス
-   型や構文に関する問題
-   コード品質・書き方に関する改善点

静的解析ツールは、実際にプログラムを動かさずにコードを検査する。ただし、すべての実行時エラーや処理上の不具合を発見できるわけではないため、動作テストも必要。

## 2. Ruffのインストール

仮想環境を有効にしたうえで、ターミナルから実行する。

``` bash
pip install ruff
```

## 3. よく使うコマンド

  コマンド                              内容
  ------------------------------------- ------------------------------------
  `ruff check .`                        プロジェクト全体をチェックする
  `ruff check apps/app.py`              指定したファイルだけをチェックする
  `ruff check . --fix`                  安全に自動修正できる問題を修正する
  `ruff check . --output-format=full`   エラーの詳細を表示する
  `ruff check . --diff`                 自動修正による変更差分を確認する

`--fix`
は便利だが、修正後は差分を確認する。特にデータベースのマイグレーションファイルなどは、意図しない変更がないか確認する。

## 4. 今回検出されたエラーと対処

### I001：Import block is un-sorted or un-formatted

**意味：** import文の順番や空行などがRuffのルールに合っていない。

一般的には、次の順番に整理する。

1.  Python標準ライブラリ
2.  外部ライブラリ
3.  自作モジュール

例：

修正前：

``` python
from flask import Flask, request, jsonify
from flask_migrate import Migrate
from apps.services.image import save_temp_image
import os
```

整理後：

``` python
import os

from flask import Flask, jsonify, request
from flask_migrate import Migrate

from apps.services.image import save_temp_image
```

この問題は、通常 `ruff check . --fix` で自動修正できる。

### F841：Local variable is assigned to but never used

**意味：** 変数に値を代入しているが、その後に使用していない。

例：

``` python
saved_filename = save_temp_image(photo, info_id)
```

戻り値を使わないのであれば、次のように書ける。

``` python
save_temp_image(photo, info_id)
```

ただし、後続処理でファイル名を使う予定がある場合は、変数を残して使用する。単に警告を消すためだけに代入を削除しない。

### RUF059：Unpacked variable is never used

**意味：**
関数から複数の値を受け取ったが、そのうちの変数を使用していない。

例：

``` python
analyzed_img_bytes, result_string, max_score = detect_image(image_bytes)
```

`max_score` を使用しない場合は、次のように受け取れる。

``` python
analyzed_img_bytes, result_string, _ = detect_image(image_bytes)
```

ただし、検知スコアをデータベースに保存するなど、今後使う予定があるなら削除しない。

### PLW1501：`W` is not a valid mode for `open`

**意味：** `open()` のファイルモードに無効な文字を指定している。

修正前：

``` python
with open(file_path, "W", encoding="utf-8") as file:
```

修正後：

``` python
with open(file_path, "w", encoding="utf-8") as file:
```

Pythonのファイルモードは大文字・小文字を区別する。`"w"`
は書き込みモードで、ファイルが存在する場合は内容を上書きする。

主なモード：

  モード   内容
  -------- ----------------------------------------
  `"r"`    読み込み
  `"w"`    書き込み（新規作成または上書き）
  `"a"`    末尾に追記
  `"x"`    新規作成（既存ファイルがあるとエラー）

### FURB122：Use of `file.write` in a for loop

**意味：** for文の中で `file.write()` を繰り返している。Ruffは
`writelines()` を使う書き方を提案している。

元の書き方：

``` python
for info in infos:
    file.write(
        f"{info.id}, "
        f"{info.filename}, "
        f"{info.timestamp}, "
        f"{info.detection}, "
        f"{info.speed}, "
        f"{info.is_stopped}\n"
    )
```

書き換え例：

``` python
file.writelines(
    f"{info.id}, "
    f"{info.filename}, "
    f"{info.timestamp}, "
    f"{info.detection}, "
    f"{info.speed}, "
    f"{info.is_stopped}\n"
    for info in infos
)
```

どちらも書き込み可能で、元の `file.write()`
の書き方自体が動作不良というわけではない。`writelines()`
は自動で改行を追加しないため、各行の末尾に `\n` を付ける。

## 5. 今回のチェック結果

最初のチェックでは、次の3種類の問題が見つかった。

-   I001：import文の整理
-   F841：`saved_filename` が未使用
-   RUF059：`max_score` が未使用

その後、`log.py` では次の問題も確認した。

-   PLW1501：`open()` のモードが `"W"` になっていた
-   FURB122：for文内の `file.write()` に対する改善提案

修正を進めた結果、最後のチェックでは9件すべてがI001になった。つまり、残っていたのはimport文の並び順や空行などの書式上の問題だった。

## 6. 修正後の確認手順

プロジェクトのルートディレクトリで、次の順番に実行する。

``` bash
# 1. 自動修正できる問題を修正
ruff check . --fix

# 2. プロジェクト全体を再チェック
ruff check .

# 3. Pythonファイルの構文をコンパイルチェック
python -m compileall apps

# 4. Flaskアプリの起動確認
flask --app apps.app run
```

Ruffのチェックで問題がなければ、次のように表示される。

``` text
All checks passed!
```

これは、**Ruffで有効になっているチェック項目に問題が検出されなかった**という意味であり、プログラム全体の正常動作を保証するものではない。

`compileall`
は構文エラーの確認に役立つが、データベース接続、画像処理、API通信などの実行時の動作までは確認しない。Flaskの起動確認や、各機能のテストも行う。

## 7. 開発中のチェック習慣

Pythonファイルを追加・変更したときは、定期的に次のコマンドを実行する。

``` bash
ruff check .
```

問題が見つかった場合は、内容を確認してから必要に応じて次を実行する。

``` bash
ruff check . --fix
```

自動修正後は、もう一度 `ruff check .`
を実行し、変更差分と実際の動作も確認する。

------------------------------------------------------------------------

## まとめ

今回、Ruffを使うことで、複数のPythonファイルにまたがるimport文の乱れや、未使用変数、ファイル操作の指定ミスなどを発見できた。

今後は **Ruffによる静的解析・構文チェック・実際の動作テスト**
を組み合わせて、Flaskプロジェクト全体の品質を確認する。
