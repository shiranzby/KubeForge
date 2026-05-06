package redisclient

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"net"
	"strconv"
	"strings"
	"time"
)

// Client is a minimal, zero-dependency RESP2 TCP client for Redis.
type Client struct {
	addr     string
	password string
	timeout  time.Duration
}

// New returns a Redis client configured with dial/read/write timeout.
func New(addr, password string, timeout time.Duration) *Client {
	if timeout <= 0 {
		timeout = 2 * time.Second
	}
	return &Client{
		addr:     addr,
		password: password,
		timeout:  timeout,
	}
}

func (c *Client) do(args ...string) (string, error) {
	conn, err := net.DialTimeout("tcp", c.addr, c.timeout)
	if err != nil {
		return "", err
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(c.timeout))

	br := bufio.NewReader(conn)
	if c.password != "" {
		if err := writeCmd(conn, "AUTH", c.password); err != nil {
			return "", err
		}
		if _, err := readResp(br); err != nil {
			return "", fmt.Errorf("redis auth failed: %w", err)
		}
	}

	if err := writeCmd(conn, args...); err != nil {
		return "", err
	}
	return readResp(br)
}

func writeCmd(w io.Writer, args ...string) error {
	var b strings.Builder
	fmt.Fprintf(&b, "*%d\r\n", len(args))
	for _, a := range args {
		fmt.Fprintf(&b, "$%d\r\n%s\r\n", len(a), a)
	}
	_, err := io.WriteString(w, b.String())
	return err
}

func readResp(br *bufio.Reader) (string, error) {
	line, err := br.ReadString('\n')
	if err != nil {
		return "", err
	}
	line = strings.TrimSuffix(strings.TrimSuffix(line, "\n"), "\r")
	if line == "" {
		return "", errors.New("empty redis response")
	}
	switch line[0] {
	case '+':
		return line[1:], nil
	case ':':
		return line[1:], nil
	case '-':
		return "", errors.New(line[1:])
	case '$':
		n, err := strconv.Atoi(line[1:])
		if err != nil {
			return "", fmt.Errorf("invalid bulk length: %w", err)
		}
		if n < 0 {
			return "", nil
		}
		if n > 16*1024*1024 {
			return "", fmt.Errorf("bulk string too large: %d bytes", n)
		}
		buf := make([]byte, n+2)
		if _, err := io.ReadFull(br, buf); err != nil {
			return "", err
		}
		return string(buf[:n]), nil
	default:
		return "", fmt.Errorf("unsupported RESP prefix %q", line[0])
	}
}

// Ping checks Redis liveness and authentication.
func (c *Client) Ping() error {
	res, err := c.do("PING")
	if err != nil {
		return err
	}
	if strings.ToUpper(res) != "PONG" {
		return fmt.Errorf("unexpected PING response: %q", res)
	}
	return nil
}

// Get fetches a string value; missing keys return ("", nil).
func (c *Client) Get(key string) (string, error) {
	return c.do("GET", key)
}

// Set stores a string value.
func (c *Client) Set(key, val string) error {
	_, err := c.do("SET", key, val)
	return err
}

// Incr atomically increments an integer key and returns the new value.
func (c *Client) Incr(key string) (int64, error) {
	res, err := c.do("INCR", key)
	if err != nil {
		return 0, err
	}
	return strconv.ParseInt(res, 10, 64)
}
