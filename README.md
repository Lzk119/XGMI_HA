# 极米神灯 (XGIMI Magic Lamp CP01) for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![version](https://img.shields.io/github/v/release/Lzk119/ha-xgimi-magic-lamp)](https://github.com/Lzk119/ha-xgimi-magic-lamp/releases)
[![license](https://img.shields.io/github/license/Lzk119/ha-xgimi-magic-lamp)](LICENSE)

通过极米云端 API + 局域网 TCP 按键协议，**静默控制**极米神灯的灯光与投影仪，并获取**真实状态**。

> 旧版走局域网语音指令通道，每次控制设备都会语音回复（"好的，正在为您开机"）。本版彻底替换，全程静默。

## 功能

- 💡 **灯光**：开关、亮度、色温、模式（节律光 / 阅读 / 日光 / 放松 / 观影 / 自定义），乐观更新即时响应
- 📽️ **投影仪**：开关（静默唤醒，约 30 秒）、音量加减、真实状态
- 🔄 **真实状态**：30 秒轮询云端 `getLightInfo`，灯光/投影/在线状态与设备一致
- 🔐 **短信登录**：配置流程输手机号收验证码；登录过期自动走 HA 重新认证
- 🔇 **语音兜底（可选，默认关）**：静默方式失败后可用语音指令兜底，等待时间可调

## 原理

| 功能 | 通道 |
| --- | --- |
| 灯光控制 / 状态查询 | 极米云端 HTTPS（逆向 App 接口，MD5 签名） |
| 投影开关 / 音量 | 局域网 TCP 13145 按键协议（`action:50036`） |
| 语音兜底（可选） | 局域网 UDP 16750 语音指令（设备会语音回复） |

协议由逆向极米 App 得出，非官方实现。灯光需设备联网，投影按键需 HA 与神灯同局域网。

## 安装

### HACS（推荐）

1. HACS → 右上角 `⋮` → **自定义存储库**，填 `https://github.com/Lzk119/ha-xgimi-magic-lamp`，类别选 **集成**
2. 搜索 **极米神灯** → 下载 → 重启 Home Assistant
3. 设置 → 设备与服务 → 添加集成 → **极米神灯**

### 手动

把 `custom_components/xgimi_magic_lamp` 复制到 HA 配置目录的 `custom_components/`，重启后同上添加。

## 配置

添加集成时依次输入：

1. 极米账号手机号（接收短信验证码）
2. 短信验证码
3. 神灯序列号 SN（极米 App 设备信息里）
4. 神灯局域网 IP（投影控制用，建议在路由器固定 IP）
5. 神灯 MAC（可选）

> ⚠️ **账号互踢**：极米账号是单会话，新登录会踢掉其他设备。建议用另一个手机号注册副账号，主账号在 App 里把神灯**分享**给副账号，HA 用副账号登录，与手机共存。

## 实体

| 实体 | 类型 | 说明 |
| --- | --- | --- |
| `light.极米神灯_灯光` | 灯 | 开关 / 亮度 / 色温 / 模式（effect） |
| `media_player.极米神灯_投影仪` | 媒体播放器 | 状态 / 开关 / 音量 |

## 选项

集成条目 → **配置**：

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| 启用语音兜底 | 关 | 静默开关机失败后用语音指令兜底（设备会说话） |
| 兜底等待时间 | 40 秒 | 等多久没开/没关才触发语音兜底 |

## 已知限制

- 投影开机约需 30 秒，期间实体状态为关，属正常现象
- 色温为 1–10 档映射 2800–6000K，与 App 滑杆可能有偏差
- 协议无静音键，投影实体不提供静音
- 云端 token 长期有效（App 不做过期检查），集成带保活；失效时 HA 提示重新认证，输一次验证码即可

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md) 与 [Releases](https://github.com/Lzk119/ha-xgimi-magic-lamp/releases)。

## License

MIT
