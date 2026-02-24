"""Flask 主应用"""

import os
import threading

from flask import (
    Flask, jsonify, render_template, request, send_file,
)

from config import UPLOAD_FOLDER, OUTPUT_FOLDER, MAX_CONTENT_LENGTH
from converter.formats import (
    get_all_extensions, get_convertible_targets, get_media_type,
)
from converter.ffmpeg_wrapper import FFmpegWrapper, FFmpegError
from converter.task_manager import TaskManager

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 确保目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 全局任务管理器
task_manager = TaskManager()


def _allowed_file(filename: str) -> bool:
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in get_all_extensions()


def _secure_filename(filename: str) -> str:
    """简单安全文件名处理"""
    import re
    import unicodedata
    filename = unicodedata.normalize('NFKD', filename)
    # 保留字母、数字、中文、点、横线、下划线
    filename = re.sub(r'[^\w\u4e00-\u9fff.\-]', '_', filename)
    return filename.strip('._') or 'unnamed'


# ─── 路由 ───────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload():
    """上传文件，返回文件信息和可转换格式"""
    if 'file' not in request.files:
        return jsonify({'error': '未选择文件'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'error': '文件名为空'}), 400

    if not _allowed_file(file.filename):
        return jsonify({'error': '不支持的文件格式'}), 400

    original_name = file.filename
    ext = original_name.rsplit('.', 1)[1].lower()
    safe_name = _secure_filename(original_name)

    # 用时间戳避免重名
    import time
    timestamp = int(time.time() * 1000)
    stored_name = f'{timestamp}_{safe_name}'
    save_path = os.path.join(UPLOAD_FOLDER, stored_name)
    file.save(save_path)

    # 获取媒体信息
    try:
        info = FFmpegWrapper.get_media_info(save_path)
        duration = float(info.get('format', {}).get('duration', 0))
        size = os.path.getsize(save_path)
    except Exception:
        duration = 0
        size = os.path.getsize(save_path)

    targets = get_convertible_targets(ext)
    media_type = get_media_type(ext)

    return jsonify({
        'filename': original_name,
        'stored_name': stored_name,
        'ext': ext,
        'media_type': media_type,
        'size': size,
        'duration': round(duration, 2),
        'targets': targets,
    })


@app.route('/api/convert', methods=['POST'])
def convert():
    """发起转换任务"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '无效请求'}), 400

    stored_name = data.get('stored_name')
    target_ext = data.get('target_ext', '').lower().strip('.')

    if not stored_name or not target_ext:
        return jsonify({'error': '参数缺失'}), 400

    source_path = os.path.join(UPLOAD_FOLDER, stored_name)
    if not os.path.isfile(source_path):
        return jsonify({'error': '源文件不存在'}), 404

    # 校验目标格式
    source_ext = stored_name.rsplit('.', 1)[1].lower() if '.' in stored_name else ''
    targets = get_convertible_targets(source_ext)
    valid_exts = {t['ext'] for t in targets}
    if target_ext not in valid_exts:
        return jsonify({'error': f'不支持转换为 {target_ext}'}), 400

    # 构建输出路径
    base_name = stored_name.rsplit('.', 1)[0]
    output_name = f'{base_name}.{target_ext}'
    output_path = os.path.join(OUTPUT_FOLDER, output_name)

    # 创建任务
    task = task_manager.create_task(
        source_filename=stored_name,
        source_path=source_path,
        target_ext=target_ext,
        output_path=output_path,
    )

    # 后台线程执行转换
    thread = threading.Thread(
        target=_run_conversion,
        args=(task.id,),
        daemon=True,
    )
    thread.start()

    return jsonify({'task_id': task.id})


def _run_conversion(task_id: str):
    """后台转换线程"""
    task = task_manager.get_task(task_id)
    if not task:
        return

    task_manager.mark_processing(task_id)

    def on_progress(pct: float):
        task_manager.update_progress(task_id, pct)

    try:
        FFmpegWrapper.convert(
            input_path=task.source_path,
            output_path=task.output_path,
            target_ext=task.target_ext,
            progress_callback=on_progress,
        )
        task_manager.mark_completed(task_id)
    except FFmpegError as e:
        task_manager.mark_failed(task_id, str(e))
    except Exception as e:
        task_manager.mark_failed(task_id, f'Unexpected error: {e}')


@app.route('/api/task/<task_id>')
def get_task(task_id: str):
    """查询任务状态"""
    task = task_manager.get_task(task_id)
    if not task:
        return jsonify({'error': '任务不存在'}), 404
    return jsonify(task.to_dict())


@app.route('/api/download/<task_id>')
def download(task_id: str):
    """下载转换结果"""
    task = task_manager.get_task(task_id)
    if not task:
        return jsonify({'error': '任务不存在'}), 404

    if task.status.value != 'completed':
        return jsonify({'error': '任务尚未完成'}), 400

    if not os.path.isfile(task.output_path):
        return jsonify({'error': '输出文件不存在'}), 404

    # 生成友好的下载文件名
    original_base = task.source_filename.rsplit('.', 1)[0]
    # 去掉时间戳前缀
    if '_' in original_base:
        original_base = original_base.split('_', 1)[1]
    download_name = f'{original_base}.{task.target_ext}'

    return send_file(
        task.output_path,
        as_attachment=True,
        download_name=download_name,
    )


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
