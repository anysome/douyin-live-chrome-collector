//go:build ignore

// basic 演示在一条 TCP 连接上用 yamux 多路复用：服务端 Accept、客户端 Open 多路流。
// 运行： go run basic.go
package main

import (
	"fmt"
	"io"
	"log"
	"net"
	"sync"

	yamux "cnb.cool/zishuo/yamux"
)

func main() {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		log.Fatal(err)
	}
	defer ln.Close()

	// 服务端：一条 conn 上开会话，Accept 多路流并 echo
	go func() {
		conn, err := ln.Accept()
		if err != nil {
			return
		}
		sess, err := yamux.Server(conn, yamux.DefaultConfig())
		if err != nil {
			return
		}
		defer sess.Close()
		for {
			stream, err := sess.AcceptStream()
			if err != nil {
				return
			}
			// 每路流独立处理；单个 stream 的写收敛在本 goroutine
			go func(s net.Conn) {
				defer s.Close()
				_, _ = io.Copy(s, s) // echo
			}(stream)
		}
	}()

	// 客户端：拨号后开会话，并发开多路流
	conn, err := net.Dial("tcp", ln.Addr().String())
	if err != nil {
		log.Fatal(err)
	}
	sess, err := yamux.Client(conn, yamux.DefaultConfig())
	if err != nil {
		log.Fatal(err)
	}
	defer sess.Close()

	var wg sync.WaitGroup
	for i := 0; i < 3; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			stream, err := sess.OpenStream()
			if err != nil {
				log.Printf("open #%d: %v", id, err)
				return
			}
			defer stream.Close() // Stream 是 net.Conn，务必 Close

			msg := fmt.Sprintf("hello from stream %d", id)
			if _, err := stream.Write([]byte(msg)); err != nil {
				return
			}
			buf := make([]byte, len(msg))
			if _, err := io.ReadFull(stream, buf); err != nil {
				return
			}
			log.Printf("stream %d echoed: %s", id, buf)
		}(i)
	}
	wg.Wait()

	if rtt, err := sess.Ping(); err == nil {
		log.Printf("ping rtt=%s", rtt)
	}
}
