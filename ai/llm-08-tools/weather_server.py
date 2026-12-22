"""두 번째 MCP 서버. 호스트 코드를 고치지 않고 서버만 하나 더 연결해 보기 위한 것입니다."""
from mcp.server import MCPServer
import tools as T

mcp = MCPServer("weather")

@mcp.tool()
def get_weather(city: str) -> str:
    """도시의 오늘 날씨를 조회합니다."""
    return T.get_weather(city)

if __name__ == "__main__":
    mcp.run()
