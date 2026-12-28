import java.util.*;

/** 현재 시각을 씨앗으로 만든 6자리 인증번호를, 발급 시각을 앞뒤 5초로만 아는 상태에서 좁혀 봅니다. */
public class TimeSeed {
    static int code(Random r) { return r.nextInt(1_000_000); }

    public static void main(String[] args) {
        long issued = System.currentTimeMillis();
        Random server = new Random(issued);                          // 잘못된 방식
        int mine = code(server), next = code(server);
        System.out.printf("내가 받은 번호: %06d%n", mine);

        long guess = issued + new Random().nextInt(4001) - 2000;     // 공격자가 짐작한 시각(오차 2초 이내)
        List<Integer> candidates = new ArrayList<>();
        int tried = 0;
        for (long t = guess - 5000; t <= guess + 5000; t++) {
            tried++;
            Random r = new Random(t);
            if (code(r) == mine) candidates.add(code(r));
        }
        System.out.printf("시도한 씨앗 %,d개, 남은 후보 %d개%n", tried, candidates.size());
        System.out.printf("다음 사람 번호 예측: %s / 실제: %06d%n", candidates, next);
    }
}
