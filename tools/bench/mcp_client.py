#!/usr/bin/env python3
"""Optional end-to-end smoke test using the official Python MCP client in a separate process."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run(entry):
    with tempfile.TemporaryDirectory(prefix='kb-sdk-') as tmp:
        args = [sys.executable, str(entry), '--root', str(Path(tmp)/'knowledge with spaces')]
        subprocess.run(args+['demo'], check=True, capture_output=True)
        config = json.loads(subprocess.check_output(args+['mcp', '--config']))['mcpServers']['knowledge-base']
        async with stdio_client(StdioServerParameters(**config)) as (read, write):
            async with ClientSession(read, write) as client:
                connection = await client.initialize()
                print(connection.protocolVersion, connection.serverInfo.version)
                names = [t.name for t in (await client.list_tools()).tools]
                assert set(names) == {'kb_catalog','kb_search','kb_read','kb_source','kb_links'}
                async def call(tool, **params):
                    response = await client.call_tool(tool, params)
                    assert not response.isError, response.content
                    assert json.loads(response.content[0].text) == response.structuredContent
                    print('OK', tool)
                    return response.structuredContent
                assert (await call('kb_catalog'))['cards'] == 4
                result = await call('kb_search', query='电子发票', limit=1)
                cid = result['items'][0]['id']
                assert cid.endswith('/invoice')
                assert '原始文件' in (await call('kb_read', cardId=cid))['body']
                assert (await call('kb_source', cardId=cid, index=0))['version'] == 'v0001'
                assert len((await call('kb_links', cardId=cid))['links']) == 2
                assert (await client.call_tool('kb_read', {'cardId':'demo/office/travel/ticket'})).isError
                print('Draft isolation OK')


if __name__ == '__main__':
    asyncio.run(run(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else
                    Path(__file__).resolve().parents[2]/'skills/knowledge-base/scripts/kb.py'))
