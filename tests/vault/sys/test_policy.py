"""test vault policy mcp integrations"""

import json
from unittest import mock

import pytest

from vault_mcp_server import dev
from vault_mcp_server.vault.sys import policy


@pytest.mark.asyncio
async def test_policy() -> None:
    async with dev.client as client:
        # create update
        result = await client.call_tool(name='policy-create-or-update', arguments={'name': 'mypolicy', 'policy': {}})
        assert result.data.get('success') is True
        assert result.data.get('error') is None

        # list
        result = await client.call_tool(name='policies-list')
        assert result.data == ['default', 'mypolicy', 'root']

        # list resource
        result = await client.read_resource(uri='sys://policies')
        assert json.loads(result[0].text) == ['default', 'mypolicy', 'root']

        # read
        result = await client.call_tool(name='policy-read', arguments={'name': 'mypolicy'})
        assert result.data == {'name': 'mypolicy', 'policy': '{}'}

        # disable
        result = await client.call_tool(name='policy-delete', arguments={'name': 'mypolicy'})
        assert result.data.get('success') is True
        assert result.data.get('error') is None

        # example
        result = await client.get_prompt(name='example-acl-policy')
        assert len(result.messages[0].content.text) > 0
        assert 'secret/data/my-app/*' in result.messages[0].content.text
        assert 'secret/metadata/my-app/*' in result.messages[0].content.text

        # generate
        result = await client.get_prompt(name='generate-acl-policy', arguments={'paths': ['secret/data/my-app/*', 'secret/metadata/my-app/*']})
        assert len(result.messages[0].content.text) > 0
        assert 'secret/data/my-app/*' in result.messages[0].content.text
        assert 'secret/metadata/my-app/*' in result.messages[0].content.text


@pytest.mark.asyncio
async def test_generate_smart_policy_null_mount_options() -> None:
    # offline: vault reports options as null for a mount without any, which previously raised an AttributeError for a kv mount
    sys_client = mock.Mock()
    sys_client.list_acl_policies.return_value = {'data': {'keys': []}}
    sys_client.list_mounted_secrets_engines.return_value = {'data': {'legacy/': {'type': 'kv', 'options': None}}}
    sys_client.list_auth_methods.return_value = {'data': {}}
    ctx = mock.Mock()
    ctx.request_context.lifespan_context = {'sys': sys_client}

    result = await policy.generate_smart_policy(ctx, description='read legacy secrets')

    # a kv mount without version 2 options is not introspected as kv2
    assert result.meta['secret engine roles'] == {}
