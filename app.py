# app.py
import os
from flask import Flask, render_template_string, request, send_from_directory, jsonify
from flask_socketio import SocketIO, emit

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10000000)

# 파일이 저장될 폴더 설정
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

html = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ClipSync ⚡</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <style>
        body { padding: 20px; font-family: sans-serif; background-color: #f9f9f9; }
        .container { max-width: 1000px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        h2, h3 { color: #333; }
        textarea { width: 100%; box-sizing: border-box; font-size: 16px; padding: 15px; border-radius: 8px; border: 1px solid #ccc; margin-bottom: 20px; }
        
        /* 갤러리 스타일 */
        #gallery { display: flex; flex-wrap: wrap; gap: 15px; padding: 20px; border: 2px dashed #ccc; border-radius: 8px; background: #fafafa; margin-bottom: 20px;}
        .image-card { position: relative; width: 200px; border: 1px solid #ddd; border-radius: 8px; padding: 8px; background: #fff; }
        .image-card img { width: 100%; height: auto; border-radius: 4px; display: block; }
        
        /* 파일 리스트 스타일 */
        #fileSection { padding: 20px; border: 2px dashed #4CAF50; border-radius: 8px; background: #f1f8e9; }
        .file-item { display: flex; justify-content: space-between; align-items: center; padding: 10px; background: white; border: 1px solid #ddd; border-radius: 6px; margin-top: 10px; }
        .file-item a { text-decoration: none; color: #1976D2; font-weight: bold; }
        .file-item a:hover { text-decoration: underline; }
        
        button { cursor: pointer; border: none; border-radius: 4px; padding: 5px 10px; font-weight: bold; }
        .delete-btn { background: rgba(255, 0, 0, 0.7); color: white; }
        .delete-btn:hover { background: rgba(255, 0, 0, 1); }
        .upload-btn { background: #4CAF50; color: white; padding: 10px 15px; font-size: 14px; margin-left: 10px; }
    </style>
</head>
<body>
    <div class="container">
        <h2>ClipSync ⚡</h2>
        <p>텍스트를 입력하거나, 이미지를 복사+붙여넣기(Ctrl+V) 하세요.</p>
        
        <textarea id="textBox" rows="8"></textarea>
        
        <h3>🖼️ 복사된 이미지</h3>
        <div id="gallery"></div>

        <div id="fileSection">
            <h3>📁 파일 공유</h3>
            <div style="display: flex; align-items: center;">
                <input type="file" id="fileInput" style="font-size: 16px;">
                <button class="upload-btn" onclick="uploadFile()">업로드</button>
            </div>
            <div id="fileList"></div>
        </div>
    </div>

    <script>
        const socket = io();
        const textBox = document.getElementById('textBox');
        const gallery = document.getElementById('gallery');
        const fileList = document.getElementById('fileList');

        // 접속 시 초기 데이터 요청
        socket.on('connect', function() {
            socket.emit('request_sync');
        });

        // 서버에서 데이터(텍스트, 이미지, 파일) 받아오기
        socket.on('sync_data', function(data) {
            textBox.value = data.text;
            renderImages(data.images);
            renderFiles(data.files);
        });

        // --- 텍스트 통신 ---
        textBox.addEventListener('input', function() {
            socket.emit('text_change', { 'text': textBox.value });
        });
        socket.on('update_text', function(data) {
            textBox.value = data.text;
        });

        // --- 이미지 통신 (기존과 동일) ---
        document.addEventListener('paste', function(e) {
            const items = e.clipboardData.items;
            for (let i = 0; i < items.length; i++) {
                if (items[i].type.indexOf('image') !== -1) {
                    const blob = items[i].getAsFile();
                    const reader = new FileReader();
                    reader.onload = function(event) {
                        socket.emit('add_image', { 'image': event.target.result });
                    };
                    reader.readAsDataURL(blob);
                }
            }
        });
        socket.on('sync_images', function(data) { renderImages(data.images); });

        function renderImages(images) {
            gallery.innerHTML = ''; 
            if (images.length === 0) { gallery.innerHTML = '<div style="color: #888; width: 100%; text-align:center;">이미지 없음</div>'; return; }
            images.forEach(function(src, index) {
                const wrapper = document.createElement('div');
                wrapper.className = 'image-card';
                wrapper.innerHTML = `<img src="${src}"><button class="delete-btn" style="position:absolute; top:5px; right:5px;" onclick="socket.emit('delete_image', { 'index': ${index} })">❌</button>`;
                gallery.appendChild(wrapper);
            });
        }

        // --- 파일 업로드/다운로드 통신 ---
        function uploadFile() {
            const fileInput = document.getElementById('fileInput');
            const file = fileInput.files[0];
            if (!file) { alert("파일을 선택해주세요!"); return; }

            const formData = new FormData();
            formData.append('file', file);

            // 일반적인 HTTP 방식으로 파일 전송
            fetch('/upload', { method: 'POST', body: formData })
                .then(response => response.json())
                .then(data => {
                    if(data.success) { fileInput.value = ''; }
                    else { alert("업로드 실패: " + data.error); }
                });
        }

        // 서버에서 파일 리스트가 갱신되었다고 알려주면 화면 다시 그리기
        socket.on('sync_files', function(data) { renderFiles(data.files); });

        function renderFiles(files) {
            fileList.innerHTML = '';
            if (files.length === 0) { fileList.innerHTML = '<div style="color: #888; margin-top: 15px;">업로드된 파일이 없습니다.</div>'; return; }
            files.forEach(function(filename) {
                const item = document.createElement('div');
                item.className = 'file-item';
                // 다운로드 링크와 삭제 버튼 생성
                item.innerHTML = `
                    <a href="/download/${encodeURIComponent(filename)}" download="${filename}">💾 ${filename}</a>
                    <button class="delete-btn" onclick="deleteFile('${filename}')">삭제</button>
                `;
                fileList.appendChild(item);
            });
        }

        function deleteFile(filename) {
            if(confirm(`'${filename}' 파일을 삭제하시겠습니까?`)) {
                fetch('/delete_file/' + encodeURIComponent(filename), { method: 'POST' });
            }
        }
    </script>
</body>
</html>
"""

# 메모리 데이터 (텍스트, 복붙 이미지)
shared_text = "여기에 텍스트를 입력하면 실시간으로 공유됩니다!"
shared_images = []

def get_uploaded_files():
    """uploads 폴더에 있는 파일 목록을 가져옴"""
    return os.listdir(UPLOAD_FOLDER)

@app.route('/')
def home():
    return render_template_string(html)

# --- 파일 다운로드 라우트 ---
@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

# --- 파일 업로드 라우트 (HTTP POST) ---
@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '파일이 없습니다.'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': '선택된 파일이 없습니다.'})
    
    if file:
        # 디렉토리 이동 공격 방지 및 한글 파일명 보존
        filename = os.path.basename(file.filename.replace('\\', '/'))
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        
        # 파일이 저장되면 모든 기기에 파일 리스트 갱신하라고 방송
        socketio.emit('sync_files', {'files': get_uploaded_files()})
        return jsonify({'success': True})

# --- 파일 삭제 라우트 ---
@app.route('/delete_file/<filename>', methods=['POST'])
def delete_file(filename):
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        socketio.emit('sync_files', {'files': get_uploaded_files()})
    return jsonify({'success': True})

# --- 웹소켓 통신 라우트 (텍스트, 복붙 이미지, 초기 동기화) ---
@socketio.on('request_sync')
def handle_sync():
    emit('sync_data', {
        'text': shared_text, 
        'images': shared_images,
        'files': get_uploaded_files() # 초기 접속 시 파일 목록도 보내줌
    })

@socketio.on('text_change')
def handle_text_change(data):
    global shared_text
    shared_text = data['text']
    emit('update_text', {'text': shared_text}, broadcast=True, include_self=False)

@socketio.on('add_image')
def handle_add_image(data):
    global shared_images
    if len(shared_images) >= 20:
        shared_images.pop(0)
    shared_images.append(data['image'])
    emit('sync_images', {'images': shared_images}, broadcast=True)

@socketio.on('delete_image')
def handle_delete_image(data):
    global shared_images
    index = data['index']
    if 0 <= index < len(shared_images):
        shared_images.pop(index)
        emit('sync_images', {'images': shared_images}, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)