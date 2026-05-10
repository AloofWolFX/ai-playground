# Seedance 2.0 视频生成 UI

这是一个本地运行的 Seedance 2.0 / Modelverse 视频生成测试工具。运行 Python 脚本后，会自动打开一个本地网页界面，你可以在界面中填写 API Key、Base URL、Prompt、首帧图片 URL 和视频参数，点击生成后查看任务状态，并在生成完成后直接预览视频。

## 文件

```text
02_video_production/scripts/seedance2_ui.py
```

保留的命令行测试脚本：

```text
02_video_production/scripts/seedance2_test.py
```

主要推荐使用 `seedance2_ui.py`。

## 功能

- 本地网页 UI，不需要安装前端框架。
- API Key 只在本次运行中使用，不写入文件。
- Base URL 默认是 `https://api.modelverse.cn`，可在界面中修改。
- 支持输入 Prompt 和首帧图片 URL。
- 支持配置视频时长、分辨率、是否生成音频、是否固定镜头、是否添加水印、是否草稿模式。
- 自动提交异步任务并轮询任务状态。
- 成功后显示视频 URL，并在页面中预览视频。
- 可选择把视频下载到 `02_video_production/exports/`。
- 任务结果会记录到 `02_video_production/jobs/`。

## 运行方式

进入脚本目录：

```bash
cd "D:\Big Project\Test\AI-Lab\02_video_production\scripts"
```

运行：

```bash
python seedance2_ui.py
```

如果 Windows 中 `python` 不可用，可以尝试：

```bash
py seedance2_ui.py
```

运行后会自动打开浏览器。如果没有自动打开，终端里会显示一个本地地址，例如：

```text
http://127.0.0.1:xxxxx
```

复制这个地址到浏览器即可。

## 界面参数说明

`API Key` 是 Modelverse API Key。脚本不会保存它，但浏览器页面运行期间会把它保存在页面内存中用于提交和轮询任务。

`Base URL` 默认是：

```text
https://api.modelverse.cn
```

脚本实际提交接口为：

```text
https://api.modelverse.cn/v1/tasks/submit
```

任务状态查询接口为：

```text
https://api.modelverse.cn/v1/tasks/status?task_id=<task_id>
```

`Prompt` 是视频生成提示词。

`首帧图片 URL` 是传给模型的 `image_url`，role 为 `first_frame`。这个 URL 必须是公网可访问的图片地址，不能是本机 `C:\...` 路径。

## 请求结构

脚本提交的核心 payload 类似：

```json
{
  "model": "doubao-seedance-2-0-260128",
  "input": {
    "content": [
      {
        "type": "text",
        "text": "你的 prompt"
      },
      {
        "type": "image_url",
        "image_url": {
          "url": "你的首帧图片 URL"
        },
        "role": "first_frame"
      }
    ]
  },
  "parameters": {
    "generate_audio": true,
    "duration": 5,
    "execution_expires_after": 3600,
    "resolution": "720p",
    "camera_fixed": false,
    "watermark": false,
    "draft": false
  }
}
```

## GitHub 上传注意事项

不要上传真实 API Key、`.env`、生成的视频文件和任务日志。当前根目录 `.gitignore` 已默认忽略 `02_video_production/exports/` 和部分 jobs 日志。后续如果 jobs 中包含敏感返回信息，也建议不要上传。

## 后续可扩展方向

后续可以继续增加本地图片上传、自动把图片上传到对象存储、参考视频 URL、参考音频 URL、批量任务、Prompt 模板库、任务历史列表、失败重试和多模型切换。
