// JDK 24 이상 (JEP 496 ML-KEM). JEP 496 문서의 예제를 실행 가능한 형태로 감쌌습니다.
// 실행: java MlKemExample.java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class MlKemExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator g = KeyPairGenerator.getInstance("ML-KEM");
        KeyPair kp = g.generateKeyPair();                 // 기본값 ML-KEM-768

        // 보내는 쪽: 공개키로 캡슐화
        KEM ks = KEM.getInstance("ML-KEM");
        KEM.Encapsulator enc = ks.newEncapsulator(kp.getPublic());
        KEM.Encapsulated encap = enc.encapsulate();
        byte[] msg = encap.encapsulation();               // 상대에게 보낼 암호문
        SecretKey sks = encap.key();

        // 받는 쪽: 개인키로 역캡슐화
        KEM kr = KEM.getInstance("ML-KEM");
        KEM.Decapsulator dec = kr.newDecapsulator(kp.getPrivate());
        SecretKey skr = dec.decapsulate(msg);             // sks와 같은 키

        System.out.println("암호문 크기: " + msg.length + " 바이트");
        System.out.println("두 비밀이 같은가? " + Arrays.equals(sks.getEncoded(), skr.getEncoded()));
    }
}
