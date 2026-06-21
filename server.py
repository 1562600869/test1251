import json
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import date

import db

PORT = 5192


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def _send_html(self, content, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(content.encode('utf-8'))

    def _read_body(self):
        length = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(length).decode('utf-8'))

    def do_OPTIONS(self):
        self._send_json({})

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == '/':
            with open('index.html', 'r', encoding='utf-8') as f:
                self._send_html(f.read())
            return

        if path == '/api/aircraft':
            self._send_json({'data': db.list_aircraft()})
            return

        if path == '/api/fields':
            self._send_json({'data': db.list_fields()})
            return

        if path == '/api/reservations':
            self._send_json({'data': db.list_reservations()})
            return

        if path == '/api/reservations/today':
            field_id = query.get('field_id', [None])[0]
            fid = int(field_id) if field_id else None
            self._send_json({'data': db.today_reservations(fid), 'today': date.today().isoformat()})
            return

        if path == '/api/flight-logs':
            self._send_json({'data': db.list_flight_logs()})
            return

        if path == '/api/stats/field-type-monthly':
            self._send_json({'data': db.monthly_field_type_stats(), 'month': date.today().strftime('%Y年%m月')})
            return

        self._send_json({'error': 'Not Found'}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_body()

        try:
            if path == '/api/aircraft':
                aid = db.add_aircraft(
                    body['model_name'],
                    body['category'],
                    int(body['wingspan_cm']),
                    body['power_type'],
                    body['member_name'],
                    body['member_phone']
                )
                self._send_json({'id': aid, 'message': '飞机档案添加成功'})
                return

            if path == '/api/fields':
                fid = db.add_field(
                    body['name'],
                    body['type'],
                    int(body['max_slots']),
                    body['status']
                )
                self._send_json({'id': fid, 'message': '场地添加成功'})
                return

            if path == '/api/reservations':
                rid = db.make_reservation(
                    int(body['field_id']),
                    body['member_name'],
                    body['member_phone'],
                    body['date'],
                    body['time_slot'],
                    int(body['aircraft_id']) if body.get('aircraft_id') else None
                )
                self._send_json({'id': rid, 'message': '预约成功'})
                return

            if path == '/api/flight-logs':
                lid = db.add_flight_log(
                    body['member_name'],
                    int(body['aircraft_id']),
                    body['date'],
                    int(body['duration_min']),
                    body['weather']
                )
                self._send_json({'id': lid, 'message': '飞行日志添加成功'})
                return

            self._send_json({'error': 'Not Found'}, 404)
        except (ValueError, KeyError) as e:
            self._send_json({'error': str(e)}, 400)
        except Exception as e:
            self._send_json({'error': f'服务器错误: {str(e)}'}, 500)

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_body()

        try:
            if path.startswith('/api/fields/') and path.endswith('/status'):
                field_id = int(path.split('/')[3])
                db.update_field_status(field_id, body['status'])
                self._send_json({'message': '状态更新成功'})
                return

            self._send_json({'error': 'Not Found'}, 404)
        except (ValueError, KeyError) as e:
            self._send_json({'error': str(e)}, 400)
        except Exception as e:
            self._send_json({'error': f'服务器错误: {str(e)}'}, 500)

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")


if __name__ == '__main__':
    db.init_db()
    print(f'数据库初始化完成')
    print(f'服务器启动在 http://localhost:{PORT}')
    server = HTTPServer(('localhost', PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()
