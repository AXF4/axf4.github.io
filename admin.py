import http.server
import socketserver
import json
import os
import base64
import subprocess
import webbrowser
from datetime import datetime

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
    .msg { margin-top: 16px; padding: 12px; border: 1.5px solid #111; background: #eef9ee; white-space: pre-wrap; display: none; }
  </style>
</head>
<body>
  <div class="box">
    <h1>새 에피소드 작성 (게시판 모드)</h1>
    <form id="post-form">
      <label>제목 (번호는 자동으로 앞에 붙습니다)</label>
      <input type="text" id="title" placeholder="예: 비 오는 날의 산책" required>

      <label>이미지 첨부 (선택)</label>
      <input type="file" id="image" accept="image/*">

      <label>본문 (엔터키 그대로 줄바꿈 적용됨)</label>
      <textarea id="content" placeholder="여기에 개소리를 적으세요..." required></textarea>

      <label>사족 / 툴팁 (선택)</label>
      <input type="text" id="alt" placeholder="마우스 올렸을 때 나올 코멘트">

      <div class="checkbox-wrap">
        <label style="margin:0; font-weight:normal; cursor:pointer;">
          <input type="checkbox" id="auto_push" checked>
          저장 즉시 GitHub에 자동 커밋 & 푸시하기 (git push)
        </label>
      </div>

      <button type="submit" id="submit-btn">발행하기</button>
    </form>
    <div id="msg-box" class="msg"></div>
  </div>

  <script>
    document.getElementById("post-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("submit-btn");
      const msgBox = document.getElementById("msg-box");
      btn.disabled = true;
      btn.textContent = "저장 및 푸시 중...";

      const fileInput = document.getElementById("image");
      let imageBase64 = "";
      let imageName = "";

      if (fileInput.files.length > 0) {
        const file = fileInput.files[0];
        imageName = file.name;
        imageBase64 = await new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(",")[1]);
          reader.readAsDataURL(file);
        });
      }

      const payload = {
        title: document.getElementById("title").value.trim(),
        content: document.getElementById("content").value,
        alt: document.getElementById("alt").value.trim(),
        auto_push: document.getElementById("auto_push").checked,
        image_name: imageName,
        image_base64: imageBase64
      };

      const res = await fetch("/api/post", {
        method: "POST",
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify(payload)
      });

      const result = await res.json();
      msgBox.textContent = result.message;
      msgBox.style.display = "block";
      btn.disabled = false;
      btn.textContent = "발행하기";
      if (result.ok) document.getElementById("post-form").reset();
    });
  </script>
</body>
</html>
"""

class BoardHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        if self.path != "/api/post":
            self.send_error(404)
            return

        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length).decode("utf-8")
        data = json.loads(raw_body)

        if os.path.exists(EPISODES_FILE):
            with open(EPISODES_FILE, "r", encoding="utf-8") as f:
                episodes = json.load(f)
        else:
            episodes = []

        next_id = max([ep["id"] for ep in episodes], default=0) + 1
        ep_num_str = str(next_id).zfill(3)
        today_str = datetime.now().strftime("%Y-%m-%d")

        saved_image_path = ""
        if data.get("image_name") and data.get("image_base64"):
            ext = os.path.splitext(data["image_name"])[1].lower() or ".png"
            saved_image_path = f"{IMAGES_DIR}/{ep_num_str}{ext}"
            with open(saved_image_path, "wb") as img_f:
                img_f.write(base64.b64decode(data["image_base64"]))

        raw_title = data.get("title") or "무제"
        full_title = f"{ep_num_str}. {raw_title}"

        new_ep = {
            "id": next_id,
            "date": today_str,
            "title": full_title,
            "content": data.get("content", "").replace("\r\n", "\n"),
            "alt": data.get("alt", "")
        }
        if saved_image_path:
            new_ep["image"] = saved_image_path

        episodes.append(new_ep)

        with open(EPISODES_FILE, "w", encoding="utf-8") as f:
            json.dump(episodes, f, ensure_ascii=False, indent=2)

        status_log = f"✅ #{ep_num_str} 저장 완료! ({full_title})"

        if data.get("auto_push"):
            try:
                commit_msg = f"Add episode #{ep_num_str}: {raw_title}"
                subprocess.run(["git", "add", "."], check=True)
                subprocess.run(
                    ["git", "commit", "-F", "-"],
                    input=commit_msg.encode("utf-8"),
                    check=True
                )
                subprocess.run(["git", "push"], check=True)
                status_log += "\n🚀 GitHub 푸시 완료! 1분 뒤 사이트에 반영됩니다."
            except Exception as e:
                status_log += f"\n⚠️ Git 푸시 중 오류 발생:\n{e}"

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        res = json.dumps({"ok": True, "message": status_log}, ensure_ascii=False)
        self.wfile.write(res.encode("utf-8"))

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

if __name__ == "__main__":
    for port in range(PORT, PORT + 10):
        try:
            httpd = ReusableTCPServer(("", port), BoardHandler)
            url = f"http://localhost:{port}"
            print(f"게시판 에디터 실행 중: {url} (종료하려면 Ctrl+C)")
            webbrowser.open(url)
            httpd.serve_forever()
            break
        except OSError:
            continue