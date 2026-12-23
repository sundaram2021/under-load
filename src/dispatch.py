"""Dispatch worker. The runner supplies canonical ASCII command streams."""
import sys


def route(board, width, start, target):
    if not board[start] or not board[target]:
        return -1
    free = board.copy()
    buckets = [[] for _ in range(10)]
    buckets[0].append(start)
    free[start] = 0
    distance, live = 0, 1
    while live:
        bucket = buckets[distance % 10]
        if not bucket:
            distance += 1
            continue
        u = bucket.pop()
        if u == target:
            return distance
        live -= 1
        # Every incoming edge costs the same. The first settled neighbour
        # gives the final distance, so each cell is queued at most once.
        for v in (u - 1, u + 1, u - width, u + width):
            cost = free[v]
            if cost:
                buckets[(distance + cost) % 10].append(v)
                free[v] = 0
                live += 1
    return -1


def paths(read, n, x, count):
    width = n + 2
    board = bytearray(width * width)
    for row in range(1, n + 1):
        left = width * row + 1
        for k in range(left, left + n):
            x = x * 48271 % 2147483647
            board[k] = x % 11 % 10

    def index(i):
        return i + 2 * (i // n) + n + 3

    for _ in range(count):
        a, b, cell, cost = map(int, read().split())
        board[index(cell)] = cost
        yield str(route(board, width, index(a), index(b)))


def replay(read, n, count):
    rows = [[0] * 6 for _ in range(n)]
    for _ in range(count):
        key, value, status, path = read().split()
        if not path.startswith(b"/dispatch/"):
            continue
        s = rows[int(key)]
        ms = int(value)
        s[0] += 1
        s[1] += ms
        if ms > s[2]:
            s[2] = ms
        if ms >= 250 or int(status) >= 500:
            s[3] += 1
            s[5] += 1
            if s[5] > s[4]:
                s[4] = s[5]
        else:
            s[5] = 0
    for i, s in enumerate(rows):
        if s[0]:
            yield f"{i} {s[0]} {s[1]} {s[2]} {s[3]} {s[4]}"


if __name__ == "__main__":
    read = sys.stdin.buffer.readline
    while header := read():
        op, *args = header.split()
        if op != b"P":
            for result in {b"R": paths, b"T": replay}[op](read, *map(int, args)):
                print(result)
        print(".", flush=True)
