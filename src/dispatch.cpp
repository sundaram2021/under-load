#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

using Board = std::vector<uint8_t>;

int route(const Board &board, int width, int start, int goal) {
    if (!board[start] || !board[goal]) return -1;
    Board free = board;
    std::array<std::vector<int>, 10> q;
    q[0].push_back(start);
    free[start] = 0;
    int distance = 0;
    for (int live = 1; live > 0; ) {
        while (q[distance % 10].empty()) ++distance;
        auto &bucket = q[distance % 10];
        int u = bucket.back();
        bucket.pop_back();
        if (u == goal) return distance;
        --live;
        for (int v : {u - 1, u + 1, u - width, u + width}) {
            if (int cost = free[v]) {
                q[(distance + cost) % 10].push_back(v);
                free[v] = 0;
                ++live;
            }
        }
    }
    return -1;
}

void paths(int n, uint64_t seed, int count) {
    int width = n + 2;
    Board board(width * width);
    auto index = [n](int i) { return i + 2 * (i / n) + n + 3; };
    for (int i = 0; i < n * n; ++i) {
        seed = seed * 48271 % 2147483647;
        board[index(i)] = seed % 11 % 10;
    }
    int a, b, cell, cost;
    while (count--) {
        std::cin >> a >> b >> cell >> cost;
        board[index(cell)] = cost;
        std::cout << route(board, width, index(a), index(b)) << '\n';
    }
}

struct Stats {
    uint64_t hits{}, sum{}, peak{}, bad{}, run{}, longest{};
};

void replay(int n, int count) {
    std::vector<Stats> stats(n);
    std::string path;
    int id, code;
    uint64_t ms;
    while (count--) {
        std::cin >> id >> ms >> code >> path;
        if (!path.starts_with("/dispatch/")) continue;
        auto &s = stats[id];
        ++s.hits;
        s.sum += ms;
        s.peak = std::max(s.peak, ms);
        if (ms >= 250 || code >= 500) {
            ++s.bad;
            s.longest = std::max(s.longest, ++s.run);
        } else s.run = 0;
    }
    for (int i = 0; i < n; ++i) {
        auto &s = stats[i];
        if (s.hits) std::cout << i << ' ' << s.hits << ' ' << s.sum << ' '
            << s.peak << ' ' << s.bad << ' ' << s.longest << '\n';
    }
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cin.exceptions(std::ios::badbit);
    char op;
    int n, count;
    uint64_t seed;
    while (std::cin >> op) {
        if (op == 'R') {
            std::cin >> n >> seed >> count;
            paths(n, seed, count);
        } else if (op == 'T') {
            std::cin >> n >> count;
            replay(n, count);
        } else if (op != 'P') return 2;
        std::cout << ".\n" << std::flush;
    }
}
