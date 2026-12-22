"""Single-model local bridge for OpenCode. No filesystem or tool execution."""
import asyncio
import os
from aiohttp import ClientSession, ClientTimeout, ClientError, web

import mistral_t3
import t3_workingset as ws
from ws4 import guard, policy as ws4

MODEL = 'nemochonk-nano'
PORT = int(os.getenv('ENGINE_PORT', '8000'))
ENDPOINT = f'http://127.0.0.1:{PORT}/v1/chat/completions'
CLIENT = web.AppKey('client', ClientSession)
LOCK = web.AppKey('lock', asyncio.Lock)


async def startup(app):
    app[LOCK] = asyncio.Lock()
    async with ClientSession(timeout=ClientTimeout(total=None, sock_read=900)) as http:
        app[CLIENT] = http
        yield


async def models(request):
    return web.json_response({'object': 'list', 'data': [
        {'id': MODEL, 'object': 'model', 'owned_by': 'local'}
    ]})


def policy(body):
    if not isinstance(body, dict) or body.get('model') != MODEL:
        raise web.HTTPBadRequest(text='Unknown model')
    messages = body.get('messages')
    if not isinstance(messages, list) or not messages or not all(isinstance(m, dict) for m in messages):
        raise web.HTTPBadRequest(text='Expected a non-empty messages list')
    # Match the original arguments and results before either WorkingSet pass.
    try:
        period = guard.detect(body)
        if period:
            return guard.response(body, period), None
        if mistral_t3.prepare(body):
            body = ws4.apply(body)
    except (AttributeError, TypeError, ValueError, RecursionError) as exc:
        raise web.HTTPBadRequest(text='Invalid tool history') from exc
    return ws.apply(body)


async def chat(request):
    try:
        body = await request.json()
    except (ValueError, UnicodeError) as exc:
        raise web.HTTPBadRequest(text='Invalid JSON') from exc
    async with request.app[LOCK]:
        body, ticket = await asyncio.to_thread(policy, body)
        if isinstance(body, web.Response):
            return body
        try:
            async with request.app[CLIENT].post(ENDPOINT, json=body, allow_redirects=False) as upstream:
                response = web.StreamResponse(status=upstream.status, headers={
                    'Content-Type': upstream.headers.get('Content-Type', 'application/json'),
                    'Cache-Control': 'no-store',
                })
                await response.prepare(request)
                async for chunk in upstream.content.iter_any():
                    await response.write(chunk)
                if upstream.status == 200:
                    ws.commit(ticket)
                return response
        except (ClientError, asyncio.TimeoutError) as exc:
            raise web.HTTPBadGateway(text='Check vLLM') from exc


def application():
    app = web.Application(client_max_size=96 * 1024**2)
    app.cleanup_ctx.append(startup)
    app.router.add_get('/v1/models', models)
    app.router.add_post('/v1/chat/completions', chat)
    return app


if __name__ == '__main__':
    web.run_app(application(), host='127.0.0.1', port=int(os.getenv('GATEWAY_PORT', '18898')),
                access_log=None, handler_cancellation=True)
