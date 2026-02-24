/**
 * 音视频格式转换器 - 前端主逻辑
 */
(function () {
    'use strict';

    // ─── DOM Elements ───
    const $ = (sel) => document.querySelector(sel);
    const stepUpload   = $('#step-upload');
    const stepFormat   = $('#step-format');
    const stepProgress = $('#step-progress');
    const stepDone     = $('#step-done');
    const stepError    = $('#step-error');

    const uploadArea   = $('#upload-area');
    const fileInput    = $('#file-input');
    const uploadProgressWrap = $('#upload-progress-wrap');
    const uploadProgress     = $('#upload-progress');
    const uploadProgressText = $('#upload-progress-text');

    const fileInfo    = $('#file-info');
    const formatGrid  = $('#format-grid');
    const btnConvert  = $('#btn-convert');
    const btnReset    = $('#btn-reset');

    const convertProgress     = $('#convert-progress');
    const convertProgressText = $('#convert-progress-text');
    const convertStatus       = $('#convert-status');

    const doneInfo    = $('#done-info');
    const btnDownload = $('#btn-download');
    const btnAnother  = $('#btn-another');

    const errorMessage = $('#error-message');
    const btnRetry     = $('#btn-retry');

    // ─── State ───
    let uploadedFile = null;   // 上传后的文件信息
    let selectedTarget = null; // 选中的目标格式
    let pollTimer = null;

    // ─── Helpers ───
    function showStep(step) {
        [stepUpload, stepFormat, stepProgress, stepDone, stepError].forEach(
            (s) => (s.hidden = true)
        );
        step.hidden = false;
    }

    function formatSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    }

    function formatDuration(seconds) {
        if (!seconds) return '--';
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s.toString().padStart(2, '0')}`;
    }

    function resetState() {
        uploadedFile = null;
        selectedTarget = null;
        if (pollTimer) clearInterval(pollTimer);
        pollTimer = null;
        uploadProgressWrap.hidden = true;
        uploadProgress.style.width = '0%';
        fileInput.value = '';
        showStep(stepUpload);
    }

    // ─── Upload ───
    uploadArea.addEventListener('click', () => fileInput.click());

    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        if (e.dataTransfer.files.length) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', () => {
        if (fileInput.files.length) {
            handleFile(fileInput.files[0]);
        }
    });

    function handleFile(file) {
        const maxSize = 500 * 1024 * 1024;
        if (file.size > maxSize) {
            alert('文件大小超过 500MB 限制');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        uploadProgressWrap.hidden = false;
        uploadProgress.style.width = '0%';
        uploadProgressText.textContent = '上传中 0%';

        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const pct = Math.round((e.loaded / e.total) * 100);
                uploadProgress.style.width = pct + '%';
                uploadProgressText.textContent = `上传中 ${pct}%`;
            }
        });

        xhr.addEventListener('load', () => {
            if (xhr.status === 200) {
                try {
                    const data = JSON.parse(xhr.responseText);
                    uploadedFile = data;
                    showFormatStep(data);
                } catch {
                    showError('解析服务器响应失败');
                }
            } else {
                try {
                    const err = JSON.parse(xhr.responseText);
                    showError(err.error || '上传失败');
                } catch {
                    showError('上传失败 (' + xhr.status + ')');
                }
            }
        });

        xhr.addEventListener('error', () => showError('网络错误，上传失败'));
        xhr.addEventListener('timeout', () => showError('上传超时'));
        xhr.timeout = 300000; // 5min

        xhr.open('POST', '/api/upload');
        xhr.send(formData);
    }

    // ─── Format Selection ───
    function showFormatStep(data) {
        showStep(stepFormat);

        const typeLabel = data.media_type === 'video' ? '视频' : '音频';
        fileInfo.innerHTML = `
            <span><strong>文件：</strong>${data.filename}</span>
            <span><strong>类型：</strong>${typeLabel} (${data.ext.toUpperCase()})</span>
            <span><strong>大小：</strong>${formatSize(data.size)}</span>
            <span><strong>时长：</strong>${formatDuration(data.duration)}</span>
        `;

        formatGrid.innerHTML = '';
        selectedTarget = null;
        btnConvert.disabled = true;

        data.targets.forEach((t) => {
            const btn = document.createElement('button');
            btn.className = 'format-btn';
            btn.textContent = t.label;
            btn.dataset.ext = t.ext;
            btn.addEventListener('click', () => {
                formatGrid.querySelectorAll('.format-btn').forEach((b) =>
                    b.classList.remove('active')
                );
                btn.classList.add('active');
                selectedTarget = t.ext;
                btnConvert.disabled = false;
            });
            formatGrid.appendChild(btn);
        });
    }

    // ─── Convert ───
    btnConvert.addEventListener('click', startConversion);

    function startConversion() {
        if (!uploadedFile || !selectedTarget) return;

        showStep(stepProgress);
        convertProgress.style.width = '0%';
        convertProgressText.textContent = '准备中...';
        convertStatus.textContent = '';

        fetch('/api/convert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                stored_name: uploadedFile.stored_name,
                target_ext: selectedTarget,
            }),
        })
            .then((r) => r.json())
            .then((data) => {
                if (data.error) {
                    showError(data.error);
                    return;
                }
                pollProgress(data.task_id);
            })
            .catch(() => showError('发起转换请求失败'));
    }

    function pollProgress(taskId) {
        if (pollTimer) clearInterval(pollTimer);

        pollTimer = setInterval(() => {
            fetch(`/api/task/${taskId}`)
                .then((r) => r.json())
                .then((task) => {
                    if (task.error && task.status !== 'failed') {
                        // API error
                        return;
                    }

                    const pct = task.progress || 0;
                    convertProgress.style.width = pct + '%';
                    convertProgressText.textContent = `${pct.toFixed(1)}%`;

                    if (task.status === 'processing') {
                        convertStatus.textContent = '正在转换，请稍候...';
                    } else if (task.status === 'completed') {
                        clearInterval(pollTimer);
                        pollTimer = null;
                        showDone(taskId, task);
                    } else if (task.status === 'failed') {
                        clearInterval(pollTimer);
                        pollTimer = null;
                        showError(task.error || '转换失败');
                    }
                })
                .catch(() => {
                    // 网络错误，继续重试
                });
        }, 500);
    }

    // ─── Done ───
    function showDone(taskId, task) {
        showStep(stepDone);
        doneInfo.innerHTML = `
            <p>源文件：<strong>${task.source_filename}</strong></p>
            <p>目标格式：<strong>${task.target_ext.toUpperCase()}</strong></p>
        `;
        btnDownload.href = `/api/download/${taskId}`;
    }

    // ─── Error ───
    function showError(msg) {
        showStep(stepError);
        errorMessage.textContent = msg;
    }

    // ─── Reset Buttons ───
    btnReset.addEventListener('click', resetState);
    btnAnother.addEventListener('click', resetState);
    btnRetry.addEventListener('click', resetState);
})();
