"""商汤日日新 SenseNova 图片接口封装（纯标准库，无第三方依赖）。

接口：
    POST <base>/images/generations   文生图
    POST <base>/images/edits         图生图（参考图 + 提示词，参考图走 Base64 Data-URL）

API Key 读取顺序：
    1. 环境变量 SENSENOVA_API_KEY
    2. <仓库根>/.workbuddy/sensenova.env 里的 SENSENOVA_API_KEY=...
该 env 文件已被 .gitignore 忽略，不要把 key 写进仓库。
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_ENV_FILE = os.path.join(ROOT, ".workbuddy", "sensenova.env")

DEFAULT_MODEL = "sensenova-u1.6-lite"
DEFAULT_BASE_URL = "https://token.sensenova.cn/v1"

# 全局限速：图片接口有 RPM 限制（超了返回 429 rpm exhausted），
# 并发请求共享一个"最早下次发起时间"，默认两次请求至少间隔 4 秒。
_MIN_INTERVAL = float(os.environ.get("SENSENOVA_MIN_INTERVAL", "4"))
_throttle_lock = __import__("threading").Lock()
_next_call = [0.0]


def _throttle():
    with _throttle_lock:
        now = time.time()
        wait = _next_call[0] - now
        if wait > 0:
            time.sleep(wait)
        _next_call[0] = time.time() + _MIN_INTERVAL


def load_config():
    """返回 (key, base_url, model)。env 文件优先级低于环境变量。"""
    key = os.environ.get("SENSENOVA_API_KEY", "")
    base = os.environ.get("SENSENOVA_BASE_URL", "")
    model = os.environ.get("SENSENOVA_IMAGE_MODEL", "")
    env_file = os.environ.get("SENSENOVA_ENV_FILE", DEFAULT_ENV_FILE)
    if os.path.exists(env_file):
        for line in open(env_file, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "SENSENOVA_API_KEY" and not key:
                key = v
            elif k == "SENSENOVA_BASE_URL" and not base:
                base = v
            elif k == "SENSENOVA_IMAGE_MODEL" and not model:
                model = v
    if not key:
        raise SystemExit("缺少 SENSENOVA_API_KEY（环境变量或 .workbuddy/sensenova.env）")
    return key, base or DEFAULT_BASE_URL, model or DEFAULT_MODEL


def _post(path, payload, key, base_url, timeout=300, retries=6):
    url = base_url.rstrip("/") + path
    data = json.dumps(payload).encode("utf-8")
    last = None
    for attempt in range(retries):
        _throttle()
        req = urllib.request.Request(
            url, data=data,
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            last = "HTTP %d: %s" % (e.code, body[:600])
            # 限流 / 服务端抖动：指数退避重试（429 至少等 15s）
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(max(15, 10 * (attempt + 1)))
                continue
            raise SystemExit(last)
        except Exception as e:  # 网络抖动
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(10 * (attempt + 1))
    raise SystemExit("重试 %d 次仍失败 — %s" % (retries, last))


def _data_url(path):
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def _png_from_response(body, out_path):
    item = (body.get("data") or [{}])[0]
    if item.get("b64_json"):
        raw = base64.b64decode(item["b64_json"])
    elif item.get("url"):
        with urllib.request.urlopen(item["url"], timeout=180) as r:
            raw = r.read()
    else:
        raise SystemExit("响应里没有图片：%s" % json.dumps(body, ensure_ascii=False)[:600])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(raw)
    return len(raw)


def generate(prompt, out_path, size="1024x1024", model=None, watermark=False,
             prompt_extend=False, extra=None):
    """文生图，图片写到 out_path，返回字节数。"""
    key, base, default_model = load_config()
    payload = {
        "model": model or default_model,
        "prompt": prompt,
        "n": 1,
        "size": size,
        "output_format": "png",
        "response_format": "b64_json",
        "watermark": watermark,
        "prompt_extend": prompt_extend,
    }
    if extra:
        payload.update(extra)
    return _png_from_response(_post("/images/generations", payload, key, base), out_path)


def edit(prompt, image_paths, out_path, size="1024x1024", model=None, watermark=False,
         prompt_extend=False, extra=None):
    """图生图：image_paths[0] 通常是要改的拼图，其余为参考图。"""
    key, base, default_model = load_config()
    payload = {
        "model": model or default_model,
        "images": [{"image_url": _data_url(p)} for p in image_paths],
        "prompt": prompt,
        "n": 1,
        "size": size,
        "output_format": "png",
        "response_format": "b64_json",
        "watermark": watermark,
        "prompt_extend": prompt_extend,
    }
    if extra:
        payload.update(extra)
    return _png_from_response(_post("/images/edits", payload, key, base), out_path)
