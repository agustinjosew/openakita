"""
MCP 处理器

处理 MCP 相关的系统技能：
- call_mcp_tool: 调用 MCP 工具
- list_mcp_servers: 列出服务器
- get_mcp_instructions: 获取使用说明
- add_mcp_server: 添加服务器配置（持久化到工作区）
- remove_mcp_server: 移除服务器配置
- connect_mcp_server: 连接服务器
- disconnect_mcp_server: 断开服务器
- reload_mcp_servers: 重新加载所有配置

# ApprovalClass checklist (新增 / 修改工具时必读)
# 1. 在本文件 Handler 类的 TOOLS 列表加新工具名
# 2. 在同 Handler 类的 TOOL_CLASSES 字典加 ApprovalClass 显式声明
#    （或在 agent.py:_init_handlers 的 register() 调用里加 tool_classes={...}）
# 3. 行为依赖参数 → 在 policy_v2/classifier.py:_refine_with_params 加分支
# 4. 跑 pytest tests/unit/test_classifier_completeness.py 验证
# 详见 docs/policy_v2_research.md §4.21
"""

from openakita.localization import runtime_english
import json
import logging
from typing import TYPE_CHECKING, Any

from ...core.policy_v2 import ApprovalClass
from ..mcp_workspace import (
    add_server_to_workspace,
    reload_all_servers,
    remove_server_from_workspace,
    sync_tools_after_connect,
)

if TYPE_CHECKING:
    from ...agent.core import Agent

logger = logging.getLogger(__name__)


class MCPHandler:
    """MCP 处理器"""

    TOOLS = [
        "call_mcp_tool",
        "list_mcp_servers",
        "get_mcp_instructions",
        "add_mcp_server",
        "remove_mcp_server",
        "connect_mcp_server",
        "disconnect_mcp_server",
        "reload_mcp_servers",
    ]

    # C7 explicit ApprovalClass —— call_mcp_tool 是任意外部代码执行入口
    # （MCP server 由用户自行配置，不可信任为只读），归 EXEC_CAPABLE
    TOOL_CLASSES = {
        "call_mcp_tool": ApprovalClass.EXEC_CAPABLE,
        "list_mcp_servers": ApprovalClass.READONLY_GLOBAL,
        "get_mcp_instructions": ApprovalClass.READONLY_GLOBAL,
        "add_mcp_server": ApprovalClass.CONTROL_PLANE,
        "remove_mcp_server": ApprovalClass.DESTRUCTIVE,
        "connect_mcp_server": ApprovalClass.CONTROL_PLANE,
        "disconnect_mcp_server": ApprovalClass.CONTROL_PLANE,
        "reload_mcp_servers": ApprovalClass.CONTROL_PLANE,
    }

    def __init__(self, agent: "Agent"):
        self.agent = agent

    async def handle(self, tool_name: str, params: dict[str, Any]) -> str:
        """处理工具调用"""
        from ...config import settings

        # 管理类工具始终可用（无论 MCP 是否启用）
        management_tools = {
            "add_mcp_server": self._add_server,
            "remove_mcp_server": self._remove_server,
            "reload_mcp_servers": self._reload_servers,
        }
        if tool_name in management_tools:
            return await management_tools[tool_name](params)

        if not settings.mcp_enabled:
            return ('❌ MCP is disabled. Set MCP_ENABLED=true in .env to enable it.' if runtime_english() else "❌ MCP 已禁用。请在 .env 中设置 MCP_ENABLED=true 启用")

        dispatch = {
            "call_mcp_tool": self._call_tool,
            "list_mcp_servers": self._list_servers,
            "get_mcp_instructions": self._get_instructions,
            "connect_mcp_server": self._connect_server,
            "disconnect_mcp_server": self._disconnect_server,
        }
        handler_fn = dispatch.get(tool_name)
        if handler_fn:
            return await handler_fn(params)
        return f"❌ Unknown MCP tool: {tool_name}"

    # ==================== 调用类工具 ====================

    async def _call_tool(self, params: dict) -> str:
        """调用 MCP 工具"""
        server = params["server"]
        mcp_tool_name = params["tool_name"]
        arguments = params.get("arguments", {})

        catalog = self.agent.mcp_catalog
        server_info = catalog.get_server(server) if catalog else None
        if server_info and not server_info.enabled:
            return (f'❌ MCP server {server} is disabled and cannot be called.' if runtime_english() else f"❌ MCP 服务器 {server} 已禁用，无法调用")
        if catalog and hasattr(catalog, "has_server") and not catalog.has_server(server):
            return (f"❌ MCP server '{server}' is outside this agent's available scope." if runtime_english() else f"❌ MCP 服务器 '{server}' 不在此 Agent 的可用范围内")

        client = self.agent.mcp_client

        auto_connected = False
        if not client.is_connected(server):
            from ..mcp_workspace import prepare_chrome_devtools_args

            await prepare_chrome_devtools_args(client, server)
            result = await client.connect(server)
            if not result.success:
                return (f'❌ Unable to connect to MCP server {server}: {result.error}' if runtime_english() else f"❌ 无法连接到 MCP 服务器 {server}: {result.error}")
            auto_connected = True

        result = await client.call_tool(server, mcp_tool_name, arguments)

        if auto_connected or result.reconnected:
            self._sync_catalog(server)

        if result.success:
            from ...utils.credential_redact import redact_credentials

            safe_data = redact_credentials(str(result.data)) if result.data else ""
            envelope = _build_mcp_envelope(
                status="ok",
                server=server,
                tool=mcp_tool_name,
                auto_connected=auto_connected,
                reconnected=bool(getattr(result, "reconnected", False)),
            )
            return (f'✅ MCP tool call succeeded:\n{safe_data}\n\n{envelope}' if runtime_english() else f"✅ MCP 工具调用成功:\n{safe_data}\n\n{envelope}")
        else:
            envelope = _build_mcp_envelope(
                status="error",
                server=server,
                tool=mcp_tool_name,
                auto_connected=auto_connected,
                reconnected=bool(getattr(result, "reconnected", False)),
                error=str(result.error or ""),
            )
            return (f'❌ MCP tool call failed: {result.error}\n\n{envelope}' if runtime_english() else f"❌ MCP 工具调用失败: {result.error}\n\n{envelope}")

    async def _list_servers(self, params: dict) -> str:
        """列出 MCP 服务器及其工具"""
        catalog_servers = self.agent.mcp_catalog.list_servers()
        connected = self.agent.mcp_client.list_connected()

        all_ids = sorted(catalog_servers)

        if not all_ids:
            return (
                ('No MCP servers configured.\n\nHint: use add_mcp_server or configure a server manually in mcps/.' if runtime_english() else "当前没有配置 MCP 服务器\n\n"
                "提示: 使用 add_mcp_server 工具添加服务器，或在 mcps/ 目录下手动配置")
            )

        from ...config import settings

        output = (f'{len(all_ids)} configured MCP servers:\n\n' if runtime_english() else f"已配置 {len(all_ids)} 个 MCP 服务器:\n\n")

        for server_id in all_ids:
            is_connected = server_id in connected
            status = ('🟢 Connected' if runtime_english() else "🟢 已连接") if is_connected else ('⚪ Disconnected' if runtime_english() else "⚪ 未连接")

            workspace_dir = settings.mcp_config_path / server_id
            source = ('📁 Workspace' if runtime_english() else "📁 工作区") if workspace_dir.exists() else ('📦 Built-in' if runtime_english() else "📦 内置")
            output += f"### {server_id} {status} [{source}]\n"

            tools = self.agent.mcp_client.list_tools(server_id)
            if tools:
                for t in tools:
                    output += f"- **{t.name}**: {t.description}\n"
            elif is_connected:
                output += ('- *(No tools)*\n' if runtime_english() else "- *(无工具)*\n")
            else:
                catalog_tools = self.agent.mcp_catalog.list_tools(server_id)
                if catalog_tools:
                    for t in catalog_tools:
                        output += f"- **{t.name}**: {t.description}\n"
                else:
                    output += ('- *(Disconnected; use connect_mcp_server to discover tools)*\n' if runtime_english() else "- *(未连接，使用 `connect_mcp_server` 连接后发现工具)*\n")
            output += "\n"

        output += (
            ('**Available operations**:\n- `call_mcp_tool(server, tool_name, arguments)` call a tool\n- `connect_mcp_server(server)` connect\n- `get_mcp_instructions(server)` get instructions\n- `add_mcp_server(name, ...)` add a server\n- `remove_mcp_server(name)` remove a server' if runtime_english() else "**可用操作**:\n"
            "- `call_mcp_tool(server, tool_name, arguments)` 调用工具\n"
            "- `connect_mcp_server(server)` 连接服务器\n"
            "- `get_mcp_instructions(server)` 获取详细使用说明\n"
            "- `add_mcp_server(name, ...)` 添加新服务器\n"
            "- `remove_mcp_server(name)` 移除服务器")
        )
        return output

    async def _get_instructions(self, params: dict) -> str:
        """获取 MCP 使用说明"""
        server = params["server"]
        instructions = self.agent.mcp_catalog.get_server_instructions(server)

        if instructions:
            return (f'# MCP server {server} instructions\n\n{instructions}' if runtime_english() else f"# MCP 服务器 {server} 使用说明\n\n{instructions}")
        else:
            return (f'❌ Instructions for server {server} not found, or the server does not exist.' if runtime_english() else f"❌ 未找到服务器 {server} 的使用说明，或服务器不存在")

    def _sync_catalog(self, server: str) -> None:
        """同步运行时工具到 catalog（MCPCatalog 内部缓存会自动失效）"""
        sync_tools_after_connect(server, self.agent.mcp_client, self.agent.mcp_catalog)
        logger.info("MCP catalog synced for %s", server)

    # ==================== 连接管理工具 ====================

    async def _connect_server(self, params: dict) -> str:
        """连接到 MCP 服务器"""
        server = params["server"]
        catalog = self.agent.mcp_catalog
        client = self.agent.mcp_client

        if catalog and hasattr(catalog, "has_server") and not catalog.has_server(server):
            return (f"❌ MCP server '{server}' is outside this agent's available scope." if runtime_english() else f"❌ MCP 服务器 '{server}' 不在此 Agent 的可用范围内")

        if client.is_connected(server):
            tools = client.list_tools(server)
            return (f'✅ Connected to {server} ({len(tools)} tools available)' if runtime_english() else f"✅ 已连接到 {server}（{len(tools)} 个工具可用）")

        if not client.has_server(server):
            return (f'❌ Server {server} is not configured. Use add_mcp_server or check the name.' if runtime_english() else f"❌ 服务器 {server} 未配置。请先用 add_mcp_server 添加或检查名称")

        from ..mcp_workspace import prepare_chrome_devtools_args

        await prepare_chrome_devtools_args(client, server)
        result = await client.connect(server)
        if result.success:
            self._sync_catalog(server)
            tools = client.list_tools(server)
            tool_names = [t.name for t in tools]
            return (
                (f"✅ Connected to MCP server: {server}\nDiscovered {len(tools)} tools: {', '.join(tool_names)}" if runtime_english() else f"✅ 已连接到 MCP 服务器: {server}\n"
                f"发现 {len(tools)} 个工具: {', '.join(tool_names)}")
            )
        else:
            return (f'❌ Failed to connect to MCP server: {server}\nReason: {result.error}' if runtime_english() else f"❌ 连接 MCP 服务器失败: {server}\n原因: {result.error}")

    async def _disconnect_server(self, params: dict) -> str:
        """断开 MCP 服务器"""
        server = params["server"]
        client = self.agent.mcp_client

        if not client.is_connected(server):
            return (f'⚪ Server {server} is not connected' if runtime_english() else f"⚪ 服务器 {server} 未连接")

        await client.disconnect(server)
        return (f'✅ Disconnected MCP server: {server}' if runtime_english() else f"✅ 已断开 MCP 服务器: {server}")

    # ==================== 配置管理工具 ====================

    async def _add_server(self, params: dict) -> str:
        """添加 MCP 服务器配置到工作区"""
        from pathlib import Path

        from ...config import settings
        from ..mcp import VALID_TRANSPORTS

        name = params.get("name", "").strip()
        if not name:
            return ('❌ Server name cannot be empty' if runtime_english() else "❌ 服务器名称不能为空")

        transport = params.get("transport", "stdio")
        if transport not in VALID_TRANSPORTS:
            return (
                (f"❌ Unsupported transport: {transport} (supported: {', '.join(sorted(VALID_TRANSPORTS))})" if runtime_english() else f"❌ 不支持的传输协议: {transport}（支持: {', '.join(sorted(VALID_TRANSPORTS))}）")
            )

        command = params.get("command", "")
        url = params.get("url", "")

        if transport == "stdio" and not command:
            return ('❌ stdio mode requires command' if runtime_english() else "❌ stdio 模式需要指定 command 参数")
        if transport in ("streamable_http", "sse") and not url:
            return (f'❌ {transport} mode requires url' if runtime_english() else f"❌ {transport} 模式需要指定 url 参数")

        result = await add_server_to_workspace(
            name=name,
            transport=transport,
            command=command,
            args=params.get("args", []),
            env=params.get("env", {}),
            url=url,
            description=params.get("description", name),
            instructions=params.get("instructions", ""),
            auto_connect=params.get("auto_connect", False),
            headers=params.get("headers") or None,
            config_base_dir=settings.mcp_config_path,
            search_bases=[settings.project_root, Path.cwd()],
            client=self.agent.mcp_client,
            catalog=self.agent.mcp_catalog,
        )

        cr = result.get("connect_result") or {}
        if cr.get("connected"):
            tools = self.agent.mcp_client.list_tools(name)
            tool_names = [t.name for t in tools]
            connect_msg = (f"\n\n✅ Automatically connected; discovered {len(tools)} tools: {', '.join(tool_names)}" if runtime_english() else f"\n\n✅ 已自动连接，发现 {len(tools)} 个工具: {', '.join(tool_names)}")
        else:
            connect_msg = (
                (f'''\n\n⚠️ Automatic connection failed: {cr.get('error', '未知')}\nConfiguration saved. Retry manually later with `connect_mcp_server("{name}")`.''' if runtime_english() else f"\n\n⚠️ 自动连接失败: {cr.get('error', '未知')}\n"
                f'配置已保存，可稍后手动调用 `connect_mcp_server("{name}")` 重试')
            )

        return (
            (f"✅ Added MCP server: {name}\n  Transport: {transport}\n  Configuration path: {result['path']}{connect_msg}" if runtime_english() else f"✅ 已添加 MCP 服务器: {name}\n"
            f"  传输: {transport}\n"
            f"  配置路径: {result['path']}"
            f"{connect_msg}")
        )

    async def _remove_server(self, params: dict) -> str:
        """移除 MCP 服务器配置"""
        from ...config import settings

        name = params.get("name", "").strip()
        if not name:
            return ('❌ Server name cannot be empty' if runtime_english() else "❌ 服务器名称不能为空")

        result = await remove_server_from_workspace(
            name,
            config_base_dir=settings.mcp_config_path,
            builtin_dir=settings.mcp_builtin_path,
            client=self.agent.mcp_client,
            catalog=self.agent.mcp_catalog,
        )

        if result["status"] == "error":
            return f"❌ {result['message']}"
        return (f'✅ Removed MCP server: {name}' if runtime_english() else f"✅ 已移除 MCP 服务器: {name}")

    async def _reload_servers(self, params: dict) -> str:
        """重新加载所有 MCP 配置

        直接操作全局共享的 mcp_client/mcp_catalog，避免在 pool agent
        上调用 _load_mcp_servers()（那会触发 _start_builtin_mcp_servers 等
        只应在 master agent 上执行的初始化逻辑）。
        """
        from ...config import settings

        scan_dirs = [
            settings.mcp_builtin_path,
            settings.project_root / ".mcp",
            settings.mcp_config_path,
        ]

        counts = await reload_all_servers(
            client=self.agent.mcp_client,
            catalog=self.agent.mcp_catalog,
            scan_dirs=scan_dirs,
        )

        return (
            (f"✅ MCP configuration reloaded\n  In catalog: {counts['catalog_count']} servers\n  Connectable: {counts['client_count']} servers\n  Previously connected servers disconnected: {counts['previously_connected']}\n\nUse `connect_mcp_server(server)` to reconnect." if runtime_english() else f"✅ MCP 配置已重新加载\n"
            f"  目录中: {counts['catalog_count']} 个服务器\n"
            f"  可连接: {counts['client_count']} 个服务器\n"
            f"  之前已连接的 {counts['previously_connected']} 个服务器已断开\n\n"
            f"使用 `connect_mcp_server(server)` 重新连接")
        )


def _build_mcp_envelope(
    *,
    status: str,
    server: str,
    tool: str,
    auto_connected: bool = False,
    reconnected: bool = False,
    error: str = "",
) -> str:
    """Render a stable provenance envelope for downstream parsers.

    Mirrors the ``[OPENAKITA_SOURCE]`` pattern used by web_fetch / browser:
    a single line ``[OPENAKITA_MCP] {json}`` carrying server, tool, status
    and connection lifecycle hints. Frontend / chat route can lift this into
    structured `mcp_call` events without scraping the natural-language reply.
    """
    payload: dict[str, Any] = {
        "status": status,
        "server": server,
        "tool": tool,
        "auto_connected": auto_connected,
        "reconnected": reconnected,
    }
    if error:
        payload["error"] = error[:400]
    return f"[OPENAKITA_MCP] {json.dumps(payload, ensure_ascii=False)}"


def create_handler(agent: "Agent"):
    """创建 MCP 处理器"""
    handler = MCPHandler(agent)
    return handler.handle
