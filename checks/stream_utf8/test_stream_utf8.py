"""post_stream against a local server that sends an event stream marked text/event-stream without a charset (as the supervisor's replies on
OpenRouter evidently came), cut into 7-byte writes so that multibyte characters are split between writes.   usage: test_stream_utf8.py HARNESS_DIR"""
import sys, json, threading, http.server, socketserver
sys.path.insert(0, sys.argv[1])
import loop
loop.QUIET.on = True
TEXT = "gap ≈9.5 ms – 25 Gb/s → 1 µs × 2, “quoted”"
class Hd(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.end_headers()
        body = b''.join(b'data: ' + json.dumps({"choices": [{"delta": {"content": p}, "finish_reason": None}]}, ensure_ascii=False).encode('utf-8') + b'\n\n' for p in (TEXT[:6], TEXT[6:]))
        body += b'data: ' + json.dumps({"choices": [{"delta": {}, "finish_reason": "stop"}], "usage": {"completion_tokens": 3}}).encode() + b'\n\ndata: [DONE]\n\n'
        for i in range(0, len(body), 7):
            self.wfile.write(body[i:i + 7]); self.wfile.flush()
    def log_message(self, *a): pass
srv = socketserver.TCPServer(('127.0.0.1', 0), Hd); threading.Thread(target=srv.serve_forever, daemon=True).start()
got = loop.post_stream(f'http://127.0.0.1:{srv.server_address[1]}/v1/chat/completions', {"model": "x", "messages": []}, 30)["choices"][0]["message"]["content"]
srv.shutdown()
print('sent:', TEXT.encode('unicode_escape').decode()); print('got: ', got.encode('unicode_escape').decode()); print('SAME' if got == TEXT else 'MANGLED')
