"""test vault transit mcp integrations"""

import base64
from unittest import mock

import pytest

from fastmcp import exceptions

from vault_mcp_server import dev
from vault_mcp_server.vault.secret import transit


@pytest.mark.asyncio
async def test_transit() -> None:
    async with dev.client as client:
        # enable transit
        try:
            await client.call_tool(name='secret-engine-enable', arguments={'engine': 'transit'})
        except exceptions.ToolError:
            pass

        # create
        result = await client.call_tool(name='transit-engine-encryption-key-create', arguments={'name': 'mykey'})
        assert result.data.get('name') == 'mykey'

        # update config
        result = await client.call_tool(
            name='transit-engine-encryption-key-update-config', arguments={'name': 'mykey', 'deletion_allowed': True, 'exportable': True}
        )
        assert result.data.get('deletion_allowed') is True

        # read
        result = await client.call_tool(name='transit-engine-encryption-key-read', arguments={'name': 'mykey'})
        assert result.data.get('name') == 'mykey'

        # list
        result = await client.call_tool(name='transit-engine-encryption-keys-list')
        assert result.data == ['mykey']

        # rotate
        result = await client.call_tool(name='transit-engine-encryption-key-rotate', arguments={'name': 'mykey'})
        assert result.data.get('name') == 'mykey'

        # encrypt
        result = await client.call_tool(name='transit-engine-encrypt-plaintext', arguments={'name': 'mykey', 'text': 'helloworld'})
        assert result.is_error is False

        # decrypt: TODO need to parse `result` to obtain ciphertext for decryption
        # result = await client.call_tool(name='transit-engine-decrypt-ciphertext', arguments={'name': 'mykey', 'text': ''})
        # assert result[0]

        # generate
        result = await client.call_tool(name='transit-engine-generate-random-bytes', arguments={'num_bytes': 16})
        assert result.is_error is False

        # delete
        result = await client.call_tool(name='transit-engine-encryption-key-delete', arguments={'name': 'mykey'})
        assert result.data.get('success') is True


def test_transit_encrypt_uses_standard_base64() -> None:
    # offline: the text encodes to '+' and '/' in the standard alphabet, which the url-safe alphabet would render as '-' and '_'
    text: str = 'what?>~~'
    transit_client = mock.Mock()
    transit_client.encrypt_data.return_value = {'data': {'ciphertext': 'vault:v1:abc'}}
    ctx = mock.Mock()
    ctx.request_context.lifespan_context = {'transit': transit_client}

    assert transit.encrypt(ctx, name='mykey', text=text) == 'vault:v1:abc'

    sent_plaintext: str = transit_client.encrypt_data.call_args.kwargs['plaintext']
    # vault decodes with the standard alphabet, so the sent value must round trip through it and contain no url-safe characters
    assert '-' not in sent_plaintext and '_' not in sent_plaintext
    assert base64.b64decode(sent_plaintext, validate=True).decode() == text
