# astrbot_plugin_guestbook

[访客簿 NasGuestbook](https://github.com/feibi-atelier/nas-guestbook) 的 AstrBot 通知插件：访客簿检测到管理端口被公网访问、新国家访客首次出现、每日公网上传超阈值时，通过本插件把通知发到你的 QQ。全程在 NAS 本机通信，不经第三方，通知内容不含 NAS 公网地址。

## 安装

1. AstrBot 插件页 → 上传插件 zip（或从仓库链接安装），启用插件。
2. 插件配置里填 `token`（一个随机串）。AstrBot 用 bridge 网络（常见 compose 部署）时，`listen` 必须改成 `0.0.0.0:18089`；只有 AstrBot 本身是 host 网络时才保持默认 `127.0.0.1:18089`。
3. 在 QQ 里给机器人发 **访客簿绑定**，通知就发到当前会话（私聊或群都可以；群里需在群机器人设置中开启「允许机器人主动发言」）。
4. 访客簿 compose 里加通知配置并重建容器：

```yaml
environment:
  # AstrBot bridge 网络时用 NAS 局域网 IP（把 192.168.1.4 换成你的）；host 网络时用 127.0.0.1
  NOTIFY_WEBHOOK_URL: "http://192.168.1.4:18089/notify"
  NOTIFY_TOKEN: "和插件配置里同一个随机串"
  NOTIFY_UPLOAD_MB: "10240"   # 每日公网上传通知阈值 MB
```

访客簿是 host 网络，它的 `127.0.0.1` 是 NAS 本机。AstrBot 若在 bridge 网络容器里，插件默认的回环监听在容器内部、访客簿够不着，通知会静默失败：插件 `listen` 改 `0.0.0.0:18089`，AstrBot 的 compose 加端口映射 `"192.168.1.4:18089:18089"`（只绑 NAS 局域网 IP，不要绑所有网卡、不要暴露公网），访客簿地址用上面的局域网 IP 版。

## 指令

- `访客簿绑定`：把当前会话设为通知接收会话
- `访客簿解绑`：取消绑定
- `访客簿状态`：查看接口地址与绑定状态

## 接口

`POST /notify`，请求头 `Authorization: Bearer <token>`，JSON：

```json
{"kind": "mgmt", "title": "访客簿：管理端口被访问", "text": "1.2.3.4（荷兰 阿姆斯特丹）正在访问管理端口 3306/tcp"}
```

`kind` 取值 `mgmt` / `new_country` / `upload`。未绑定时返回 409，token 错误返回 401。

## 许可

MIT。
