#!/usr/bin/env python3
"""
Seedance 2.0 local UI test app for Modelverse.

Usage:
    python seedance2_ui.py

It opens a local browser UI where you can enter API key, base URL, prompt,
video parameters, submit a task, poll status, and preview the generated video.
The API key is only kept in browser memory and is not written to disk.
"""

from __future__ import annotations

import json
import mimetypes
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

MODEL_NAME = "doubao-seedance-2-0-260128"
DEFAULT_BASE_URL = "https://api.modelverse.cn"

SCRIPT_DIR = Path(__file__).resolve().parent
VIDEO_DIR = SCRIPT_DIR.parent
JOBS_DIR = VIDEO_DIR / "jobs"
EXPORTS_DIR = VIDEO_DIR / "exports"

HTML_PAGE = r"""
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Seedance 2.0 视频生成测试</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f5f7fb;
      --panel: #ffffff;
      --text: #172033;
      --muted: #667085;
      --line: #e4e7ec;
      --brand: #4f46e5;
      --brand-dark: #4338ca;
      --danger: #b42318;
      --ok: #067647;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    .wrap { max-width: 1120px; margin: 32px auto; padding: 0 20px; }
    .header { margin-bottom: 18px; }
    h1 { margin: 0 0 8px; font-size: 28px; }
    .hint { margin: 0; color: var(--muted); line-height: 1.6; }
    .grid { display: grid; grid-template-columns: minmax(360px, 460px) 1fr; gap: 18px; align-items: start; }
    .card { background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 18px; box-shadow: 0 12px 30px rgba(16, 24, 40, 0.06); }
    label { display: block; font-weight: 650; margin: 14px 0 7px; }
    input, textarea, select {
      width: 100%; border: 1px solid #cfd4dc; border-radius: 10px; padding: 10px 12px;
      font: inherit; outline: none; background: #fff;
    }
    input:focus, textarea:focus, select:focus { border-color: var(--brand); box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.12); }
    textarea { min-height: 130px; resize: vertical; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .checks { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 12px; margin-top: 12px; }
    .check { display: flex; gap: 8px; align-items: center; color: var(--text); }
    .check input { width: auto; }
    button {
      width: 100%; margin-top: 18px; border: 0; border-radius: 12px; padding: 12px 14px;
      background: var(--brand); color: #fff; font-weight: 700; cursor: pointer; font-size: 15px;
    }
    button:hover { background: var(--brand-dark); }
    button:disabled { opacity: .55; cursor: not-allowed; }
    .secondary { background: #eef2ff; color: var(--brand); }
    .secondary:hover { background: #e0e7ff; }
    .status { padding: 12px 14px; border-radius: 12px; background: #f8fafc; border: 1px solid var(--line); color: var(--muted); line-height: 1.55; }
    .status.ok { color: var(--ok); background: #ecfdf3; border-color: #abefc6; }
    .status.err { color: var(--danger); background: #fef3f2; border-color: #fecdca; }
    .videoBox { margin-top: 14px; }
    video { width: 100%; max-height: 560px; border-radius: 14px; background: #111827; }
    .urls a { display: block; word-break: break-all; margin: 8px 0; color: var(--brand); }
    pre { white-space: pre-wrap; word-break: break-word; background: #101828; color: #d0d5dd; padding: 14px; border-radius: 12px; max-height: 300px; overflow: auto; }
    .small { color: var(--muted); font-size: 13px; line-height: 1.5; }
    @media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <h1>Seedance 2.0 视频生成测试</h1>
      <p class="hint">填写 API Key、Base URL、Prompt 和参数，点击生成后会在右侧显示任务状态，并在完成后直接预览视频。</p>
    </div>

    <div class="grid">
      <section class="card">
        <label for="apiKey">API Key</label>
        <input id="apiKey" type="password" placeholder="只在本次页面中使用，不会保存" autocomplete="off" />

        <label for="baseUrl">Base URL</label>
        <input id="baseUrl" value="https://api.modelverse.cn" />

        <label for="prompt">Prompt</label>
        <textarea id="prompt" placeholder="例如：让画面中的人物向前奔跑，电影感，镜头缓慢推进。"></textarea>

        <label for="imageUrl">首帧图片 URL（必填）</label>
        <input id="imageUrl" placeholder="https://example.com/first-frame.jpg" />
        <p class="small">Seedance 2.0 文档示例使用 image_url 作为 first_frame。请填写一个公网可访问的图片 URL。</p>

        <div class="row">
          <div>
            <label for="duration">时长 duration（秒）</label>
            <input id="duration" type="number" min="1" value="5" />
          </div>
          <div>
            <label for="resolution">分辨率 resolution</label>
            <select id="resolution">
              <option value="720p" selected>720p</option>
              <option value="1080p">1080p</option>
              <option value="480p">480p</option>
            </select>
          </div>
        </div>

        <div class="row">
          <div>
            <label for="pollInterval">轮询间隔（秒）</label>
            <input id="pollInterval" type="number" min="3" value="10" />
          </div>
          <div>
            <label for="timeoutMinutes">最长等待（分钟）</label>
            <input id="timeoutMinutes" type="number" min="1" value="20" />
          </div>
        </div>

        <div class="checks">
          <label class="check"><input id="generateAudio" type="checkbox" checked /> 生成音频</label>
          <label class="check"><input id="cameraFixed" type="checkbox" /> 固定镜头</label>
          <label class="check"><input id="watermark" type="checkbox" /> 添加水印</label>
          <label class="check"><input id="draft" type="checkbox" /> 草稿模式</label>
          <label class="check"><input id="download" type="checkbox" checked /> 完成后下载到 exports</label>
        </div>

        <button id="generateBtn">生成视频</button>
        <button id="clearBtn" class="secondary" type="button">清空结果</button>
        <p class="small">提示：如果生成失败，先把时长设为 5 秒、分辨率 720p 做最小测试。</p>
      </section>

      <section class="card">
        <h2 style="margin-top: 0;">生成结果</h2>
        <div id="status" class="status">等待提交任务。</div>
        <div id="videoBox" class="videoBox"></div>
        <div id="urls" class="urls"></div>
        <h3>原始响应</h3>
        <pre id="raw">{}</pre>
      </section>
    </div>
  </div>

<script>
const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
let running = false;

function setStatus(text, kind = '') {
  const el = $('status');
  el.className = 'status' + (kind ? ' ' + kind : '');
  el.textContent = text;
}
function setRaw(obj) {
  $('raw').textContent = JSON.stringify(obj, null, 2);
}
function getForm() {
  return {
    api_key: $('apiKey').value.trim(),
    base_url: $('baseUrl').value.trim() || 'https://api.modelverse.cn',
    prompt: $('prompt').value.trim(),
    image_url: $('imageUrl').value.trim(),
    duration: Number($('duration').value || 5),
    resolution: $('resolution').value,
    poll_interval: Number($('pollInterval').value || 10),
    timeout_minutes: Number($('timeoutMinutes').value || 20),
    generate_audio: $('generateAudio').checked,
    camera_fixed: $('cameraFixed').checked,
    watermark: $('watermark').checked,
    draft: $('draft').checked,
    download: $('download').checked,
  };
}
async function postJSON(path, payload) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}
async function getJSON(path) {
  const res = await fetch(path);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}
function renderVideo(urls, localFiles) {
  const videoBox = $('videoBox');
  const urlsBox = $('urls');
  videoBox.innerHTML = '';
  urlsBox.innerHTML = '';
  const preview = localFiles && localFiles.length ? localFiles[0].preview_url : urls[0];
  if (preview) {
    const video = document.createElement('video');
    video.controls = true;
    video.src = preview;
    videoBox.appendChild(video);
  }
  for (const url of urls || []) {
    const a = document.createElement('a');
    a.href = url; a.target = '_blank'; a.textContent = '视频 URL：' + url;
    urlsBox.appendChild(a);
  }
  for (const file of localFiles || []) {
    const a = document.createElement('a');
    a.href = file.preview_url; a.target = '_blank'; a.textContent = '本地预览文件：' + file.name;
    urlsBox.appendChild(a);
  }
}
async function generate() {
  if (running) return;
  const form = getForm();
  if (!form.api_key) return setStatus('请先填写 API Key。', 'err');
  if (!form.prompt) return setStatus('请先填写 Prompt。', 'err');
  if (!form.image_url) return setStatus('请先填写首帧图片 URL。', 'err');
  running = true;
  $('generateBtn').disabled = true;
  $('videoBox').innerHTML = '';
  $('urls').innerHTML = '';
  setRaw({});
  try {
    setStatus('正在提交任务...');
    const submit = await postJSON('/api/submit', form);
    setRaw(submit);
    const taskId = submit.task_id;
    setStatus(`提交成功，task_id=${taskId}，开始轮询...`);
    const deadline = Date.now() + form.timeout_minutes * 60 * 1000;
    while (Date.now() < deadline) {
      await sleep(Math.max(3, form.poll_interval) * 1000);
      const status = await getJSON(`/api/status?task_id=${encodeURIComponent(taskId)}&base_url=${encodeURIComponent(form.base_url)}&api_key=${encodeURIComponent(form.api_key)}&download=${form.download ? '1' : '0'}`);
      setRaw(status);
      const taskStatus = status.output && status.output.task_status;
      setStatus(`任务状态：${taskStatus || 'Unknown'}`);
      if (['Success', 'Failure', 'Expired'].includes(taskStatus)) {
        if (taskStatus === 'Success') {
          setStatus('生成成功，下面可以预览视频。', 'ok');
          renderVideo(status.output.urls || [], status.local_files || []);
        } else {
          setStatus(`任务结束但未成功：${taskStatus}。请查看原始响应。`, 'err');
        }
        return;
      }
    }
    setStatus('等待超时，任务可能仍在后台生成。你可以稍后用 task_id 查询。', 'err');
  } catch (err) {
    setStatus('出错：' + err.message, 'err');
  } finally {
    running = false;
    $('generateBtn').disabled = false;
  }
}
$('generateBtn').addEventListener('click', generate);
$('clearBtn').addEventListener('click', () => {
  $('videoBox').innerHTML = '';
  $('urls').innerHTML = '';
  setRaw({});
  setStatus('等待提交任务。');
});
</script>
</body>
</html>
"""


def normalize_base_url(base_url: str) -> str:
    base_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        base_url = "https://" + base_url
    return base_url.rstrip("/")


def request_json(method: str, url: str, api_key: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    headers = {"Authorization": api_key}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url=url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"网络请求失败：{exc}") from exc


def submit_task(data: Dict[str, Any]) -> Dict[str, Any]:
    base_url = normalize_base_url(data.get("base_url", DEFAULT_BASE_URL))
    api_key = data.get("api_key", "").strip()
    prompt = data.get("prompt", "").strip()
    image_url = data.get("image_url", "").strip()
    if not api_key:
        raise ValueError("API Key 不能为空")
    if not prompt:
        raise ValueError("Prompt 不能为空")
    if not image_url:
        raise ValueError("首帧图片 URL 不能为空")
    payload = {
        "model": MODEL_NAME,
        "input": {
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": image_url},
                    "role": "first_frame",
                },
            ]
        },
        "parameters": {
            "generate_audio": bool(data.get("generate_audio", True)),
            "duration": int(data.get("duration", 5)),
            "execution_expires_after": 3600,
            "resolution": data.get("resolution", "720p"),
            "camera_fixed": bool(data.get("camera_fixed", False)),
            "watermark": bool(data.get("watermark", False)),
            "draft": bool(data.get("draft", False)),
        },
    }
    response = request_json("POST", f"{base_url}/v1/tasks/submit", api_key, payload)
    task_id = response.get("output", {}).get("task_id")
    if not task_id:
        raise RuntimeError("提交响应中没有 output.task_id")
    return {"task_id": task_id, "submit_response": response}


def get_status(base_url: str, api_key: str, task_id: str) -> Dict[str, Any]:
    query = urllib.parse.urlencode({"task_id": task_id})
    return request_json("GET", f"{normalize_base_url(base_url)}/v1/tasks/status?{query}", api_key)


def download_video(url: str, task_id: str, index: int) -> Dict[str, str]:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = Path(urllib.parse.urlparse(url).path).suffix or ".mp4"
    path = EXPORTS_DIR / f"seedance2_{task_id}_{index}{suffix}"
    if not path.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            path.write_bytes(resp.read())
    return {"name": path.name, "path": str(path), "preview_url": f"/exports/{urllib.parse.quote(path.name)}"}


def save_job_record(task_id: str, status_response: Dict[str, Any]) -> None:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    path = JOBS_DIR / f"seedance2_ui_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}.json"
    path.write_text(json.dumps(status_response, ensure_ascii=False, indent=2), encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/status":
            try:
                qs = urllib.parse.parse_qs(parsed.query)
                task_id = qs.get("task_id", [""])[0]
                base_url = qs.get("base_url", [DEFAULT_BASE_URL])[0]
                api_key = qs.get("api_key", [""])[0]
                should_download = qs.get("download", ["0"])[0] == "1"
                if not task_id or not api_key:
                    raise ValueError("task_id 和 api_key 不能为空")
                response = get_status(base_url, api_key, task_id)
                output = response.get("output", {})
                local_files = []
                if output.get("task_status") == "Success":
                    urls = output.get("urls") or []
                    if should_download:
                        for index, url in enumerate(urls, start=1):
                            local_files.append(download_video(url, task_id, index))
                    response["local_files"] = local_files
                    save_job_record(task_id, response)
                self.send_json(response)
            except Exception as exc:
                self.send_json({"error": str(exc)}, status=500)
            return
        if parsed.path.startswith("/exports/"):
            filename = urllib.parse.unquote(parsed.path.split("/exports/", 1)[1])
            path = EXPORTS_DIR / filename
            if not path.exists() or not path.is_file():
                self.send_error(404)
                return
            mime = mimetypes.guess_type(str(path))[0] or "video/mp4"
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/submit":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            self.send_json(submit_task(data))
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> None:
    port = find_free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Seedance 2.0 本地界面已启动：{url}")
    print("如果浏览器没有自动打开，请复制上面的地址到浏览器。按 Ctrl+C 退出。")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在退出...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
