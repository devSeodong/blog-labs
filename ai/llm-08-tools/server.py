"""동이상사 MCP 서버. 도구 함수에 @mcp.tool()만 붙이면 이름·설명·입력 형식이 자동으로 공개됩니다."""
from mcp.server import MCPServer
import tools as T

mcp = MCPServer("dongi-store")

@mcp.tool()
def get_stock(item: str) -> str:
    """문구점 상품의 현재 재고 수량을 조회합니다."""
    return T.get_stock(item)

@mcp.tool()
def get_schedule(date: str) -> str:
    """특정 날짜(YYYY-MM-DD)의 회사 일정을 조회합니다."""
    return T.get_schedule(date)

if __name__ == "__main__":
    mcp.run()
