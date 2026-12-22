"""访客簿 NasGuestbook 通知插件。

接收访客簿的 Webhook 通知（管理端口被公网访问、新国家访客、每日
公网上传超阈值），通过 AstrBot 主动消息转发到绑定的 QQ 会话。
全程在本机/NAS 内网通信，不经第三方。
"""

import asyncio
import hmac
import json

from aiohttp import web

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.star import Context, Star, register


@register(
    "astrbot_plugin_guestbook",
    "feibi-atelier",
    "接收访客簿 NasGuestbook 的 Webhook 通知并转发到 QQ",
    "0.1.0",
    "https://github.com/feibi-atelier/astrbot-plugin-guestbook",
)
class GuestbookPlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self.listen = str(self.config.get("listen", "127.0.0.1:18089"))
        self.token = str(self.config.get("token", ""))
        # Bound session (unified_msg_origin); persisted via AstrBot KV.
        self.umo = None
        self._runner = None

    async def initialize(self):
        self.umo = await self.get_kv_data("guestbook_umo", None)
        host, _, port = self.listen.rpartition(":")
        app = web.Application()
        app.router.add_post("/notify", self._handle_notify)
        app.router.add_get("/healthz", self._handle_health)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, host or "127.0.0.1", int(port or 18089))
        await site.start()
        logger.info(f"访客簿插件：通知接口监听 {self.listen}，绑定会话={'有' if self.umo else '无'}")

    async def terminate(self):
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None

    # -- QQ commands -----------------------------------------------------

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command("访客簿绑定")
    async def bind(self, event: AstrMessageEvent):
        """把当前会话设为访客簿通知接收会话。"""
        self.umo = event.unified_msg_origin
        await self.put_kv_data("guestbook_umo", self.umo)
        yield event.plain_result("访客簿通知已绑定到当前会话。管理端口被访问、新国家访客、上传超阈值时我会在这里通知你。")

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command("访客簿解绑")
    async def unbind(self, event: AstrMessageEvent):
        self.umo = None
        await self.put_kv_data("guestbook_umo", None)
        yield event.plain_result("访客簿通知已解绑。")

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command("访客簿状态")
    async def status(self, event: AstrMessageEvent):
        bound = "已绑定" if self.umo else "未绑定（发「访客簿绑定」绑定当前会话）"
        yield event.plain_result(f"访客簿插件运行中，通知接口 {self.listen}，{bound}。")

    # -- Webhook receiver -------------------------------------------------

    async def _handle_health(self, request: web.Request):
        return web.json_response({"ok": True, "bound": bool(self.umo)})

    def _authorized(self, request: web.Request) -> bool:
        if not self.token:
            return False
        header = request.headers.get("Authorization", "")
        return hmac.compare_digest(header, f"Bearer {self.token}")

    async def _handle_notify(self, request: web.Request):
        if not self._authorized(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            payload = await request.json()
        except (json.JSONDecodeError, ValueError):
            return web.json_response({"ok": False, "error": "bad json"}, status=400)
        title = str(payload.get("title", "访客簿通知"))
        text = str(payload.get("text", ""))
        if not self.umo:
            logger.warning("访客簿通知到达但尚未绑定会话，已丢弃")
            return web.json_response({"ok": False, "error": "not bound"}, status=409)
        message = MessageChain().message(f"{title}\n{text}" if text else title)
        try:
            await self.context.send_message(self.umo, message)
        except Exception as exc:  # platform may reject proactive push
            logger.error(f"访客簿通知发送失败：{exc}")
            return web.json_response({"ok": False, "error": str(exc)}, status=502)
        return web.json_response({"ok": True})
