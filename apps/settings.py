import os

basedir = os.path.dirname(os.path.abspath(__file__))

SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(
    basedir, '..', 'app.sqlite'
)

SECRET_KEY = os.urandom(10)