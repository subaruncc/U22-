import cv2
from ultralytics import YOLO

# モデルの読み込み
# 物体検知
model_detect = YOLO('yolo8n.pt')


# セグメンテーション用
model_seg = YOLO('yolov8n-seg.pt')

input_video = "bicycle_drive_movie.mp4"

