import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;

/** 자기 이름과 Java 버전을 알려 주는 작은 웹 서버입니다. PORT를 정하지 않으면 8080번 포트를 씁니다. */
public class Server {
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        final byte[] body = (System.getenv("APP_NAME") + " · Java " + System.getProperty("java.version") + "\n").getBytes("UTF-8");
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.createContext("/", exchange -> {
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
    }
}
