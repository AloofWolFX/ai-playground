#!/usr/bin/env python3
"""
Seedance 2.0 video generation test script for Modelverse.

Usage:
    python seedance2_test.py

This script does not save your API key. It asks for the key at runtime,
submits a Seedance 2.0 task, polls until completion, prints the video URL(s),
and optionally downloads the generated video into ../exports/.
"""

from __future__ import annotations

import getpass
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

MODEL_NAME = "doubao-seedance-2-0-260128"
DEFAULT_BASE_URL = "https://api.modelverse.cn"
DEFAULT_DURATION = 5
DEFAULT_RESOLUTION = "720p"
DEFAULT_POLL_INTERVAL = 10
DEFAULT_TIMEOUT_MINUTES = 20

SCRIPT_DIR = Path(__file__).resolve().parent
VIDEO_DIR = SCRIPT_DIR.parent
JOBS_DIR = VIDEO_DIR / "jobs"
EXPORTS_DIR = VIDEO_DIR / "exports"


def ask_text(label: str, default: Optional[str] = None, required: bool = False) -> str:
    while True:
        suffix = f" [{default}]" if default is not None else ""
        value = input(f"{label}{suffix}: ").strip()
        if not value and default is not None:
            return default
        if value or not required:
            return value
        print("这个字段不能为空，请重新输入。")


def ask_bool(label: str, default: bool = False) -> bool:
    default_text = "Y/n" if default else "y/N"
    value = input(f"{label} [{default_text}]: ").strip().lower()
    if not value:
        return default
    return value in {"y", "yes", "true", "1", "是", "好"}


def ask_int(label: str, default: int, min_value: Optional[int] = None) -> int:
    while True:
        raw = ask_text(label, str(default))
        try:
            value = int(raw)
            if min_value is not None and value < min_value:
                print(f"请输入不小于 {min_value} 的整数。")
                continue
            return value
        except ValueError:
            print("请输入整数。")


def normalize_base_url(base_url: str) -> str:
    base_url = base_url.strip().rstrip("/")
    if not base_url:
        return DEFAULT_BASE_URL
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
        raise RuntimeError(f"HTTP {exc.code} 请求失败：{body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"网络请求失败：{exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("接口返回的不是合法 JSON。") from exc


def submit_task(
    base_url: str,
    api_key: str,
    prompt: str,
    duration: int,
    resolution: str,
    generate_audio: bool,
    camera_fixed: bool,
    watermark: bool,
    draft: bool,
) -> Dict[str, Any]:
    url = f"{base_url}/v1/tasks/submit"
    payload = {
        "model": MODEL_NAME,
        "input": {
            "content": [
                {
                    "type": "text",
                    "text": prompt,
                }
            ]
        },
        "parameters": {
            "generate_audio": generate_audio,
            "duration": duration,
            "execution_expires_after": 3600,
            "resolution": resolution,
            "camera_fixed": camera_fixed,
            "watermark": watermark,
            "draft": draft,
        },
    }
    return request_json("POST", url, api_key, payload)


def get_task_status(base_url: str, api_key: str, task_id: str) -> Dict[str, Any]:
    query = urllib.parse.urlencode({"task_id": task_id})
    url = f"{base_url}/v1/tasks/status?{query}"
    return request_json("GET", url, api_key)


def extract_task_id(response: Dict[str, Any]) -> str:
    task_id = response.get("output", {}).get("task_id")
    if not task_id:
        raise RuntimeError(f"没有从提交响应中找到 output.task_id，完整响应：{json.dumps(response, ensure_ascii=False, indent=2)}")
    return task_id


def poll_until_done(
    base_url: str,
    api_key: str,
    task_id: str,
    poll_interval: int,
    timeout_minutes: int,
) -> Dict[str, Any]:
    deadline = time.time() + timeout_minutes * 60
    last_status = None

    while True:
        response = get_task_status(base_url, api_key, task_id)
        output = response.get("output", {})
        status = output.get("task_status", "Unknown")

        if status != last_status:
            print(f"任务状态：{status}")
            last_status = status
        else:
            print(f"任务仍在 {status}，继续等待...")

        if status in {"Success", "Failure", "Expired"}:
            return response

        if time.time() >= deadline:
            raise TimeoutError(f"等待超过 {timeout_minutes} 分钟，停止轮询。task_id={task_id}")

        time.sleep(poll_interval)


def save_job_record(task_id: str, prompt: str, submit_response: Dict[str, Any], final_response: Dict[str, Any]) -> Path:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL_NAME,
        "task_id": task_id,
        "prompt": prompt,
        "submit_response": submit_response,
        "final_response": final_response,
    }
    path = JOBS_DIR / f"seedance2_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_id}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def download_file(url: str, output_path: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        output_path.write_bytes(resp.read())


def download_videos(urls: List[str], task_id: str) -> List[Path]:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    saved_paths: List[Path] = []
    for index, url in enumerate(urls, start=1):
        suffix = Path(urllib.parse.urlparse(url).path).suffix or ".mp4"
        output_path = EXPORTS_DIR / f"seedance2_{task_id}_{index}{suffix}"
        print(f"正在下载视频 {index}: {url}")
        download_file(url, output_path)
        saved_paths.append(output_path)
        print(f"已保存：{output_path}")
    return saved_paths


def main() -> None:
    print("Seedance 2.0 / Modelverse 视频生成测试")
    print("API Key 只在本次运行中使用，不会写入文件。")
    print()

    api_key = getpass.getpass("请输入 API Key: ").strip()
    if not api_key:
        raise SystemExit("API Key 不能为空。")

    base_url = normalize_base_url(ask_text("请输入 Base URL", DEFAULT_BASE_URL))
    prompt = ask_text("请输入视频 prompt", required=True)

    print("\n可选参数，不确定就直接回车使用默认值。")
    duration = ask_int("视频时长 duration（秒）", DEFAULT_DURATION, min_value=1)
    resolution = ask_text("分辨率 resolution", DEFAULT_RESOLUTION)
    generate_audio = ask_bool("是否生成音频 generate_audio", default=True)
    camera_fixed = ask_bool("是否固定镜头 camera_fixed", default=False)
    watermark = ask_bool("是否添加水印 watermark", default=False)
    draft = ask_bool("是否草稿模式 draft", default=False)
    poll_interval = ask_int("轮询间隔 poll interval（秒）", DEFAULT_POLL_INTERVAL, min_value=3)
    timeout_minutes = ask_int("最长等待 timeout（分钟）", DEFAULT_TIMEOUT_MINUTES, min_value=1)

    print("\n正在提交任务...")
    submit_response = submit_task(
        base_url=base_url,
        api_key=api_key,
        prompt=prompt,
        duration=duration,
        resolution=resolution,
        generate_audio=generate_audio,
        camera_fixed=camera_fixed,
        watermark=watermark,
        draft=draft,
    )
    task_id = extract_task_id(submit_response)
    print(f"提交成功，task_id: {task_id}")

    print("\n开始轮询任务状态...")
    final_response = poll_until_done(base_url, api_key, task_id, poll_interval, timeout_minutes)
    output = final_response.get("output", {})
    status = output.get("task_status")

    record_path = save_job_record(task_id, prompt, submit_response, final_response)
    print(f"\n任务记录已保存：{record_path}")

    if status == "Success":
        urls = output.get("urls") or []
        print("\n生成成功！视频 URL：")
        for url in urls:
            print(url)

        if urls and ask_bool("是否下载视频到 02_video_production/exports", default=True):
            try:
                download_videos(urls, task_id)
            except Exception as exc:
                print(f"下载失败，但视频 URL 已生成。错误：{exc}")
    else:
        print("\n任务未成功。完整响应如下：")
        print(json.dumps(final_response, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已取消。")
    except Exception as exc:
        print(f"\n出错：{exc}")
        raise
