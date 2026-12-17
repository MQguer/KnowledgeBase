"""Optional WSGI mount for a team's existing authenticated service. No listener or writes."""
import json
import threading

from .mcp import Library, TOOLS


def create_app(root, project=None):
    """One fixed library per audience. Mount behind your existing authentication and authorization."""
    library = Library(root, project)
    lock = threading.Lock()
    names = {tool['name'] for tool in TOOLS}

    def application(environ, start_response):
        def reply(status, result):
            body = json.dumps(result, default=str, ensure_ascii=False).encode()
            start_response(status, [('Content-Type', 'application/json; charset=utf-8'),
                                    ('Content-Length', str(len(body))), ('Cache-Control', 'no-store')])
            return [body]

        method, path = environ['REQUEST_METHOD'], environ['PATH_INFO']
        if path == '/tools' and method == 'GET':
            return reply('200 OK', {'tools': TOOLS})
        name = path.rsplit('/', 1)[-1]
        if name not in names or path != '/tools/' + name:
            return reply('404 Not Found', {'error': '没有此工具'})
        if method != 'POST':
            return reply('405 Method Not Allowed', {'error': '请用 POST 提交 JSON 参数'})
        try:
            length = int(environ.get('CONTENT_LENGTH') or 0)
            args = json.loads(environ['wsgi.input'].read(length)) if length > 0 else {}
            with lock:
                result = library.call(name, args)
        except (ValueError, TypeError, KeyError) as exc:
            return reply('400 Bad Request', {'error': str(exc)})
        except OSError:
            return reply('503 Service Unavailable', {'error': '知识目录正在变化或不可用，请稍后重试'})
        return reply('200 OK', result)

    return application
