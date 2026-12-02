import http.server
import socketserver
import json
import os
import subprocess
import webbrowser
from datetime import datetime
from email.parser import BytesParser
from email.policy import default

PORT = 8080
EPISODES_FILE = "episodes.json"
IMAGES_DIR = "images"

os.makedirs(IMAGES_DIR, exist_ok=True)

HTML_PAGE = """<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <title>FRAGMENTS - 새 글 쓰기</title>
  <style>
    body { font-family: monospace, sans-serif; max-width: 640px; margin: 40px auto; padding: 0 16px; line-height: 1.6; }
    .box { border: 2px solid #111; padding: 24px; }
    h1 { margin-top: 0; border-bottom: 2px solid #111; padding-bottom: 10px; }
    label { display: block; font-weight: bold; margin-top: 16px; }
    input[type="text"], textarea {
      width: 100%; box-sizing: border-box; padding: 10px; margin-top: 6px;
      border: 1.5px solid #111; font-family: inherit; font-size: 1rem;
    }
    textarea { height: 200px; resize: vertical; }
    input[type="file"] { margin-top: 8px; }
    .checkbox-wrap { margin-top: 18px; background: #f4f4f4; padding: 10px; border: 1px solid #111; }
    button {
      margin-top: 20px; width: 100%; padding: 12px; font-size: 1.1rem; font-weight: bold;
      background: #111; color: #fff; border: none; cursor: pointer;
    }
    button:hover { background: #333; }
    .msg { margin-top: 16px; padding: 12px; border: 1.5px solid #111; background: #eef9ee; white-space: pre-wrap; }
  </style>
</head>
<body>
  <div class="box">
    <h1>새 에피소드 작성 (게시판 모드)</h1>
    <form method="POST" enctype="multipart/form-data">
      <label>제목 (번호는 자동으로 앞에 붙습니다)</label>
      <input type="text" name="title" placeholder="예: 비 오는 날의 산책" required>

      <label>이미지 첨부 (선택)</label>
      <input type="file" name="image" accept="image/*">

      <label>본문 (엔터키 그대로 줄바꿈 적용됨)</label>
      <textarea name="content" placeholder="여기에 개소리를 적으세요..." required></textarea>

      <label>사족 / 툴팁 (선택)</label>
      <input type="text" name="alt" placeholder="마우스 올렸을 때 나올 코멘트">

      <div class="checkbox-wrap">
        <label style="margin:0; font-weight:normal; cursor:pointer;">
          <input type="checkbox" name="auto_push" value="1" checked>
          저장 즉시 GitHub에 자동 커밋 & 푸시하기 (git push)
        </label>
      </div>

      <button type="submit">발행하기</button>
    </form>
    __MESSAGE__
  </div>
</body>
</html>
"""

class BoardHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.replace("__MESSAGE__", "").encode("utf-8"))

    def do_POST(self):
        content_type = self.headers.get("Content-Type", "")
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        # multipart/form-data 파싱
        raw_headers = f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        msg = BytesParser(policy=default).parsebytes(raw_headers + body)

        fields = {}
        image_filename = None
        image_data = None

        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            if filename:
                image_filename = filename
                image_data = part.get_payload(decode=True)
            else:
                fields[name] = part.get_content().strip()

        # 기존 episodes.json 로드
        if os.path.exists(EPISODES_FILE):
            with open(EPISODES_FILE, "r", encoding="utf-8") as f:
                episodes = json.load(f)
        else:
            episodes = []

        next_id = max([ep["id"] for ep in episodes], default=0) + 1
        ep_num_str = str(next_id).zfill(3)
        today_str = datetime.now().strftime("%Y-%m-%d")

        # 이미지가 첨부되었으면 images/ 폴더에 저장
        saved_image_path = ""
        if image_filename and image_data:
            ext = os.path.splitext(image_filename)[1].lower() or ".png"
            saved_image_path = f"{IMAGES_DIR}/{ep_num_str}{ext}"
            with open(saved_image_path, "wb") as img_f:
                img_f.write(image_data)

        # 새 에피소드 객체 생성 (자동 번호 부여)
        raw_title = fields.get("title", "무제")
        full_title = f"{ep_num_str}. {raw_title}"

        new_ep = {
            "id": next_id,
            "date": today_str,
            "title": full_title,
            "content": fields.get("content", "").replace("\r\n", "\n"),
            "alt": fields.get("alt", "")
        }
        if saved_image_path:
            new_ep["image"] = saved_image_path

        episodes.append(new_ep)

        with open(EPISODES_FILE, "w", encoding="utf-8") as f:
            json.dump(episodes, f, ensure_ascii=False, indent=2)

        status_log = f"✅ #{ep_num_str} 저장 완료! ({full_title})"

        # Git 자동 푸시 실행
        if fields.get("auto_push") == "1":
            try:
                subprocess.run(["git", "add", "."], check=True)
                subprocess.run(["git", "commit", "-m", f"Add episode #{ep_num_str}: {raw_title}"], check=True)
                subprocess.run(["git", "push"], check=True)
                status_log += "\n🚀 GitHub 푸시 완료! 1분 뒤 사이트에 반영됩니다."
            except Exception as e:
                status_log += f"\n⚠️ Git 푸시 중 오류 발생 (수동 푸시 필요):\n{e}"

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        res_html = HTML_PAGE.replace("__MESSAGE__", f'<div class="msg">{status_log}</div>')
        self.wfile.write(res_html.encode("utf-8"))

if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), BoardHandler) as httpd:
        url = f"http://localhost:{PORT}"
        print(f"게시판 에디터 실행 중: {url} (종료하려면 Ctrl+C)")
        webbrowser.open(url)
        httpd.serve_forever()
