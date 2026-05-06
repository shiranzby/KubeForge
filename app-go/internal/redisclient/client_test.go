package redisclient

import (
	"bufio"
	"net"
	"strconv"
	"strings"
	"testing"
	"time"
)

func startMockRedis(t *testing.T, wantPass string) (string, func()) {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listen: %v", err)
	}
	kv := map[string]string{}
	done := make(chan struct{})
	go func() {
		defer close(done)
		for {
			conn, err := ln.Accept()
			if err != nil {
				return
			}
			go func(c net.Conn) {
				defer c.Close()
				br := bufio.NewReader(c)
				authed := wantPass == ""
				for {
					header, err := br.ReadString('\n')
					if err != nil {
						return
					}
					header = strings.TrimSpace(header)
					if !strings.HasPrefix(header, "*") {
						return
					}
					argc, err := strconv.Atoi(header[1:])
					if err != nil {
						return
					}
					args := make([]string, 0, argc)
					for i := 0; i < argc; i++ {
						if _, err := br.ReadString('\n'); err != nil {
							return
						}
						val, err := br.ReadString('\n')
						if err != nil {
							return
						}
						args = append(args, strings.TrimSuffix(strings.TrimSuffix(val, "\n"), "\r"))
					}
					if len(args) == 0 {
						continue
					}
					cmd := strings.ToUpper(args[0])
					switch cmd {
					case "AUTH":
						if len(args) == 2 && args[1] == wantPass {
							authed = true
							_, _ = c.Write([]byte("+OK\r\n"))
						} else {
							_, _ = c.Write([]byte("-ERR invalid password\r\n"))
						}
					case "PING":
						if !authed {
							_, _ = c.Write([]byte("-NOAUTH Authentication required.\r\n"))
							continue
						}
						_, _ = c.Write([]byte("+PONG\r\n"))
					case "SET":
						if !authed || len(args) < 3 {
							_, _ = c.Write([]byte("-ERR bad SET\r\n"))
							continue
						}
						kv[args[1]] = args[2]
						_, _ = c.Write([]byte("+OK\r\n"))
					case "GET":
						if !authed || len(args) < 2 {
							_, _ = c.Write([]byte("-ERR bad GET\r\n"))
							continue
						}
						v, ok := kv[args[1]]
						if !ok {
							_, _ = c.Write([]byte("$-1\r\n"))
						} else {
							_, _ = c.Write([]byte("$" + strconv.Itoa(len(v)) + "\r\n" + v + "\r\n"))
						}
					case "INCR":
						if !authed || len(args) < 2 {
							_, _ = c.Write([]byte("-ERR bad INCR\r\n"))
							continue
						}
						n, _ := strconv.ParseInt(kv[args[1]], 10, 64)
						n++
						kv[args[1]] = strconv.FormatInt(n, 10)
						_, _ = c.Write([]byte(":" + kv[args[1]] + "\r\n"))
					default:
						_, _ = c.Write([]byte("-ERR unknown cmd\r\n"))
					}
				}
			}(conn)
		}
	}()
	return ln.Addr().String(), func() {
		_ = ln.Close()
		<-done
	}
}

func TestRedisClientRoundTrip(t *testing.T) {
	addr, stop := startMockRedis(t, "s3cr3t")
	defer stop()

	cli := New(addr, "s3cr3t", time.Second)
	if err := cli.Ping(); err != nil {
		t.Fatalf("Ping failed: %v", err)
	}
	if err := cli.Set("kubeforge:mode", "gitops"); err != nil {
		t.Fatalf("Set failed: %v", err)
	}
	got, err := cli.Get("kubeforge:mode")
	if err != nil || got != "gitops" {
		t.Fatalf("Get mismatch: got=%q err=%v", got, err)
	}
	miss, err := cli.Get("kubeforge:missing")
	if err != nil || miss != "" {
		t.Fatalf("missing Get mismatch: got=%q err=%v", miss, err)
	}
	n1, err := cli.Incr("kubeforge:visits")
	if err != nil || n1 != 1 {
		t.Fatalf("Incr 1 failed: n=%d err=%v", n1, err)
	}
	n2, err := cli.Incr("kubeforge:visits")
	if err != nil || n2 != 2 {
		t.Fatalf("Incr 2 failed: n=%d err=%v", n2, err)
	}

	bad := New(addr, "wrong", time.Second)
	if err := bad.Ping(); err == nil {
		t.Fatal("expected auth error with wrong password")
	}
}
