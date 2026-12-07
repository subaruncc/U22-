from datetime import datetime

from apps.extensions import db


class Info(db.Model):
    __tablename__ = "info"

    #写真の識別番号
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    #写真のファイル名
    filename = db.Column(db.String(255), nullable=False)

    #撮影日時
    timestamp = db.Column(db.DateTime, default=datetime.now)

    #Aiの検知結果
    detection = db.Column(db.String(100))

    # スピード
    speed = db.Column(db.Float)

    #停止したかどうか
    is_stopped = db.Column(db.Boolean, default=False)