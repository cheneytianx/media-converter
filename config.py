import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
OUTPUT_FOLDER = os.path.join(BASE_DIR, 'outputs')

MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500MB

ALLOWED_EXTENSIONS = {
    'video': {'mp4', 'avi', 'mkv', 'mov', 'webm', 'flv'},
    'audio': {'mp3', 'wav', 'aac', 'flac', 'ogg', 'm4a'},
}

# 文件保留时间（秒），超过后自动清理
FILE_RETENTION_SECONDS = 3600
