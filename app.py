# app.py
from flask import Flask, render_template_string
from flask_socketio import SocketIO, emit

app = Flask(__name__)
# 이미지 용량을 고려해 10MB 허용
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10000000)

html = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>실시간 클립보드 ⚡</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <style>
        body { padding: 20px; font-family: sans-serif; background-color: #f9f9f9; }
        .container { max-width: 1000px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        textarea { width: 100%; box-sizing: border-box; font-size: 16px; padding: 15px; border-radius: 8px; border: 1px solid #ccc; margin-bottom: 20px; }
        
        /* 갤러리 스타일 */
        #gallery { display: flex; flex-wrap: wrap; gap: 15px; padding: 20px; border: 2px dashed #ccc; border-radius: 8px; min-height: 100px; background: #fafafa; }
        .empty-text { width: 100%; text-align: center; color: #888; font-weight: bold; margin-top: 30px; }
        
        /* 개별 이미지 카드 스타일 */
        .image-card { position: relative; width: 200px; border: 1px solid #ddd; border-radius: 8px; padding: 8px; background: #fff; box-shadow: 0 2px 4px rgba(0,0,0,0.05); }
        .image-card img { width: 100%; height: auto; border-radius: 4px; display: block; }
        
        /* 삭제 버튼 스타일 */
        .delete-btn { position: absolute; top: 12px; right: 12px; background: rgba(255, 0, 0, 0.7); color: white; border: none; border-radius: 4px; padding: 5px 8px; cursor: pointer; font-size: 12px; font-weight: bold; transition: 0.2s; }
        .delete-btn:hover { background: rgba(255, 0, 0, 1); }
    </style>
</head>
<body>
    <div class="container">
        <h2>실시간 클립보드 ⚡</h2>
        <p>텍스트를 입력하거나, <b>이미지를 캡처 후 붙여넣기(Ctrl+V / Cmd+V) 해보세요!</b> 여러 장 추가 및 삭제가 가능합니다.</p>
        
        <textarea id="textBox" rows="8"></textarea>
        
        <h3>🖼️ 이미지 갤러리</h3>
        <div id="gallery">
            </div>
    </div>

    <script>
        const socket = io();
        const textBox = document.getElementById('textBox');
        const gallery = document.getElementById('gallery');

        // 1. 처음 접속 시 서버에 현재 데이터(텍스트, 이미지 목록)를 요청함
        socket.on('connect', function() {
            socket.emit('request_sync');
        });

        // 2. 서버로부터 최신 데이터를 받아 화면 업데이트
        socket.on('sync_data', function(data) {
            textBox.value = data.text;
            renderImages(data.images);
        });

        // 텍스트 실시간 동기화
        textBox.addEventListener('input', function() {
            socket.emit('text_change', { 'text': textBox.value });
        });
        socket.on('update_text', function(data) {
            textBox.value = data.text;
        });

        // 3. 브라우저 창에서 붙여넣기 이벤트 감지
        document.addEventListener('paste', function(e) {
            const items = e.clipboardData.items;
            for (let i = 0; i < items.length; i++) {
                if (items[i].type.indexOf('image') !== -1) {
                    const blob = items[i].getAsFile();
                    const reader = new FileReader();
                    
                    reader.onload = function(event) {
                        // 서버로 새 이미지 추가 요청
                        socket.emit('add_image', { 'image': event.target.result });
                    };
                    reader.readAsDataURL(blob);
                }
            }
        });

        // 서버에서 이미지 목록이 갱신되었다고 알려주면 갤러리 다시 그리기
        socket.on('sync_images', function(data) {
            renderImages(data.images);
        });

        // 화면에 이미지 리스트를 그려주는 함수
        function renderImages(images) {
            gallery.innerHTML = ''; // 갤러리 안을 일단 다 지움
            
            if (images.length === 0) {
                gallery.innerHTML = '<div class="empty-text">여기에 이미지가 추가됩니다 (복사+붙여넣기)</div>';
                return;
            }

            images.forEach(function(src, index) {
                const wrapper = document.createElement('div');
                wrapper.className = 'image-card';
                
                const img = document.createElement('img');
                img.src = src;

                const delBtn = document.createElement('button');
                delBtn.innerText = '❌ 삭제';
                delBtn.className = 'delete-btn';
                
                // 삭제 버튼 클릭 이벤트
                delBtn.onclick = function() {
                    socket.emit('delete_image', { 'index': index });
                };

                wrapper.appendChild(img);
                wrapper.appendChild(delBtn);
                gallery.appendChild(wrapper);
            });
        }
    </script>
</body>
</html>
"""

# 이제 이미지는 여러 장을 담을 수 있게 '리스트(배열)'로 관리함
shared_text = "여기에 텍스트를 입력하면 실시간으로 공유됩니다!"
shared_images = [] 

@app.route('/')
def home():
    # 이제 HTML 안에 변수를 직접 안 넣고, 자바스크립트가 접속 시 데이터를 요청하도록 변경
    return render_template_string(html)

@socketio.on('request_sync')
def handle_sync():
    # 새로고침 하거나 처음 접속한 사람에게 현재 상태를 싹 다 보내줌
    emit('sync_data', {'text': shared_text, 'images': shared_images})

@socketio.on('text_change')
def handle_text_change(data):
    global shared_text
    shared_text = data['text']
    emit('update_text', {'text': shared_text}, broadcast=True, include_self=False)

@socketio.on('add_image')
def handle_add_image(data):
    global shared_images
    # 무한정 쌓이면 컴퓨터 메모리가 터질 수 있으니, 최대 20장까지만 유지 (오래된 것 자동 삭제)
    if len(shared_images) >= 20:
        shared_images.pop(0)
        
    shared_images.append(data['image'])
    # 이미지가 추가되면 접속해 있는 모두에게 최신 이미지 목록을 뿌림
    emit('sync_images', {'images': shared_images}, broadcast=True)

@socketio.on('delete_image')
def handle_delete_image(data):
    global shared_images
    index = data['index']
    
    # 전달받은 번호(index)의 이미지를 리스트에서 삭제
    if 0 <= index < len(shared_images):
        shared_images.pop(index)
        # 삭제되었으니 최신 목록을 다시 모두에게 뿌림
        emit('sync_images', {'images': shared_images}, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)