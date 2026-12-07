from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, render_template, send_from_directory, url_for  
from flask_migrate import Migrate

from apps.crud import all_delete_info, create_info, update_info
from apps.extensions import db
from apps.services.detection import detect_image, load_model
from apps.services.gif import create_gif
from apps.services.image import (
    cleanup_files,
    move_to_final,
    move_to_processed,
    save_temp_image,
)
from apps.services.log import save_info_text
from apps.services.speed import is_speed_stopped

app = Flask(__name__)
app.config.from_pyfile('settings.py')
db.init_app(app)
migrate = Migrate(app, db)
# app.pyの起動時に実行
load_model()


#@app.route('/')
#def index():
#    return render_template('test.html')


@app.route('/upload', methods=['POST'])
def upload():



    #スピード初期化
    is_stopped = False
    # 写真を受け取る
    photo = request.files.get('photo')
    # 撮影日を受け取る
    shooting_date = request.form.get('shooting_date')
    # 写真のファイル名をください
    filename = request.form.get('filename')
    # スピードを取得
    speed = request.form.get('speed')


    # データの確認
    if not photo:
        
        return jsonify({'error': '写真がありません'}), 400

    if not shooting_date or not filename or not speed:

        return jsonify({'error': '必要なデータが不足しています'}), 400




    # 文字列からdatetime型に変換
    try:
        shooting_date = datetime.strptime(
            shooting_date,
            "%Y-%m-%dT%H:%M"
        )

        speed = float(speed)

    except ValueError as e:
        return jsonify({'error': f'データの形式が不正です: {e}'}), 400
    
    info = create_info(
        filename = filename,
        timestamp = shooting_date,
        detection = None,
        speed = speed,
        is_stopped = is_stopped
    )



    # idを取得
    info_id = info.id

    # 写真をバイナリデータとして取得
    image_bytes = photo.read()

    print("画像サイズ:", len(image_bytes))

    # ファイルポインタを先頭に戻す
    photo.seek(0)


    try:
        filename = save_temp_image(photo, info_id)


    except ValueError as e:

        return jsonify({'error' : str(e)}), 400


    analyzed_img_bytes, result_string = detect_image(image_bytes)



    update_info(
        info_id,
        detection = result_string
    )

    

    if result_string == "stop":
        is_stopped= is_speed_stopped(speed)

    update_info(
        info_id,
        is_stopped=is_stopped
    )

    try:
        processed_filename = move_to_processed(analyzed_img_bytes, filename)


    
    except ValueError as e:
        return jsonify({'error' : str(e)}), 400


    try:
        move_to_final(processed_filename)


    except ValueError as e:
        return jsonify({'error' : str(e)}), 400
    

    
    return jsonify({
        'message': 'データを受信しました',
        'result_string': result_string,
        'is_stopped': is_stopped
    }), 200


@app.route('/gifs/<path:filename>')
def serve_gif(filename):

    BASE_DIR = Path(__file__).resolve().parents[1]
    GIF_DIR = BASE_DIR / "static" / "gifs"

    return send_from_directory(GIF_DIR, filename)


@app.route('/start', methods=['POST'])
def start():

    BASE_DIR = Path(__file__).resolve().parents[1]

    # フォルダのパス
    IMAGES_DIR = BASE_DIR / "static" / "images"
    GIF_DIR = BASE_DIR / "static" / "gifs"

    # フォルダが存在しない場合は作成
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)

    # 画像ファイルを取得
    image_filenames = [
        str(path)
        for path in IMAGES_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in ('.jpg', '.jpeg', '.png')
    ]

    # GIFを作成
    try:
        create_gif(
            image_filenames,
            duration=500,
            loop=0
        )

    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    # GIFファイルのパスを取得
    gif_filenames = [
        str(path)
        for path in GIF_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() == '.gif'
    ]

    # ログを保存
    save_info_text()

    # データベースを初期化
    all_delete_info()

    # 一時画像・処理済み画像などを削除
    cleanup_files()

    return jsonify({
        'message': 'START処理が完了しました',
        'gif_urls': [
            url_for(
                'serve_gif',
                filename=Path(path).name
            )
            for path in gif_filenames
        ]
    }), 200
