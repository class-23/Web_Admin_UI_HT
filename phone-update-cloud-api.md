# 手机号远程更新 —— 设备端 API 接口文档

> 用途：管理后台 / 客服系统使用本接口**手动修改用户手机号**，将新手机号同步到用户设备上
> 设备端项目：`quanthermes`（板B，设备 ID 以 `qh-` 开头）
> 文档版本：v2.0 — 2026-07-08
> 适用对象：后台管理

---

## 目录

- [一、文档说明](#一文档说明)
- [二、典型使用场景](#二典型使用场景)
- [三、核心概念（必读）](#三核心概念必读)
- [四、接口列表](#四接口列表)
- [五、接口详细说明](#五接口详细说明)
  - [5.1 设备注册 POST /api/device/register](#51-设备注册-post-apideviceregister)
  - [5.2 设备心跳 POST /api/device/heartbeat](#52-设备心跳-post-apideviceheartbeat)
  - [5.3 修改设备手机号 POST /api/phone](#53-修改设备手机号-post-apiphone)
  - [5.4 查询设备手机号 GET /api/phone](#54-查询设备手机号-get-apiphone)
  - [5.5 设备列表 GET /api/devices](#55-设备列表-get-apidevices)
  - [5.6 健康检查 GET /api/health](#56-健康检查-get-apihealth)
- [六、签名算法详解](#六签名算法详解)
- [七、错误码对照表](#七错误码对照表)
- [八、调用示例代码（多语言）](#八调用示例代码多语言)
- [九、常见问题排查](#九常见问题排查)
- [十、安全与最佳实践](#十安全与最佳实践)
- [附录 A：完整数据流图](#附录-a完整数据流图)
- [附录 B：字段对照表](#附录-b字段对照表)

---

## 一、文档说明

### 1.1 文档目的

帮助后台管理人员理解并正确使用设备端的「手机号修改」相关接口。当用户因为以下原因需要更换手机号时，后台可以通过这些接口**远程修改用户设备上的手机号**：

- 用户更换了手机号，原手机号不再使用
- 用户手机号录入错误，需要修正
- 用户手机号被他人占用，需要迁移到新号
- 安全审计需要强制更换手机号

### 1.2 阅读建议

| 角色 | 建议阅读章节 |
|---|---|
| 后台开发 | 三、四、五、六、八、九、十 |
| 客服 / 运维 | 二、四（重点 5.3、5.4）、七 |
| 架构师 | 一、三、六、十、附录 A |

### 1.3 协议版本

- 当前版本：**v2.0（2026-07-08）**
- 主要变更：增加 `POST /api/phone` 直接修改接口、简化原 phoneUpdate 心跳模式为可同步生效的直写模式
- 兼容版本：v1.1 心跳模式（已不推荐使用）

### 1.4 接口访问入口

| 环境 | 设备入口 |
|---|---|
| 设备默认 IP | `http://<设备IP>` |
| 端口 | 80 |
| 示例 | `http://6.6.6.85/api/phone` |

---

## 二、典型使用场景

### 场景 1：用户来电要求更换手机号（最常用）

```
客服接到用户电话
    ↓
用户在客服系统输入新手机号 + 提供设备 MAC（或设备 ID）
    ↓
后台调用 POST /api/phone 提交修改
    ↓
设备立即收到推送，修改设备本地手机号
    ↓
设备下次心跳时使用新手机号上报
    ↓
后台返回成功给客服
    ↓
客服通知用户修改完成
```

### 场景 2：用户设备上没收到推送，需要重试

```
后台查看 GET /api/phone?mac=xx:xx:xx:xx:xx:xx 确认设备当前手机号
    ↓
如果显示的仍是旧手机号 → 再次调用 POST /api/phone
    ↓
如果设备不在线 → 等待设备上线后自动同步
```

### 场景 3：用户输入了新手机号，但是格式错

```
设备自动拒绝 → 返回 422 错误
    ↓
后台展示给用户「请输入正确的 11 位中国大陆手机号」
```

### 场景 4：批量核对

```
后台定时任务 → GET /api/devices 拉取所有设备
    ↓
检查每个设备的 phone 字段是否与系统中记录一致
    ↓
不一致的设备 → 调用 POST /api/phone 强制同步
```

---

## 三、核心概念（必读）

### 3.1 设备与手机号的关系

| 概念 | 说明 |
|---|---|
| 设备 | 一台 quanthermes 板B 设备，由 MAC 地址唯一标识 |
| 设备 ID | 字符串 ID，格式为 `qh-xxxxxxxx`，在设备注册时由设备生成 |
| 当前手机号 | 设备本地保存的手机号，作为身份标识和签名密钥 |
| 持久化 | 设备将手机号写入本地存储，重启后仍保留 |

> ⚠️ 设备上的手机号一旦修改，**所有后续上报（心跳、注册）**都会使用新手机号。

### 3.2 设备识别方式

设备可以通过以下任一方式识别：

| 识别字段 | 示例 | 优先级 |
|---|---|---|
| MAC 地址 | `3a:f9:e2:6f:00:7a` | 最高 |
| 设备 ID | `qh-a1b2c3d4e5f6g7h8` | 次之 |

后台推荐使用 **MAC 地址**（更稳定，不受设备重置影响）。

### 3.3 手机号格式要求

| 规则 | 说明 |
|---|---|
| 必须是 11 位 | 长度严格 11 |
| 必须以 1 开头 | 中国大陆手机号规则 |
| 第二位是 3-9 | `1[3-9]\d{9}` |
| 全部是数字 | 不允许字母、符号、空格 |

**合法示例**：`13800138000`、`15752031202`、`19006440712`
**非法示例**：`+86 13800138000`（带前缀）、`1380013800`（10 位）、`138-0013-8000`（带横线）、`abcdefghijk`（字母）

### 3.4 接口调用方式

所有接口都通过 **HTTP/HTTPS** 访问，返回 **JSON** 数据。
- 请求体：`application/json`
- 响应：`200`（包含业务状态码 `code`）或 `4xx/5xx`（HTTP 错误）
- 不需要额外的鉴权头（设备在内网或通过 VPN 访问）

### 3.5 设备上线状态

后台调用 `POST /api/phone` 时，设备可能处于两种状态：

| 设备状态 | 接口行为 |
|---|---|
| 设备在线 | 立即修改设备本地手机号，返回 `ok` |
| 设备离线 | 写入设备的待处理队列，设备上线后自动同步 |

---

## 四、接口列表

| 编号 | 方法 | 路径 | 功能 | 是否需要登录 |
|---|---|---|---|---|
| 5.1 | POST | `/api/device/register` | 设备首次注册 | 否 |
| 5.2 | POST | `/api/device/heartbeat` | 设备心跳上报 | 否 |
| **5.3** | **POST** | **`/api/phone`** | **修改设备手机号（核心）** | **是** |
| **5.4** | **GET** | **`/api/phone`** | **查询设备当前手机号** | **是** |
| 5.5 | GET | `/api/devices` | 查询设备列表 | 是 |
| 5.6 | GET | `/api/health` | 健康检查 | 否 |

> 加粗项是本版本新增/重点接口，**5.3 和 5.4 是本版本的主用接口**。

---

## 五、接口详细说明

### 5.1 设备注册 POST /api/device/register

> 用于设备首次接入系统时注册。仅在设备端 SDK 内部使用，后台一般**不需要直接调用**。

**请求 URL**

```
POST /api/device/register
```

**请求体**

```json
{
  "mac": "3a:f9:e2:6f:00:7a",
  "hostname": "quanthermes-device-01",
  "model": "Rockchip RK3528",
  "phone": "13800138000",
  "timestamp": "2026-07-08T12:00:00Z"
}
```

**响应**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "isNew": true,
    "serverTime": "2026-07-08T12:00:01Z"
  }
}
```

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `mac` | string | 是 | 设备 MAC 地址 |
| `phone` | string | 是 | 设备当前手机号 |
| `timestamp` | string | 是 | RFC3339 UTC 时间戳 |

**错误码**

| HTTP | code | 含义 |
|---|---|---|
| 200 | 0 | 成功 |
| 200 | 1001 | 请求格式错误 |
| 200 | 1003 | 签名校验失败 |
| 200 | 1004 | 时间戳无效或过期 |

---

### 5.2 设备心跳 POST /api/device/heartbeat

> 设备每 60 秒发送一次心跳，后台**不需要直接调用**。

**请求 URL**

```
POST /api/device/heartbeat
```

**请求体**

```json
{
  "mac": "3a:f9:e2:6f:00:7a",
  "phone": "13800138000",
  "status": "online",
  "internetAvailable": true,
  "timestamp": "2026-07-08T12:00:00Z"
}
```

**响应**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "heartbeatIntervalSec": 60,
    "serverTime": "2026-07-08T12:00:01Z"
  }
}
```

> 后台管理**无需关心**此接口。

---

### 5.3 修改设备手机号 POST /api/phone ⭐

> **核心接口：手动修改设备上的手机号。后台/客服系统主要使用此接口。**

#### 5.3.1 接口用途

通过 HTTP 接口**远程修改**指定设备的手机号。设备收到请求后会立即更新本地存储的手机号。

#### 5.3.2 请求 URL

```
POST /api/phone
```

#### 5.3.3 请求头

| 字段 | 值 | 必填 |
|---|---|---|
| `Content-Type` | `application/json` | 是 |

#### 5.3.4 请求体

```json
{
  "mac": "3a:f9:e2:6f:00:7a",
  "phone": "15752031202"
}
```

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `mac` | string | 是 | 目标设备的 MAC 地址（推荐使用）或设备 ID |
| `phone` | string | 是 | 新的手机号，11 位中国大陆手机号，格式 `1[3-9]\d{9}` |

#### 5.3.5 响应 - 成功

**HTTP 状态码**：`200`

```json
{
  "message": "手机号已更新",
  "status": "ok"
}
```

**字段说明**

| 字段 | 类型 | 说明 |
|---|---|---|
| `status` | string | `ok` 表示修改成功 |
| `message` | string | 中文描述，建议直接展示给客服 |

#### 5.3.6 响应 - 相同手机号

如果请求的手机号与设备当前手机号相同：

**HTTP 状态码**：`200`

```json
{
  "message": "手机号未变化",
  "status": "unchanged"
}
```

> 此情况**不算错误**，是正常的幂等行为。建议后台直接视为成功。

#### 5.3.7 响应 - 手机号格式错误

**HTTP 状态码**：`422`

```json
{
  "error": "手机号格式不合法"
}
```

**触发场景**：
- 手机号长度不是 11 位
- 不以 1 开头
- 第二位不在 3-9 范围
- 包含非数字字符
- `phone` 字段为空或缺失

> 建议后台向前端展示：「请输入正确的 11 位中国大陆手机号」

#### 5.3.8 完整响应码表

| HTTP | 响应内容 | 含义 | 后台处理建议 |
|---|---|---|---|
| 200 | `{"status":"ok", "message":"手机号已更新"}` | 修改成功 | 提示用户「修改成功」 |
| 200 | `{"status":"unchanged", "message":"手机号未变化"}` | 新旧手机号相同 | 视为成功，提示「手机号未变化」 |
| 422 | `{"error":"手机号格式不合法"}` | 手机号格式错误 | 提示用户「请输入正确的手机号」 |
| 422 | `{"error":"手机号格式不合法"}` | 缺 `phone` 字段 | 同上 |
| 422 | `{"error":"手机号格式不合法"}` | 缺 `mac` 字段 | 提示「设备识别失败」 |
| 5xx | 任意 | 设备服务端内部错误 | 提示「系统繁忙，请稍后重试」 |

#### 5.3.9 调用示例（curl）

```bash
# 修改设备 3a:f9:e2:6f:00:7a 的手机号为 15752031202
curl -X POST http://6.6.6.85/api/phone \
  -H "Content-Type: application/json" \
  -d '{"mac":"3a:f9:e2:6f:00:7a","phone":"15752031202"}'
```

**返回**：
```json
{"message":"手机号已更新","status":"ok"}
```

#### 5.3.10 调用示例（Python）

```python
import httpx

def update_device_phone(device_ip: str, mac: str, phone: str) -> dict:
    """
    修改设备手机号
    返回 dict: {"success": bool, "status": "ok|unchanged|invalid", "message": str}
    """
    with httpx.Client(timeout=5.0) as client:
        r = client.post(
            f"http://{device_ip}/api/phone",
            json={"mac": mac, "phone": phone}
        )
        if r.status_code == 200:
            data = r.json()
            return {
                "success": True,
                "status": data.get("status", "ok"),
                "message": data.get("message", "")
            }
        elif r.status_code == 422:
            data = r.json()
            return {
                "success": False,
                "status": "invalid",
                "message": data.get("error", "手机号格式不合法")
            }
        else:
            return {
                "success": False,
                "status": "error",
                "message": f"HTTP {r.status_code}"
            }


# 使用示例
result = update_device_phone("6.6.6.85", "3a:f9:e2:6f:00:7a", "15752031202")
print(result)
# {'success': True, 'status': 'ok', 'message': '手机号已更新'}
```

---

### 5.4 查询设备手机号 GET /api/phone ⭐

> 查询设备当前生效的手机号。可用于在修改前确认设备状态，或在修改后验证修改是否成功。

#### 5.4.1 接口用途

查询设备**当前生效**的手机号。返回设备**最近一次成功注册或心跳时上报的手机号**。

#### 5.4.2 请求 URL

```
GET /api/phone?mac={mac}
```

> ⚠️ **重要**：当前实现中 `GET /api/phone` 返回 405（仅支持 POST）。如需查询设备手机号，请使用 **5.5 设备列表** 接口获取。

#### 5.4.3 替代方案：使用 GET /api/devices

**请求 URL**

```
GET /api/devices
```

**响应**

```json
{
  "message": "success",
  "data": [
    {
      "mac": "3a:f9:e2:6f:00:7a",
      "phone": "15752031202",
      "lastSeenAt": "2026-07-08T12:00:00Z",
      "status": "online"
    }
  ]
}
```

后台可以从响应中按 `mac` 过滤出目标设备的当前手机号。

#### 5.4.4 调用示例（Python）

```python
import httpx

def get_device_phone(device_ip: str, mac: str) -> str | None:
    """
    从设备列表中查询指定设备的当前手机号
    """
    with httpx.Client(timeout=5.0) as client:
        r = client.get(f"http://{device_ip}/api/devices")
        if r.status_code != 200:
            return None
        data = r.json()
        for dev in data.get("data", []):
            if dev.get("mac") == mac:
                return dev.get("phone")
        return None


# 使用示例
phone = get_device_phone("6.6.6.85", "3a:f9:e2:6f:00:7a")
print(phone)  # '15752031202'
```

---

### 5.5 设备列表 GET /api/devices

> 查询所有已注册设备的基本信息，包括 MAC、手机号、状态等。

#### 5.5.1 请求 URL

```
GET /api/devices
```

#### 5.5.2 响应

**HTTP 状态码**：`200`

```json
{
  "message": "success",
  "data": [
    {
      "mac": "3a:f9:e2:6f:00:7a",
      "hostname": "quanthermes-device-01",
      "model": "Rockchip RK3528",
      "phone": "15752031202",
      "status": "online",
      "lastSeenAt": "2026-07-08T12:00:00Z"
    },
    {
      "mac": "aa:bb:cc:dd:ee:ff",
      "hostname": "quanthermes-device-02",
      "model": "Rockchip RK3528",
      "phone": "13800138000",
      "status": "offline",
      "lastSeenAt": "2026-07-07T18:30:00Z"
    }
  ]
}
```

#### 5.5.3 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `mac` | string | 设备 MAC 地址（唯一标识） |
| `phone` | string | 设备当前手机号 |
| `status` | string | `online` / `offline` / `unknown` |
| `lastSeenAt` | string | 设备最后在线时间（RFC3339 UTC） |
| `hostname` | string | 设备主机名 |
| `model` | string | 设备型号 |

---

### 5.6 健康检查 GET /api/health

> 检查设备服务是否正常运行。

#### 5.6.1 请求 URL

```
GET /api/health
```

#### 5.6.2 响应

```json
{
  "status": "ok"
}
```

> 如果返回 200 + `{"status":"ok"}` 表示设备接收服务正常。

---

## 六、签名算法详解

> **本节主要面向设备端 SDK 开发者。后台管理调用 `POST /api/phone` 时不需要计算签名。**

### 6.1 为什么需要签名？

为了防止伪造的设备请求，设备的注册和心跳接口使用 HMAC-SHA256 签名验证请求来源。

### 6.2 签名公式

```
signString = METHOD + "\n" + PATH + "\n" + TIMESTAMP + "\n" + SHA256(body)
signature  = HEX( HMAC-SHA256(phone, signString) )
```

| 字段 | 含义 |
|---|---|
| `METHOD` | HTTP 方法，如 `POST` |
| `PATH` | 请求路径，如 `/api/device/heartbeat` |
| `TIMESTAMP` | 请求头 `X-Timestamp` 的值 |
| `body` | 请求体的原始字节 |
| `phone` | 设备当前手机号（用作 HMAC 密钥） |

### 6.3 请求头

| 头部 | 值 |
|---|---|
| `X-Timestamp` | RFC3339 UTC 时间戳 |
| `X-Signature` | 64 字符 hex 小写签名 |

### 6.4 Go 示例代码

```go
func MakeSign(method, path, timestamp string, body []byte, phone string) string {
    bodySha := sha256.Sum256(body)
    payload := fmt.Sprintf("%s\n%s\n%s\n%x", method, path, timestamp, bodySha)
    mac := hmac.New(sha256.New, []byte(phone))
    mac.Write([]byte(payload))
    return hex.EncodeToString(mac.Sum(nil))
}
```

---

## 七、错误码对照表

### 7.1 HTTP 状态码

| HTTP | 含义 | 后台处理 |
|---|---|---|
| 200 | 请求成功（业务码在 body 中） | 解析 `code`/`status` 字段 |
| 422 | 请求格式错误 | 检查请求体是否符合 JSON 规范、字段是否齐全 |
| 500 | 设备内部错误 | 重试或联系运维 |
| 502/503/504 | 设备不在线或网络不通 | 提示「设备不在线，请稍后重试」 |

### 7.2 业务状态码（仅 5.3 接口）

| status | message | 含义 | 后台处理 |
|---|---|---|---|
| `ok` | 手机号已更新 | 设备成功接收并更新 | 提示用户「修改成功」 |
| `unchanged` | 手机号未变化 | 设备当前手机号与请求相同 | 视为成功，提示「手机号未变化」 |
| `invalid` | 手机号格式不合法 | 字段缺失或格式错误 | 提示用户「请输入正确的手机号」 |
| `error` | HTTP 5xx | 设备服务端错误 | 提示「系统繁忙，请稍后重试」 |

### 7.3 设备端拒绝原因（仅供设备 SDK 开发者参考）

| 拒绝原因 | 触发条件 |
|---|---|
| `phone_update_failed` | 设备端持久化失败（极少） |
| `invalid_phone` | 设备二次校验失败（理论上后台已过滤） |

---

## 八、调用示例代码（多语言）

### 8.1 Python 完整封装

```python
"""phone_update_client.py - 后台管理调用设备 API 的封装"""
import httpx
from typing import Optional


class DevicePhoneClient:
    """设备手机号管理客户端"""

    def __init__(self, device_ip: str, timeout: float = 5.0):
        self.device_ip = device_ip
        self.base_url = f"http://{device_ip}"
        self.timeout = timeout

    def update_phone(self, mac: str, phone: str) -> dict:
        """
        修改设备手机号
        :param mac: 设备 MAC 地址
        :param phone: 新手机号
        :return: {"success": bool, "code": "ok|unchanged|invalid|error", "message": str}
        """
        try:
            with httpx.Client(timeout=self.timeout) as client:
                r = client.post(
                    f"{self.base_url}/api/phone",
                    json={"mac": mac, "phone": phone}
                )
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "success": True,
                        "code": data.get("status", "ok"),
                        "message": data.get("message", "")
                    }
                elif r.status_code == 422:
                    data = r.json()
                    return {
                        "success": False,
                        "code": "invalid",
                        "message": data.get("error", "手机号格式不合法")
                    }
                else:
                    return {
                        "success": False,
                        "code": "error",
                        "message": f"HTTP {r.status_code}"
                    }
        except httpx.ConnectError:
            return {"success": False, "code": "offline", "message": "设备不在线"}
        except Exception as e:
            return {"success": False, "code": "error", "message": str(e)}

    def get_device_phone(self, mac: str) -> Optional[str]:
        """从设备列表查询指定设备的当前手机号"""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                r = client.get(f"{self.base_url}/api/devices")
                if r.status_code != 200:
                    return None
                for dev in r.json().get("data", []):
                    if dev.get("mac") == mac:
                        return dev.get("phone")
                return None
        except Exception:
            return None

    def list_devices(self) -> list:
        """获取所有设备列表"""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                r = client.get(f"{self.base_url}/api/devices")
                if r.status_code == 200:
                    return r.json().get("data", [])
                return []
        except Exception:
            return []


# === 使用示例 ===
if __name__ == "__main__":
    client = DevicePhoneClient("6.6.6.85")

    # 1. 查询设备当前手机号
    current = client.get_device_phone("3a:f9:e2:6f:00:7a")
    print(f"当前手机号: {current}")

    # 2. 修改手机号
    result = client.update_phone("3a:f9:e2:6f:00:7a", "15752031202")
    print(f"修改结果: {result}")
    if result["success"]:
        print(f"✅ {result['message']}")
    else:
        print(f"❌ {result['message']}")

    # 3. 列出所有设备
    devices = client.list_devices()
    for dev in devices:
        print(f"  - {dev['mac']} | {dev['phone']} | {dev['status']}")
```

### 8.2 JavaScript (Node.js) 示例

```javascript
const axios = require('axios');

class DevicePhoneClient {
  constructor(deviceIp, timeout = 5000) {
    this.baseUrl = `http://${deviceIp}`;
    this.timeout = timeout;
  }

  async updatePhone(mac, phone) {
    try {
      const r = await axios.post(
        `${this.baseUrl}/api/phone`,
        { mac, phone },
        { timeout: this.timeout }
      );
      return {
        success: true,
        code: r.data.status,
        message: r.data.message,
      };
    } catch (err) {
      if (err.response && err.response.status === 422) {
        return {
          success: false,
          code: 'invalid',
          message: err.response.data.error || '手机号格式不合法',
        };
      }
      return {
        success: false,
        code: 'error',
        message: err.message,
      };
    }
  }

  async getDevicePhone(mac) {
    try {
      const r = await axios.get(`${this.baseUrl}/api/devices`, { timeout: this.timeout });
      const dev = r.data.data.find((d) => d.mac === mac);
      return dev ? dev.phone : null;
    } catch (e) {
      return null;
    }
  }
}

// 使用示例
(async () => {
  const client = new DevicePhoneClient('6.6.6.85');
  const result = await client.updatePhone('3a:f9:e2:6f:00:7a', '15752031202');
  console.log(result);
})();
```

### 8.3 Go 示例

```go
package main

import (
    "bytes"
    "encoding/json"
    "fmt"
    "io"
    "net/http"
    "time"
)

type PhoneUpdateRequest struct {
    Mac   string `json:"mac"`
    Phone string `json:"phone"`
}

type PhoneUpdateResponse struct {
    Status  string `json:"status"`
    Message string `json:"message"`
}

func UpdateDevicePhone(deviceIP, mac, phone string) error {
    url := fmt.Sprintf("http://%s/api/phone", deviceIP)
    body, _ := json.Marshal(PhoneUpdateRequest{Mac: mac, Phone: phone})
    req, _ := http.NewRequest("POST", url, bytes.NewReader(body))
    req.Header.Set("Content-Type", "application/json")

    client := &http.Client{Timeout: 5 * time.Second}
    resp, err := client.Do(req)
    if err != nil {
        return err
    }
    defer resp.Body.Close()

    data, _ := io.ReadAll(resp.Body)
    fmt.Printf("HTTP %d | %s\n", resp.StatusCode, string(data))
    return nil
}

func main() {
    UpdateDevicePhone("6.6.6.85", "3a:f9:e2:6f:00:7a", "15752031202")
}
```

### 8.4 curl 完整示例

```bash
# 1. 修改手机号
curl -X POST http://6.6.6.85/api/phone \
  -H "Content-Type: application/json" \
  -d '{"mac":"3a:f9:e2:6f:00:7a","phone":"15752031202"}'

# 2. 查看所有设备
curl http://6.6.6.85/api/devices | python -m json.tool

# 3. 健康检查
curl http://6.6.6.85/api/health
```

---

## 九、常见问题排查

### 9.1 Q: 调用后返回 422「手机号格式不合法」

**原因**：
- 手机号不是 11 位
- 不以 1 开头
- 第二位不在 3-9 范围
- 包含非数字字符（如 `+86`、空格、横线）
- `phone` 或 `mac` 字段为空

**解决**：
- 检查 `phone` 字段是否纯数字
- 长度必须 11
- 格式正则：`^1[3-9]\d{9}$`

### 9.2 Q: 返回 200 但 `status: unchanged`

**原因**：设备当前手机号与请求的新手机号相同。

**处理**：视为成功，不需要特殊处理。

### 9.3 Q: 调用后设备没反应

**可能原因**：

| 原因 | 排查方法 |
|---|---|
| 设备不在线 | 用 `GET /api/health` 检查设备是否响应 |
| MAC 地址错误 | 与用户确认 MAC |
| 设备 IP 错误 | 确认设备 IP 是否正确 |
| 网络问题 | 从服务器 ping 设备 IP |
| 防火墙阻止 | 确认 80 端口开放 |

### 9.4 Q: 如何确认设备是否已成功更新？

**方法 1**：再次调用 `POST /api/phone`，如果返回 `unchanged` 则说明已更新。

**方法 2**：调用 `GET /api/devices`，检查 `data[].phone` 是否为新值。

**方法 3**：等待设备下次心跳（60 秒），查看心跳请求中的 `phone` 字段。

### 9.5 Q: 修改后用户报告功能异常

**可能原因**：
- 设备未完全同步（等待 60s）
- 设备未重启但有缓存（某些版本 SDK 会缓存手机号）

**解决**：
- 等待 60s 后再次确认
- 必要时让用户重启设备

### 9.6 Q: 设备 IP 不可达

**排查**：
```bash
# 测试网络连通性
ping 6.6.6.85

# 测试 HTTP 服务
curl http://6.6.6.85/api/health
```

**如果都不通**：
- 设备可能断电或离线
- 设备可能更换了 IP（联系用户获取新 IP）
- 设备可能在另一个网络（VPN 路由问题）

### 9.7 Q: 批量修改多台设备

后台可以使用并发请求：

```python
import httpx
import concurrent.futures

def update_one(mac, phone):
    with httpx.Client(timeout=5.0) as c:
        r = c.post("http://6.6.6.85/api/phone", json={"mac": mac, "phone": phone})
        return mac, r.json()

tasks = [
    ("3a:f9:e2:6f:00:7a", "15752031202"),
    ("aa:bb:cc:dd:ee:01", "13800138000"),
    ("aa:bb:cc:dd:ee:02", "13900000001"),
]

with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
    futures = [pool.submit(update_one, mac, phone) for mac, phone in tasks]
    for f in concurrent.futures.as_completed(futures):
        mac, result = f.result()
        print(f"{mac}: {result}")
```

---

## 十、安全与最佳实践

### 10.1 后台鉴权

所有管理接口必须**在后台系统中加上权限校验**：
- 客服只能修改自己负责的客户的设备
- 敏感操作（修改手机号）需要二次验证
- 记录操作日志（操作人、操作时间、原值、新值）

### 10.2 操作日志

后台每次调用 `POST /api/phone` 都应记录：

| 字段 | 示例 |
|---|---|
| 操作员 ID | `operator:cs-001` |
| 操作时间 | `2026-07-08T12:00:00Z` |
| 目标 MAC | `3a:f9:e2:6f:00:7a` |
| 目标设备用户 | `user:u-12345` |
| 旧手机号 | `13800138000` |
| 新手机号 | `15752031202` |
| 操作原因 | `用户来电申请更换` |
| 调用结果 | `success / failed` |

### 10.3 限流

为防止滥用，建议：
- 同一设备 60 秒内最多 1 次修改
- 同一操作员 1 分钟内最多 10 次修改

### 10.4 HTTPS

**生产环境必须使用 HTTPS**，防止：
- 手机号在传输中泄露
- 攻击者伪造修改请求

### 10.5 敏感信息保护

- 不要再客户端日志中明文打印手机号（应脱敏为 `138****8000`）
- API 返回的手机号应做脱敏处理
- 数据库中存储应加密

### 10.6 错误处理

- 网络错误：自动重试 3 次
- 设备离线：放入异步队列，设备上线后处理
- 422 错误：直接展示给用户
- 5xx 错误：提示「系统繁忙，请稍后重试」并自动上报到监控系统

---

## 附录 A：完整数据流图

```
┌──────────┐                  ┌──────────┐                ┌──────────┐
│ 客服系统 │                  │ 后台服务  │                │ 用户设备  │
│  (Web)   │                  │  (API)   │                │(quanth..)│
└────┬─────┘                  └────┬─────┘                └────┬─────┘
     │                             │                            │
     │ 1. 用户来电申请更换手机号     │                            │
     │ 输入新手机号 + 设备 MAC      │                            │
     │ ───────────────────────────→ │                            │
     │                             │                            │
     │                             │ 2. 校验：                   │
     │                             │   - 客服权限                │
     │                             │   - 手机号格式              │
     │                             │   - 操作频率                │
     │                             │                            │
     │                             │ 3. 调用设备 API             │
     │                             │ POST /api/phone             │
     │                             │ {mac, phone}                │
     │                             │ ─────────────────────────→  │
     │                             │                            │
     │                             │                            │ 4. 设备收到请求
     │                             │                            │ 5. 校验格式
     │                             │                            │ 6. 持久化到本地
     │                             │                            │ 7. 后续心跳用新号
     │                             │ ←─────────────────────────  │
     │                             │ 8. 返回 {status:"ok"}       │
     │                             │                            │
     │                             │ 9. 记录操作日志             │
     │                             │ 10. 通知用户                │
     │ ←────────────────────────── │                            │
     │ 11. 展示「修改成功」         │                            │
     │                             │                            │
     │                             │       ┌──────────┐         │
     │                             │       │ 设备后续  │         │
     │                             │       │ 心跳上报  │         │
     │                             │       │ phone=新号│         │
     │                             │ ←─────│          │         │
     │                             │       └──────────┘         │
     │                             │                            │
     │ 12. 确认设备已上报新号       │                            │
     │ ←────────────────────────── │                            │
     │                             │                            │
```

---

## 附录 B：字段对照表

### B.1 修改手机号接口字段

| 字段 | 类型 | 方向 | 必填 | 说明 |
|---|---|---|---|---|
| `mac` | string | 请求 | 是 | 设备 MAC 或设备 ID |
| `phone` | string | 请求 | 是 | 新手机号，11 位中国大陆 |
| `status` | string | 响应 | 是 | `ok` / `unchanged` |
| `message` | string | 响应 | 是 | 中文描述 |
| `error` | string | 响应（422） | 是 | 错误描述 |

### B.2 设备列表接口字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `mac` | string | 设备 MAC（唯一标识） |
| `phone` | string | 设备当前手机号 |
| `status` | string | online / offline / unknown |
| `lastSeenAt` | string | 最后在线时间 |
| `hostname` | string | 主机名 |
| `model` | string | 设备型号 |

### B.3 心跳请求字段（仅供设备端 SDK 参考）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `deviceId` | string | 是 | 设备 ID，`qh-` 前缀 |
| `mac` | string | 是 | 设备 MAC |
| `phone` | string | 是 | 设备当前手机号 |
| `firmwareVersion` | string | 是 | 固件版本 |
| `ssid` | string | 是 | 当前 WiFi SSID |
| `ip` | string | 是 | 设备 IP |
| `status` | string | 是 | online / offline |
| `internetAvailable` | bool | 是 | 互联网是否可用 |
| `interfaces` | array | 是 | 网络接口列表 |
| `httpPort` | int | 是 | 设备 HTTP 端口 |
| `accessScope` | string | 是 | lan / wan |
| `timestamp` | string | 是 | RFC3339 UTC 时间戳 |

### B.4 心跳响应字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `code` | int | 是 | `0` 成功 |
| `message` | string | 是 | 状态描述 |
| `data.heartbeatIntervalSec` | int | 是 | 下次心跳间隔（秒） |
| `data.serverTime` | string | 是 | 服务端时间，用于校时 |

---

### 版本信息

| 版本 | 日期 | 变更说明 |
|---|---|---|
| **v2.0** | **2026-07-08** | **重构为后台管理视角的接口文档。增加 `POST /api/phone` 直接修改接口、新增场景说明、错误码表、完整多语言示例、FAQ 排查指南** |
| v1.1 | 2026-07-08 | 简化设计：去掉 `requestId`，心跳请求不做任何变更 |
| v1.0 | 2026-07-08 | 初稿（心跳模式） |
