import io
import json
import threading
import unittest
from unittest.mock import patch
from urllib.request import urlopen
import server

class Demo(unittest.TestCase):
    def test_trend(self):
        self.assertEqual(server.predict([10]*6), 10)
        self.assertEqual(server.predict([1,2,3,4,5,6]), 9)
        self.assertEqual(server.predict([6,5,4,3,2,1]), 0)

    def test_invalid(self):
        for x in ([], [float('nan')]*6, [-1]*6):
            with self.assertRaises(ValueError):
                server.predict(x)

    def test_prometheus(self):
        for end, valid in [(60, True), (40, False), (59, False)]:
            rows = [[i,'4'] for i in (10,20,30,40,50,end)]
            data = json.dumps(dict(data=dict(result=[dict(values=rows)]))).encode()
            with patch('server.urlopen', return_value=io.BytesIO(data)):
                if valid:
                    self.assertEqual(server.history(60), [4]*6)
                else:
                    self.assertRaises(ValueError, server.history, 60)

    def test_http(self):
        s = server.ThreadingHTTPServer(('127.0.0.1',0), server.Handler)
        s.exporter = False
        threading.Thread(target=s.serve_forever,daemon=True).start()
        def get(path):
            with urlopen('http://127.0.0.1:%d/' % s.server_port + path) as r:
                return r.read()
        try:
            get('')
            self.assertIn(b'demo_requests_total 1', get('metrics'))
            s.exporter = True
            server.last = (server.time.monotonic(), 17)
            self.assertIn(b'forecast_rps 17', get('metrics'))
            server.last = (server.time.monotonic()-30, 17)
            self.assertNotIn(b'forecast_rps', get('metrics'))
        finally:
            s.shutdown()
            s.server_close()
