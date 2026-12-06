# JMComic 本子下载器

AstrBot 插件：在本子 ID 与一个 PDF 文件之间做一件事——把 JMComic 上的本子下载下来、转成 PDF（可选 ZIP 加密），然后直接发到群里或私聊。

> **适用环境**：AstrBot `>= 4.23.0` · 平台 `aiocqhttp`（NapCat / LLOneBot 等）· 许可证 GPL-3.0
>
> **当前版本**：`0.2.0`

---

## 特性

| 能力 | 说明 |
|------|------|
| **一句话下载** | `/jmcomic 422866`，其余全部自动完成 |
| **无损 PDF 转换** | img2pdf 把 JPEG 原字节直接嵌入，不做有损重编码 |
| **缓存秒发** | 命中缓存时不联网、不排队，直接发文件（断网也能用） |
| **Docker 跨容器传输** | 内置 HTTP 文件服务器，解决 AstrBot 与 NapCat 文件系统隔离 |
| **下载隔离** | 下载在独立子进程中执行，超时两级终止（SIGTERM → SIGKILL），异常不会拖垮 bot |
| **资源保护** | 图片数量双重校验（预检 + 转换前复核），防止超大本子 OOM |
| **上传重试** | QQ Highway 通道随机中断时自动退避重试，永久性错误立即失败 |
| **消息收回** | 状态提示在文件发出后集中撤回，群聊里只剩文件 |
| **权限控制** | `admin_only` 限制管理员、`allowed_groups` 群白名单 |
| **指令接管** | 命中指令后 `stop_event()`，不会再触发大模型的额外回复 |

---

## 安装

**方式一：AstrBot 插件市场** —— 搜索 `jmcomic_downloader` 安装。

**方式二：从仓库安装** —— 在 AstrBot WebUI「插件 → 安装」中填入：

```
https://github.com/mutidayo3/astrbot_plugin_jmcomic_downloader
```

**方式三：手动安装** —— 下载 Release 中的 `astrbot_plugin_jmcomic_downloader-v*.zip`，解压到 `AstrBot/data/plugins/`，重启 AstrBot。依赖会自动安装，也可手动执行：

```bash
pip install jmcomic Pillow img2pdf pyzipper aiohttp
```

---

## 使用

```
/jmcomic <本子ID>
```

```
/jmcomic 422866
```

典型回复流程：

```
📥 正在下载本子 422866，完成后自动转换为 PDF...
（文件）
🔐 压缩包密码: your_password      # 仅在启用 ZIP + 密码时出现
```

| 指令 | 权限 | 说明 |
|------|------|------|
| `/jmcomic <本子ID>` | 所有人（可用配置收紧） | 下载本子并转换为 PDF 发送 |
| `/jmcomic_cache list` | 所有人 | 查看缓存（按最近使用排序，最多 15 条） |
| `/jmcomic_cache clear` | **管理员** | 清空缓存：PDF + ZIP + 临时图片目录 |
| `/jmhelp` | 所有人 | 显示帮助 |

> 以上指令被插件接管后都会调用 `event.stop_event()`，事件不再继续传播给其它插件或大模型，
> 因此不会出现「文件已发出、AI 又补一段解释」的情况。

---

## 配置

WebUI → 插件配置 → **jmcomic_downloader**。

### 传输

| 配置项 | 类型 | 默认 | 说明 |
|--------|------|------|------|
| `transfer_mode` | 下拉 | `auto` | `auto` 自动检测 / `local` 本地路径 / `docker` HTTP 服务 |
| `file_server_port` | 整数 | `18790` | HTTP 文件服务器端口（Docker 模式需映射到宿主机） |
| `file_server_base_url` | 字符串 | `""` | 文件服务器外网地址，如 `http://172.17.0.1:18790`（只填到端口） |

### 下载与转换

| 配置项 | 类型 | 默认 | 说明 |
|--------|------|------|------|
| `max_workers` | 整数 | `4` | 下载线程数（1~8） |
| `image_format` | 下拉 | `jpg` | `jpg` / `webp` / `png`。**强烈建议保持 jpg**，见 [常见问题](#常见问题) |
| `download_timeout` | 整数 | `300` | 单本下载超时（秒） |
| `pdf_resolution` | 浮点 | `150.0` | PDF 页面 DPI（1~1200）。只影响页面尺寸，不影响体积 |
| `pdf_timeout` | 整数 | `600` | 图片转 PDF 超时（秒） |
| `max_image_count` | 整数 | `500` | 图片数量上限，超限拒绝下载（0 不限制） |
| `max_concurrent` | 整数 | `1` | 同时下载数（1~4），严格按请求顺序处理 |
| `auto_cleanup` | 布尔 | `true` | 发送后是否删除临时图片目录 |
| `enable_zip` | 布尔 | `false` | 是否将 PDF 打包为 ZIP 发送 |
| `zip_password` | 字符串 | `""` | ZIP 密码（AES-256），留空不加密 |

### 缓存

| 配置项 | 类型 | 默认 | 说明 |
|--------|------|------|------|
| `max_cache_count` | 整数 | `20` | 缓存数量上限，LRU 淘汰；**0 = 完全不缓存**（发送后即删除） |
| `max_cache_size_mb` | 整数 | `200` | 单个文件缓存上限（MB），超过不缓存（0 不限制） |

### 体验与权限

| 配置项 | 类型 | 默认 | 说明 |
|--------|------|------|------|
| `rate_limit_window` | 整数 | `300` | 同一聊天同一本子的限频窗口（秒），0 不限制 |
| `upload_retry` | 整数 | `3` | 上传总尝试次数（1~10），按 3s/6s/12s 退避 |
| `auto_recall` | 布尔 | `true` | 文件发出后自动撤回状态消息 |
| `debug_log` | 布尔 | `false` | 输出详尽调试日志 |
| `admin_only` | 布尔 | `false` | 仅管理员可使用 `/jmcomic` |
| `allowed_groups` | 字符串 | `""` | 群号白名单（英文逗号分隔）。留空不限制，填写后未列出的群与私聊均被拒绝 |

> 所有数值配置在读取时都会做类型转换与边界裁剪：填了非法值只会回退默认值，不会导致插件加载失败。

---

## 传输模式

### `auto`（推荐）

插件检测**自身**运行环境：在容器内 → `docker`，在宿主机 → `local`。
判定依据只取当前进程的特征（`/.dockerenv`、自身 cgroup 中的容器 ID、根文件系统是否为 overlay），
宿主机上装了 Docker 或跑着别的容器都不会误判。启动日志会打印判定依据：

```
自动检测到运行环境: local (容器内=False, 依据: 未发现容器特征)
```

判定与实际不符时，直接显式写死 `local` 或 `docker` 即可，插件不会再自行推断。

### `local`

把 PDF 的**绝对路径**交给 OneBot 的 `upload_group_file` / `upload_private_file`。

- 适用：AstrBot 与协议端在同一台机器/同一文件系统
- 优点：不需要开放端口，大文件不经过 HTTP
- 缺点：容器间文件系统隔离时不可用

### `docker`

启动内置 HTTP 文件服务器，把**文件 URL** 交给 OneBot 上传接口。

- 适用：AstrBot 与 NapCat 分处不同容器且无共享目录
- 优点：跨容器可用，支持大文件
- 缺点：需要正确配置网络与端口映射

---

## Docker 部署

### 1. 端口映射

```yaml
services:
  astrbot:
    image: soulter/astrbot:latest
    ports:
      - "6185:6185"
      - "18790:18790"   # 文件服务器端口，必须映射
    volumes:
      - ./data:/AstrBot/data
```

### 2. 配置 `file_server_base_url`

必须填 **NapCat 容器能访问到的宿主机地址**，只填到端口，插件会自动补上带 token 的路径。

```bash
# 宿主机执行，查看 Docker 网桥地址
ip addr show docker0 | grep inet     # 通常是 172.17.0.1
```

```json
{ "file_server_base_url": "http://172.17.0.1:18790" }
```

验证（应返回 404 而不是 Connection refused）：

```bash
docker exec -it <napcat容器> curl -I http://172.17.0.1:18790/files/
```

### 3. 文件服务器安全

服务器必须绑定 `0.0.0.0` 才能被其它容器访问，因此做了两层收敛：

- **随机 token 前缀**：URL 形如 `/files/<token>/JM123-标题.pdf`，token 每次启动重新生成，插件重载后旧链接立即失效；token 不匹配一律 404
- **后缀白名单**：只放行 `.pdf` / `.zip`，`cache_index.json` 之类的内部文件返回 403

如果要把文件服务器暴露到公网，请自行加反向代理与鉴权。

---

## 缓存机制

- **位置**：`AstrBot/data/plugin_data/jmcomic_downloader/downloads/`
- **命名**：`JM{本子ID}-{本子标题}.pdf`（标题按 UTF-8 字节截断，避免超出文件系统限制）
- **索引**：`cache_index.json` 持久化 `album_id → 文件名`，重启后仍能精准命中
- **淘汰**：LRU，按文件访问时间排序，淘汰后总数恰好为 `max_cache_count`
- **命中**：跳过下载与转换，直接发送；**不发任何网络请求**，也不进 FIFO 队列
- **关闭**：`max_cache_count = 0` 时完全不落盘缓存，文件发送后即删除
- **启动自检**：清理残留的临时下载目录、中间 PDF 与未登记的孤本 PDF（索引缺失或损坏时停止按索引清理，避免误删）

---

## 项目结构

```
astrbot_plugin_jmcomic_downloader/
├── main.py                     # 插件入口：生命周期 + 指令注册
├── jmcomic_core/
│   ├── config.py               # 强类型配置封装（含边界裁剪）
│   ├── names.py                # 文件名安全化与命名规则
│   ├── env.py                  # 容器检测 / 宿主机 IP / 图片收集与排序
│   ├── fifo_semaphore.py       # FIFO 有序信号量
│   ├── file_server.py          # HTTP 文件服务器（token + 后缀白名单）
│   ├── cache.py                # PDF 缓存（LRU + 持久化索引）
│   ├── downloader.py           # 子进程隔离下载
│   ├── worker.py               # 下载子进程入口（只依赖标准库 + jmcomic）
│   ├── converter.py            # 图片 → PDF / PDF → ZIP
│   ├── file_sender.py          # 文件发送（local / OneBot）
│   ├── message_manager.py      # 消息发送与撤回
│   └── service.py              # 下载编排服务
├── _conf_schema.json
├── metadata.yaml
└── requirements.txt
```

`worker.py` 刻意只依赖标准库与 `jmcomic`，保证 `multiprocessing.spawn` 子进程能轻量启动，
不会重新导入 AstrBot 框架并触发插件重复注册。

---

## 常见问题

### Q1：发送文件失败，提示「文件消息缺少参数」

AstrBot `File` 组件在 aiocqhttp 适配器下的已知问题。插件在 `local` / `docker` 两种模式下都直接调用 OneBot 的 `upload_group_file` / `upload_private_file` 绕过它，任意 `transfer_mode` 均不受影响。

### Q2：NapCat 提示下载文件超时

`file_server_base_url` 配置错误，NapCat 访问不到文件服务器。按上文「Docker 部署」排查网络。

### Q3：如何清空缓存？

管理员发送 `/jmcomic_cache clear`，会连同 ZIP 与残留图片目录一起清理。

### Q4：生成的 ZIP 打不开？

设置了 `zip_password` 时使用 AES-256 加密，需要用 7-Zip / WinRAR / Bandizip 等支持 AES 的工具解压。

### Q5：报错 `未知文件类型或路径不存在: /files/xxx.pdf`

v0.0.32 之前的版本在宿主机部署时可能因为容器检测误判而走 HTTP 模式却没配 `base_url`。升级到最新版即可。

### Q6：生成的 PDF 体积异常大（几百 MB）

把 `image_format` 改成 `jpg`（0.1.0 起已默认）。img2pdf 不会做有损重编码：JPEG 会被**原字节嵌入**，而 WebP/PNG 必须先解码成位图再用 Flate 无损压缩，体积膨胀数倍。

实测同一本 220 页的本子：

| `image_format` | PDF 体积 | 每页 | 转换耗时 |
|---|---|---|---|
| `webp` | 649 MB | 2.95 MB | 数秒 |
| `jpg` | **136 MB** | 0.62 MB | **0.5 秒** |

注意 `pdf_resolution` 帮不上忙——它只控制页面尺寸，不重新编码图片。

### Q7：发送大文件时报 `[Highway] httpUpload Error ... code 102902`

QQ 的 Highway 通道在随机位置中断，**与文件大小无关**（实测同一个 136 MB 文件三次尝试分别断在 101 MB、51 MB 与成功）。插件会自动按 3s/6s/12s 退避重试，网络特别不稳时可以把 `upload_retry` 调到 5~10。降低体积同样有效。

### Q8：转 PDF 时进程被 OOM Killer 杀掉

img2pdf 会把所有图片字节留在内存里直到 PDF 写出，峰值内存约等于图片总体积。插件已不再额外自留一份字节，且 `max_image_count` 会在下载前与转换前各拦一次。内存紧张的小机器建议把它调到 300 以下，并确保 `image_format` 为 `jpg`。

### Q9：下载失败了，想立刻重试却被提示「刚被获取过」

限频窗口内同一聊天同一本子只允许一次。若任务本身失败，插件会自动退还名额，可以直接重试；只有**成功**的请求会占用窗口（`rate_limit_window`，默认 300 秒）。

---

## 更新日志

### v0.2.0

**新增**

- `admin_only` / `allowed_groups`：限制 `/jmcomic` 的使用者与群
- `pdf_timeout`：PDF 转换超时可配置
- 指令接管后调用 `event.stop_event()`，阻止事件继续传播到大模型

**修复**

- `max_cache_count = 0`（不缓存）实际不生效，缓存目录只增不减
- 启动自检的「中间 PDF / 孤本 PDF」清理因执行顺序问题形同虚设
- 多章节本子图片排序可能串页（排序键未包含章节目录）
- 下载超时与插件卸载时的阻塞 `join()` 会卡住事件循环最长 8 秒
- Windows 上转换超时被 `PermissionError` 覆盖成 `WinError 32`
- 发送失败时临时 ZIP 与残留图片目录无清理入口
- 下载失败/超时后不退还限频名额
- 缓存命中仍要联网预检与刷新标题，且仍要排队
- 超长标题未截断导致 `rename` 失败
- 上传重试不区分永久性错误（权限不足/文件超限也会白等 3 次）
- `docker` 模式缺 `base_url` 时发送器被永久降级为 `local`
- `pdf_resolution` 会把页面强制成固定比例，横版/长条页被拉伸
- `.gif` 被纳入转换列表导致整本失败
- 队列提示漏算正在执行的任务、PDF/ZIP 命名规则两处手写、版本号 `v` 前缀不一致、配置 schema 与代码裁剪范围不一致
- jmcomic 的 `dir_rule` 多建一层 `{album_id}/` 目录

### v0.1.0

业务逻辑从单文件 `main.py` 拆分为 `jmcomic_core` 子包；配置改为强类型 `PluginConfig`；新增 `/jmcomic_cache list|clear`、`/jmhelp`；修复缓存命中改名后缓存被误删、`max_image_count` 实际比较的是章节数、阻塞式 HTTP 查询卡死事件循环、PDF 转换峰值内存翻倍、本子锁竞态等问题。

### 更早版本

`v0.0.15` ~ `v0.0.34` 的逐版本说明见 [GitHub Releases](https://github.com/mutidayo3/astrbot_plugin_jmcomic_downloader/releases)。

---

## 依赖

```
jmcomic>=2.5.0
Pillow>=9.0.0
img2pdf>=0.5.0
pyzipper>=0.3.6
aiohttp>=3.8.0
```

## 许可证

[GPL-3.0](LICENSE)
