import java.util.Random;

/** java.util.Random의 nextInt() 결과 두 개만 보고 그다음 값을 맞힙니다. */
public class Predict {
    static final long A = 0x5DEECE66DL, C = 0xBL, MASK = (1L << 48) - 1;

    static long next(long state) { return (state * A + C) & MASK; }
    static int output(long state) { return (int) (state >>> 16); }   // 48비트 중 위쪽 32비트만 공개

    public static void main(String[] args) {
        Random target = new Random();              // 씨앗을 모르는 난수 생성기
        int first = target.nextInt(), second = target.nextInt();
        System.out.println("관찰한 값: " + first + ", " + second);

        long start = System.nanoTime(), found = -1;
        int matches = 0;
        for (int low = 0; low < (1 << 16); low++) {                  // 숨은 16비트를 전부 대입
            long state = ((first & 0xFFFFFFFFL) << 16) | low;
            if (output(next(state)) == second) { found = next(state); matches++; }
        }
        double ms = (System.nanoTime() - start) / 1e6;
        System.out.printf("65,536가지 중 맞는 상태 %d개, %.2f ms%n", matches, ms);

        System.out.println("      예측          실제");
        for (int i = 0; i < 5; i++) {
            found = next(found);
            System.out.printf("%12d  %12d%n", output(found), target.nextInt());
        }
    }
}
