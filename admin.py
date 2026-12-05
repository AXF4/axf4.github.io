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
  <title>FRAGMENTS - 글 작성 및 수정</title>
  <style>
    body { font-family: monospace, sans-serif; max-width: 640px; margin: 40px auto; padding: 0 16px; line-height: 1.6; }
    .box { border: 2px solid #111; padding: 24px; }
    h1 { margin-top: 0; border-bottom: 2px solid #111; padding-bottom: 10px; font-size: 1.4rem; }
    label { display: block; font-weight: bold; margin-top: 16px; }
    select, input[type="text"], textarea {
      width: 100%; box-sizing: border-box; padding: 10px; margin-top: 6px;
      border: 1.5px solid #111; font-family: inherit; font-size: 1rem; background: #fff;
    }
    textarea { height: 220px; resize: vertical; }
    input[type="file"] { margin-top: 8px; }
    .mode-bar { background: #f4f4f4; padding: 12px; border: 1.5px solid #111; margin-bottom: 12px; }
    .mode-bar label { margin-top: 0; }
    .current-img-box {
      margin-top: 8px; padding: 10px; border: 1px dashed #666; background: #fafafa;
      font-size: 0.9rem; display: none;
    }
    .current-img-box img { max-height: 120px; display: block; margin-bottom: 6px; border: 1px solid #111; }
    .checkbox-wrap { margin-top: 18px; background: #f4f4f4; padding: 10px; border: 1px solid #111; }
    button {
      margin-top: 20px; width: 100%; padding: 12px; font-size: 1.1rem; font-weight: bold;
      background: #111; color: #fff; border: none; cursor: pointer;
    }
    button:hover { background: #333; }
    button:disabled { background: #777; cursor: not-allowed; }
    .msg { margin-top: 16px; padding: 12px; border: 1.5px solid #111; background: #eef9ee; white-space: pre-wrap; display: none; }
  </style>
</head>
<body>
  <div class="box">
    <h1 id="page-heading">새 에피소드 작성</h1>

    <div class="mode-bar">
      <label for="mode-select">작업 선택 (새 글 쓰기 또는 기존 글 수정)</label>
      <select id="mode-select">
        <option value="new">➕ 새 에피소드 작성하기</option>
      </select>
    </div>

    <form id="post-form">
      <label>제목 (번호는 자동으로 붙습니다)</label>
      <input type="text" id="title" placeholder="예: 비 오는 날의 산책" required>

      <label>이미지 첨부 (선택)</label>
      <div id="current-img-box" class="current-img-box">
        <div id="current-img-label">현재 첨부된 이미지:</div>
        <img id="current-img-preview" src="" alt="현재 이미지">
        <label style="margin:4px 0 0 0; font-weight:normal; cursor:pointer;">
          <input type="checkbox" id="remove_image"> 기존 이미지 삭제하기
        </label>
      </div>
      <input type="file" id="image" accept="image/*">

      <label>본문 (엔터키 그대로 줄바꿈 적용됨)</label>
      <textarea id="content" placeholder="여기에 내용을 적으세요..." required></textarea>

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
    let allEpisodes = [];

    async function loadEpisodesList() {
      const res = await fetch("/api/episodes");
      allEpisodes = await res.json();

      const select = document.getElementById("mode-select");
      const currentVal = select.value;
      select.innerHTML = '<option value="new">➕ 새 에피소드 작성하기</option>';

      // 최신 글부터 위에 표시
      [...allEpisodes].reverse().forEach((ep) => {
        const opt = document.createElement("option");
        opt.value = String(ep.id);
        opt.textContent = `✏️ [수정] ${ep.title} (${ep.date})`;
        select.appendChild(opt);
      });

      if ([...select.options].some(o => o.value === currentVal)) {
        select.value = currentVal;
      }
    }

    function applySelectedMode() {
      const val = document.getElementById("mode-select").value;
      const heading = document.getElementById("page-heading");
      const btn = document.getElementById("submit-btn");
      const imgBox = document.getElementById("current-img-box");
      const imgPreview = document.getElementById("current-img-preview");
      const removeCheck = document.getElementById("remove_image");

      document.getElementById("image").value = "";
      removeCheck.checked = false;

      if (val === "new") {
        heading.textContent = "새 에피소드 작성";
        btn.textContent = "발행하기";
        document.getElementById("title").value = "";
        document.getElementById("content").value = "";
        document.getElementById("alt").value = "";
        imgBox.style.display = "none";
        return;
      }

      const epId = parseInt(val, 10);
      const ep = allEpisodes.find(item => item.id === epId);
      if (!ep) return;

      heading.textContent = `#${String(ep.id).padStart(3, "0")} 에피소드 수정`;
      btn.textContent = "수정 내용 저장하기";

      // 제목 앞의 "006. " 접두어 제거 후 순수 제목만 채우기
      const strippedTitle = ep.title.replace(/^\\d+\\.\\s*/, "");
      document.getElementById("title").value = strippedTitle;
      document.getElementById("content").value = ep.content || "";
      document.getElementById("alt").value = ep.alt || "";

      if (ep.image) {
        imgPreview.src = "/" + ep.image + "?t=" + Date.now();
        document.getElementById("current-img-label").textContent = `현재 이미지 (${ep.image}) — 새 파일을 고르면 교체됩니다:`;
        imgBox.style.display = "block";
      } else {
        imgBox.style.display = "none";
      }
    }

    document.getElementById("mode-select").addEventListener("change", applySelectedMode);

    document.getElementById("post-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const modeVal = document.getElementById("mode-select").value;
      const isEdit = modeVal !== "new";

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
        mode: isEdit ? "edit" : "new",
        id: isEdit ? parseInt(modeVal, 10) : null,
        title: document.getElementById("title").value.trim(),
        content: document.getElementById("content").value,
        alt: document.getElementById("alt").value.trim(),
        auto_push: document.getElementById("auto_push").checked,
        remove_image: document.getElementById("remove_image").checked,
        image_name: imageName,
        image_base64: imageBase64
      };

      const res = await fetch("/api/save", {
        method: "POST",
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify(payload)
      });

      const result = await res.json();
      msgBox.textContent = result.message;
      msgBox.style.display = "block";
      btn.disabled = false;

      await loadEpisodesList();
      if (!isEdit && result.ok) {
        document.getElementById("mode-select").value = "new";
      }
      applySelectedMode();
    });

    loadEpisodesList();
  </script>
</body>
</html>
"""

class BoardHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # favicon 등 불필요한 콘솔 로그 깔끔하게 정리
        if args and "/favicon.ico" in str(args[0]):
            return
        super().log_message(format, *args)

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
            return

        if path == "/api/episodes":
            episodes = []
            if os.path.exists(EPISODES_FILE):
                with open(EPISODES_FILE, "r", encoding="utf-8") as f:
                    episodes = json.load(f)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(episodes, ensure_ascii=False).encode("utf-8"))
            return

        # 수정 화면에서 기존 이미지 미리보기 제공
        if path.startswith(f"/{IMAGES_DIR}/"):
            rel_path = path.lstrip("/")
            if os.path.isfile(rel_path):
                ext = os.path.splitext(rel_path)[1].lower()
                mime = {
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".gif": "image/gif",
                    ".webp": "image/webp"
                }.get(ext, "application/octet-stream")
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.end_headers()
                with open(rel_path, "rb") as f:
                    self.wfile.write(f.read())
                return

        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/save":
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

        mode = data.get("mode", "new")
        raw_title = data.get("title") or "무제"
        clean_content = data.get("content", "").replace("\r\n", "\n")
        clean_alt = data.get("alt", "")

        if mode == "edit":
            target_id = data.get("id")
            target_ep = next((ep for ep in episodes if ep["id"] == target_id), None)
            if not target_ep:
                self.send_response(404)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "message": "❌ 해당 글을 찾을 수 없습니다."}, ensure_ascii=False).encode("utf-8"))
                return

            ep_num_str = str(target_id).zfill(3)
            full_title = f"{ep_num_str}. {raw_title}"
            target_ep["title"] = full_title
            target_ep["content"] = clean_content
            target_ep["alt"] = clean_alt

            # 이미지 처리: 삭제 체크 -> 새 파일 업로드 -> 기존 유지 순
            old_img = target_ep.get("image", "")
            if data.get("remove_image"):
                if old_img and os.path.exists(old_img):
                    os.remove(old_img)
                target_ep.pop("image", None)
            elif data.get("image_name") and data.get("image_base64"):
                if old_img and os.path.exists(old_img):
                    os.remove(old_img)
                ext = os.path.splitext(data["image_name"])[1].lower() or ".png"
                new_img_path = f"{IMAGES_DIR}/{ep_num_str}{ext}"
                with open(new_img_path, "wb") as img_f:
                    img_f.write(base64.b64decode(data["image_base64"]))
                target_ep["image"] = new_img_path

            commit_msg = f"Update episode #{ep_num_str}: {raw_title}"
            status_log = f"✅ #{ep_num_str} 수정 완료! ({full_title})"

        else:
            next_id = max([ep["id"] for ep in episodes], default=0) + 1
            ep_num_str = str(next_id).zfill(3)
            today_str = datetime.now().strftime("%Y-%m-%d")
            full_title = f"{ep_num_str}. {raw_title}"

            saved_image_path = ""
            if data.get("image_name") and data.get("image_base64"):
                ext = os.path.splitext(data["image_name"])[1].lower() or ".png"
                saved_image_path = f"{IMAGES_DIR}/{ep_num_str}{ext}"
                with open(saved_image_path, "wb") as img_f:
                    img_f.write(base64.b64decode(data["image_base64"]))

            new_ep = {
                "id": next_id,
                "date": today_str,
                "title": full_title,
                "content": clean_content,
                "alt": clean_alt
            }
            if saved_image_path:
                new_ep["image"] = saved_image_path

            episodes.append(new_ep)
            commit_msg = f"Add episode #{ep_num_str}: {raw_title}"
            status_log = f"✅ #{ep_num_str} 저장 완료! ({full_title})"

        with open(EPISODES_FILE, "w", encoding="utf-8") as f:
            json.dump(episodes, f, ensure_ascii=False, indent=2)

        if data.get("auto_push"):
            try:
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
            httpd = ReusableTCPServer(("127.0.0.1", port), BoardHandler)
            url = f"http://127.0.0.1:{port}"
            print(f"게시판 에디터 실행 중: {url} (종료하려면 Ctrl+C)")
            webbrowser.open(url)
            httpd.serve_forever()
            break
        except OSError:
            continue