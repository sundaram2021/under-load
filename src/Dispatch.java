import java.io.*;
import java.util.Arrays;

public final class Dispatch {
    private static final BufferedInputStream IN = new BufferedInputStream(System.in, 65536);
    private static final PrintWriter OUT = new PrintWriter(new BufferedOutputStream(System.out));
    private static final String PREFIX = "/dispatch/";

    static int number() throws IOException {
        int n = 0, c;
        while ((c = IN.read()) > 32) n = n * 10 + c - '0';
        if (c == -1) throw new EOFException();
        return n;
    }

    static boolean dispatchPath() throws IOException {
        int i = 0, c;
        boolean ok = true;
        while ((c = IN.read()) > 32) {
            if (i < PREFIX.length() && c != PREFIX.charAt(i)) ok = false;
            ++i;
        }
        return ok && i >= PREFIX.length();
    }

    static int route(byte[] grid, int w, int start, int goal) {
        if (grid[start] == 0 || grid[goal] == 0) return -1;
        byte[] free = grid.clone();
        int[][] bins = new int[10][256];
        int[] sizes = new int[10];
        int[] steps = {-1, 1, -w, w};
        bins[0][sizes[0]++] = start;
        free[start] = 0;
        int live = 1, dist = 0;
        while (live > 0) {
            while (sizes[dist % 10] == 0) ++dist;
            int k = dist % 10;
            int u = bins[k][--sizes[k]];
            if (u == goal) return dist;
            --live;
            for (int step : steps) {
                int v = u + step;
                int c = free[v];
                if (c == 0) continue;
                free[v] = 0;
                int b = (dist + c) % 10;
                if (sizes[b] == bins[b].length)
                    bins[b] = Arrays.copyOf(bins[b], sizes[b] * 2);
                bins[b][sizes[b]++] = v;
                ++live;
            }
        }
        return -1;
    }

    static int index(int i, int n) { return i + 2 * (i / n) + n + 3; }

    static void paths() throws IOException {
        int n = number(), w = n + 2;
        long seed = number();
        int count = number();
        byte[] board = new byte[w * w];
        for (int i = 0; i < n * n; ++i) {
            seed = seed * 48271 % 2147483647;
            board[index(i,n)] = (byte)(seed % 11 % 10);
        }
        while (count-- > 0) {
            int a = index(number(), n), b = index(number(), n);
            int cell = index(number(), n);
            board[cell] = (byte)number();
            OUT.println(route(board, w, a, b));
        }
    }

    static void replay() throws IOException {
        int n = number(), count = number();
        long[] stats = new long[6 * n];
        while (count-- > 0) {
            int i = number() * 6, ms = number(), code = number();
            if (!dispatchPath()) continue;
            stats[i]++;
            stats[i+1] += ms;
            stats[i+2] = Math.max(stats[i+2], ms);
            if (ms >= 250 || code >= 500) {
                stats[i+3]++;
                stats[i+4] = Math.max(stats[i+4], ++stats[i+5]);
            } else stats[i+5] = 0;
        }
        for (int i = 0; i < stats.length; i += 6)
            if (stats[i] != 0)
                OUT.println(i/6 + " " + stats[i] + " " + stats[i+1] + " " +
                    stats[i+2] + " " + stats[i+3] + " " + stats[i+4]);
    }

    public static void main(String[] args) throws IOException {
        int op;
        while ((op = IN.read()) != -1) {
            IN.read(); // delimiter
            switch (op) {
                case 'P' -> {}
                case 'R' -> paths();
                case 'T' -> replay();
                default -> throw new IOException("invalid command");
            }
            OUT.println(".");
            OUT.flush();
        }
    }
}
