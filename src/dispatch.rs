use std::io::{self, BufRead, Write};

fn route(board: &[u8], width: usize, start: usize, goal: usize) -> i32 {
    if board[start] == 0 || board[goal] == 0 {
        return -1;
    }
    let mut free = board.to_vec();
    let mut bins: [Vec<usize>; 10] = std::array::from_fn(|_| vec![]);
    bins[0].push(start);
    free[start] = 0;
    let (mut live, mut distance) = (1usize, 0usize);
    while live > 0 {
        while bins[distance % 10].is_empty() {
            distance += 1;
        }
        let u = bins[distance % 10].pop().unwrap();
        if u == goal {
            return distance as i32;
        }
        live -= 1;
        for v in [u - 1, u + 1, u - width, u + width] {
            let cost = free[v] as usize;
            if cost != 0 {
                free[v] = 0;
                bins[(distance + cost) % 10].push(v);
                live += 1;
            }
        }
    }
    -1
}

#[derive(Clone, Default)]
struct Stats {
    total: usize, sum: usize, peak: usize, bad: usize, run: usize, longest: usize,
}

fn num(s: &str) -> usize {
    s.parse().unwrap()
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let (mut header, mut line) = (String::new(), String::new());
    loop {
        header.clear();
        if input.read_line(&mut header)? == 0 { break; }
        let mut h = header.split_ascii_whitespace();
        match h.next().unwrap() {
            "P" => (),
            "R" => {
                let n = num(h.next().unwrap());
                let mut x = num(h.next().unwrap());
                let count = num(h.next().unwrap());
                let w = n + 2;
                let index = |i: usize| i + 2 * (i / n) + n + 3;
                let mut grid = vec![0u8; w * w];
                for i in 0..n * n {
                    x = x * 48271 % 2147483647;
                    grid[index(i)] = (x % 11 % 10) as u8;
                }
                for _ in 0..count {
                    line.clear();
                    input.read_line(&mut line)?;
                    let mut it = line.split_ascii_whitespace().map(num);
                    let a = index(it.next().unwrap());
                    let b = index(it.next().unwrap());
                    let cell = index(it.next().unwrap());
                    grid[cell] = it.next().unwrap() as u8;
                    writeln!(out, "{}", route(&grid, w, a, b))?;
                }
            }
            "T" => {
                let mut stats = vec![Stats::default(); num(h.next().unwrap())];
                for _ in 0..num(h.next().unwrap()) {
                    line.clear();
                    input.read_line(&mut line)?;
                    let mut it = line.split_ascii_whitespace();
                    let id = num(it.next().unwrap());
                    let ms = num(it.next().unwrap());
                    let code = num(it.next().unwrap());
                    if !it.next().unwrap().starts_with("/dispatch/") { continue; }
                    let s = &mut stats[id];
                    s.total += 1;
                    s.sum += ms;
                    s.peak = s.peak.max(ms);
                    if ms >= 250 || code >= 500 {
                        s.bad += 1;
                        s.run += 1;
                        s.longest = s.longest.max(s.run);
                    } else { s.run = 0; }
                }
                for (i, s) in stats.iter().enumerate() {
                    if s.total > 0 {
                        writeln!(out, "{} {} {} {} {} {}", i, s.total, s.sum, s.peak, s.bad, s.longest)?;
                    }
                }
            }
            _ => panic!("unknown command"),
        }
        writeln!(out, ".")?;
        out.flush()?;
    }
    Ok(())
}
