package main

import (
	"bufio"
	"bytes"
	"fmt"
	"os"
)

var in = bufio.NewScanner(os.Stdin)
var out = bufio.NewWriterSize(os.Stdout, 65536)

func read() []byte {
	if !in.Scan() {
		panic("truncated input")
	}
	return in.Bytes()
}
func number(line *[]byte) int {
	v := 0
	for i, c := range *line {
		if c == ' ' {
			*line = (*line)[i+1:]
			return v
		}
		v = v*10 + int(c-'0')
	}
	*line = nil
	return v
}

func route(board []byte, w, start, goal int) int {
	if board[start] == 0 || board[goal] == 0 {
		return -1
	}
	free := bytes.Clone(board)
	var q [10][]int
	q[0] = append(q[0], start)
	free[start] = 0
	dist := 0
	for live := 1; live > 0; {
		for len(q[dist%10]) == 0 {
			dist++
		}
		k := dist % 10
		j := len(q[k]) - 1
		u := q[k][j]
		q[k] = q[k][:j]
		if u == goal {
			return dist
		}
		live--
		for _, v := range [4]int{u - 1, u + 1, u - w, u + w} {
			if c := free[v]; c > 0 {
				free[v] = 0
				b := (dist + int(c)) % 10
				q[b] = append(q[b], v)
				live++
			}
		}
	}
	return -1
}

func paths(n, x, count int) {
	w := n + 2
	board := make([]byte, w*w)
	index := func(i int) int { return i + 2*(i/n) + n + 3 }
	for i := range n * n {
		x = x * 48271 % 2147483647
		board[index(i)] = byte(x % 11 % 10)
	}
	for range count {
		line := read()
		a := index(number(&line))
		b := index(number(&line))
		cell := index(number(&line))
		board[cell] = byte(number(&line))
		fmt.Fprintln(out, route(board, w, a, b))
	}
}

type Stats struct{ total, sum, peak, bad, run, longest int }

func replay(n, count int) {
	rows := make([]Stats, n)
	for range count {
		line := read()
		id := number(&line)
		ms := number(&line)
		code := number(&line)
		if !bytes.HasPrefix(line, []byte("/dispatch/")) {
			continue
		}
		s := &rows[id]
		s.total++
		s.sum += ms
		s.peak = max(ms, s.peak)
		if ms >= 250 || code >= 500 {
			s.bad++
			s.run++
			s.longest = max(s.longest, s.run)
		} else {
			s.run = 0
		}
	}
	for i, s := range rows {
		if s.total > 0 {
			fmt.Fprintln(out, i, s.total, s.sum, s.peak, s.bad, s.longest)
		}
	}
}

func main() {
	for in.Scan() {
		line := in.Bytes()
		op := line[0]
		if op != 'P' {
			line = line[2:]
			n := number(&line)
			x := number(&line)
			switch op {
			case 'R':
				paths(n, x, number(&line))
			case 'T':
				replay(n, x)
			default:
				panic("invalid command")
			}
		}
		fmt.Fprintln(out, ".")
		if err := out.Flush(); err != nil {
			panic(err)
		}
	}
	if err := in.Err(); err != nil {
		panic(err)
	}
}
