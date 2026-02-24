"""格式定义与校验模块"""

SUPPORTED_FORMATS = {
    'video': {
        'mp4':  {'label': 'MP4',  'mime': 'video/mp4',       'codec': 'libx264'},
        'avi':  {'label': 'AVI',  'mime': 'video/x-msvideo', 'codec': None},
        'mkv':  {'label': 'MKV',  'mime': 'video/x-matroska','codec': None},
        'mov':  {'label': 'MOV',  'mime': 'video/quicktime',  'codec': None},
        'webm': {'label': 'WebM', 'mime': 'video/webm',      'codec': 'libvpx-vp9'},
        'flv':  {'label': 'FLV',  'mime': 'video/x-flv',     'codec': 'flv'},
    },
    'audio': {
        'mp3':  {'label': 'MP3',  'mime': 'audio/mpeg',      'codec': 'libmp3lame'},
        'wav':  {'label': 'WAV',  'mime': 'audio/wav',       'codec': 'pcm_s16le'},
        'aac':  {'label': 'AAC',  'mime': 'audio/aac',       'codec': 'aac'},
        'flac': {'label': 'FLAC', 'mime': 'audio/flac',      'codec': 'flac'},
        'ogg':  {'label': 'OGG',  'mime': 'audio/ogg',       'codec': 'libvorbis'},
        'm4a':  {'label': 'M4A',  'mime': 'audio/mp4',       'codec': 'aac'},
    },
}


def get_all_extensions() -> set:
    """返回所有支持的文件扩展名"""
    exts = set()
    for fmt_group in SUPPORTED_FORMATS.values():
        exts.update(fmt_group.keys())
    return exts


def get_media_type(ext: str) -> str | None:
    """根据扩展名判断媒体类型: 'video' / 'audio' / None"""
    ext = ext.lower().lstrip('.')
    for media_type, formats in SUPPORTED_FORMATS.items():
        if ext in formats:
            return media_type
    return None


def get_convertible_targets(ext: str) -> list[dict]:
    """根据源格式扩展名，返回可转换的目标格式列表（同类别互转）"""
    ext = ext.lower().lstrip('.')
    media_type = get_media_type(ext)
    if not media_type:
        return []
    targets = []
    for fmt, info in SUPPORTED_FORMATS[media_type].items():
        if fmt != ext:
            targets.append({'ext': fmt, 'label': info['label']})
    return targets


def get_format_info(ext: str) -> dict | None:
    """获取格式详细信息"""
    ext = ext.lower().lstrip('.')
    for fmt_group in SUPPORTED_FORMATS.values():
        if ext in fmt_group:
            return fmt_group[ext]
    return None
