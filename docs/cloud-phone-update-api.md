# 手机号远程更新 —— 云端 API 接口文档

> **文档版本**: v1.0.0
> **最后更新**: 2026-07-08
> **服务端**: 管理后台 `https://admim.quantclaw.vip`
> **调用端**: 用户端服务器 `keli.quantclaw.vip`

---

## 1. 概述

管理员在管理后台修改设备归属手机号后，若设备暂时不可达，更新数据写入 Redis 队列。用户端服务器通过本 API 拉取待处理的更新，并推送到设备完成最终变更。

### 数据流

```
管理后台                   云端 API                    用户端服务器
  │                          │                           │
  ├─ 管理员修改手机号 ──────→ │                           │
  │                          ├─ 写入 Redis 队列 ────────→ │  ← 轮询拉取
  │                          │                           ├─ 推送到设备
  │                          │ ←── 确认已应用 ────────── │
  │                          │                           │
```

---

## 2. 接口列表

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/cloud/phone-updates/` | 获取待处理的手机号更新列表 |
| GET | `/api/v1/cloud/phone-updates/<id>/` | 获取单条更新详情 |
| POST | `/api/v1/cloud/phone-updates/confirm/` | 确认更新已应用到设备 |

---

## 3. 基础信息

### 3.1 认证方式

本 API **暂不要求认证**。生产环境上线后建议添加 IP 白名单或签名认证。

### 3.2 统一响应格式

所有接口返回 JSON，格式为：

```json
{
    "code": 0,
    "message": "ok",
    "data": { ... }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 业务状态码，`0` 表示成功 |
| `message` | string | 提示信息 |
| `data` | object/null | 业务数据 |

### 3.3 错误码定义

| code | HTTP 状态码 | 说明 |
|------|-------------|------|
| 0 | 200 | 成功 |
| 400 | 400 | 请求参数错误 |
| 404 | 404 | 更新记录不存在或已过期 |
| 500 | 500 | 服务器内部错误（Redis 异常等） |

---

## 4. 接口详情

### 4.1 获取待处理的手机号更新列表

> GET `/api/v1/cloud/phone-updates/`

#### 查询参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `mac` | string | 否 | 按 MAC 地址精确筛选 |
| `limit` | int | 否 | 最大返回条数，默认 100，最大 500 |

#### 请求示例

```
GET /api/v1/cloud/phone-updates/
GET /api/v1/cloud/phone-updates/?mac=3a:f9:e2:6f:00:7a
GET /api/v1/cloud/phone-updates/?limit=10
```

#### 响应示例

```json
{
    "code": 0,
    "message": "ok",
    "data": {
        "updates": [
            {
                "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "mac": "3a:f9:e2:6f:00:7a",
                "device_id": "296284",
                "device_name": "",
                "new_phone": "15752031202",
                "old_phone": "19006440712",
                "user_id": "16",
                "username": "alice",
                "user_phone": "19006440712",
                "created_at": "2026-07-09T10:00:00+08:00",
                "created_at_friendly": "2026-07-09 10:00:00",
                "updated_at": null,
                "status": "pending"
            }
        ]
    }
}
```

#### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | string (UUID) | 更新记录唯一 ID |
| `mac` | string | 设备 MAC 地址 |
| `device_id` | string | 设备在数据库中的 ID |
| `device_name` | string | 设备名称 |
| `new_phone` | string | 新的手机号 |
| `old_phone` | string | 旧的手机号 |
| `user_id` | string | 所属用户 ID |
| `username` | string | 用户名 |
| `user_phone` | string | 用户的手机号 |
| `created_at` | string | 创建时间（ISO 8601） |
| `created_at_friendly` | string | 友好格式的时间 |
| `updated_at` | string/null | 更新时间（确认后更新） |
| `status` | string | `pending`（待处理） |

> **注意**: `status` 为 `pending` 的记录才是待处理项，`applied` 表示已确认。

---

### 4.2 获取单条更新详情

> GET `/api/v1/cloud/phone-updates/<id>/`

#### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `id` | string (UUID) | 更新记录 ID |

#### 请求示例

```
GET /api/v1/cloud/phone-updates/a1b2c3d4-e5f6-7890-abcd-ef1234567890/
```

#### 响应示例

```json
{
    "code": 0,
    "message": "ok",
    "data": {
        "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "mac": "3a:f9:e2:6f:00:7a",
        "device_id": "296284",
        "device_name": "",
        "new_phone": "15752031202",
        "old_phone": "19006440712",
        "user_id": "16",
        "username": "alice",
        "user_phone": "19006440712",
        "created_at": "2026-07-09T10:00:00+08:00",
        "updated_at": null,
        "status": "pending"
    }
}
```

---

### 4.3 确认更新已应用到设备

> POST `/api/v1/cloud/phone-updates/confirm/`

用户在端成功将新手机号推送到设备后，调用此接口确认更新已完成。

#### 请求体

```json
{
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 更新记录 ID |

#### 请求示例

```bash
curl -X POST https://admin.quantclaw.vip/api/v1/cloud/phone-updates/confirm/ \
  -H "Content-Type: application/json" \
  -d '{"id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}'
```

#### 响应示例（成功）

```json
{
    "code": 0,
    "message": "ok",
    "data": {
        "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "status": "applied"
    }
}
```

#### 响应示例（已确认过，幂等）

```json
{
    "code": 0,
    "message": "已确认，无需重复操作",
    "data": null
}
```

#### 响应示例（ID 不存在）

```json
{
    "code": 404,
    "message": "更新记录不存在或已过期",
    "data": null
}
```

---

## 5. 用户端对接流程

### 步骤

1. **轮询拉取待处理更新**

   定时（建议每 30 秒）调用 `GET /api/v1/cloud/phone-updates/` 获取全部待处理项。如有性能需要，可按 `mac` 参数筛选。

2. **识别并匹配设备**

   根据 `mac` 找到用户的设备。`device_id` 可作为备选匹配字段。

3. **推送至设备**

   将 `new_phone` 通过设备端 API `POST /api/phone` 推送到设备：

   ```json
   POST http://<device_ip>/api/phone
   Body: {"mac": "<mac>", "phone": "<new_phone>"}
   ```

4. **确认更新完成**

   设备返回 `200 {"status": "ok"}` 后，调用 `POST /api/v1/cloud/phone-updates/confirm/` 确认。

### 流程图

```
loop 每 30 秒
    GET /api/v1/cloud/phone-updates/
    if 有 pending 记录
        for each 记录
            推送至设备 POST /api/phone
            if 成功
                POST /api/v1/cloud/phone-updates/confirm/
            else
                记录日志，下次重试
```

### 注意事项

- 更新记录有 **7 天 TTL**（此时间过后自动过期，可配置）
- 同一设备的未确认更新只有一条，再次修改会覆盖前一条
- `status` 为 `applied` 的记录也可以查询，但不会再出现在列表接口中（只返回 `pending`）
- 确认接口是幂等的，重复确认返回 `200` 而不是错误
- 若设备持续不可达，建议实现**重试队列 + 指数退避**策略

---

## 6. 与设备端 API 的关系

本云端 API 与设备端 API（见 `phone-update-cloud-api.md`）的关系：

| 层面 | API | 调用方 | 目的 |
|------|-----|--------|------|
| 云端 | `GET /api/v1/cloud/phone-updates/` | 用户端服务器 | 获取待处理更新 |
| 云端 | `POST /api/v1/cloud/phone-updates/confirm/` | 用户端服务器 | 确认已推送 |
| 设备端 | `POST /api/phone` | 用户端服务器 | 推送新手机号到设备 |

用户端服务器作为中间层：从云端拉取 → 推送到设备 → 向云端确认。
