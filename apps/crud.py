from apps.extensions import db
from apps.models import Info


#==========================
#Create: データの新規更新
#==========================
def create_info(filename, timestamp=None, detection=None, speed=None, is_stopped=False):
    info = Info(filename=filename,timestamp=timestamp,detection=detection, speed=speed, is_stopped=is_stopped)
    db.session.add(info)
    db.session.commit()
    return info

#==========================
#Read: データの取得
#==========================

def get_info(info_id):
    return db.session.get(Info, info_id)

#全件取得
def get_all_info():
    return Info.query.order_by(Info.id.desc()).all()

def get_info_by_filename(filename):
    return Info.query.filter_by(filename=filename).first()

# filenameからidを取得
def get_id_by_filename(filename):
    info = Info.query.filter_by(filename=filename).first()

    if info is None:
        return None

    return info.id


# ==================================
# Update：データの更新
# ==================================

def update_info(info_id, **kwargs):
    info = get_info(info_id)

    if info is None:
        return None

    allowed_fields = {
        "filename",
        "timestamp",
        "detection",
        "speed",
        "is_stopped",
    }

    for key, value in kwargs.items():
        if key in allowed_fields:
            setattr(info, key, value)

    db.session.commit()

    return info


# ==================================
# Delete：データの削除
# ==================================

def delete_info(info_id):
    info = get_info(info_id)

    if info is None:
        return False

    db.session.delete(info)
    db.session.commit()

    return True

def all_delete_info():
    Info.query.delete()
    db.session.commit()