'use strict';

const assert = require('node:assert/strict');
const http = require('node:http');
const test = require('node:test');
const { complete, validateConnection } = require('./client');
const catalog = require('./profile.json');

async function mockEndpoint(t, handler) {
    const server = http.createServer(handler);
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    t.after(() => {
        server.closeAllConnections();
        return new Promise(resolve => server.close(resolve));
    });
    return {
        ...catalog,
        baseUrl: `http://127.0.0.1:${server.address().port}/v1`,
    };
}

async function collect(profile, signal) {
    const results = [];
    for await (const part of complete(profile, 'test-key', { stream: true }, signal)) {
        results.push(part);
    }
    return results;
}

function event(delta, finishReason = null) {
    return `data: ${JSON.stringify({ choices: [{ delta, finish_reason: finishReason }] })}\r\n\r\n`;
}

test('checks model discovery and handles invalid keys and missing models', async t => {
    const modelByKey = {
        bonsai: 'bonsai2.5:27b',
        'inkling': 'inkling2-mini:26b',
        'qwen-35b': 'qwen3.6:35b-a3b',
        unknown: 'other-model',
    };
    const profile = await mockEndpoint(t, (request, response) => {
        assert.equal(request.url, '/v1/models');
        const auth = request.headers.authorization;
        response.writeHead(auth === 'Bearer wrong' ? 401 : 200, { 'content-type': 'application/json' });
        const id = modelByKey[auth.slice('Bearer '.length)];
        response.end(JSON.stringify({ data: id ? [{ id }] : [] }));
    });
    for (const key of ['bonsai', 'inkling', 'qwen-35b']) {
        await validateConnection(profile, key);
    }
    await assert.rejects(validateConnection(profile, 'wrong'), /rejected the API key/);
    await assert.rejects(validateConnection(profile, 'no-model'), /No supported OCS models/);
    await assert.rejects(validateConnection(profile, 'unknown'), /No supported OCS models/);
});

test('streams text and assembles interleaved tool calls by index after queue comments', async t => {
    const profile = await mockEndpoint(t, (request, response) => {
        assert.equal(request.url, '/v1/chat/completions');
        assert.equal(request.method, 'POST');
        assert.equal(request.headers.authorization, 'Bearer test-key');
        response.writeHead(200, { 'content-type': 'text/event-stream' });
        const stream = Buffer.from(
            ': queued\r\n\r\n' + event({ reasoning_content: 'internal' }) + event({ content: 'Checking 🧪' }) +
            event({ tool_calls: [
                { index: 1, id: 'call_2', function: { name: 'report', arguments: '{"value":' } },
                { index: 0, id: 'call_1', function: { name: 'read', arguments: '{"file":' } },
            ] }) +
            event({ tool_calls: [
                { index: 0, function: { arguments: '"demo.py"}' } },
                { index: 1, function: { arguments: '2}' } },
            ] }, 'tool_calls') +
            'data: [DONE]\r\n\r\n'
        );
        const split = stream.indexOf(Buffer.from('🧪')) + 1;
        response.write(stream.subarray(0, split));
        setTimeout(() => response.end(stream.subarray(split)), 5);
    });
    assert.deepEqual(await collect(profile), [
        { type: 'text', text: 'Checking 🧪' },
        { type: 'toolCall', id: 'call_1', name: 'read', input: { file: 'demo.py' } },
        { type: 'toolCall', id: 'call_2', name: 'report', input: { value: 2 } },
    ]);
});

test('reports queue limits, upstream stream errors, and truncated calls', async t => {
    for (const [status, body, message] of [
        [429, '', /9 seconds/],
        [200, 'data: {"error":{"code":503}}\n\ndata: [DONE]\n\n', /HTTP 503/],
        [200, event({ tool_calls: [{ index: 0, id: 'call', function: { name: 'read', arguments: '{' } }] }, 'tool_calls') + 'data: [DONE]\n\n', /incomplete tool call/],
        [200, ': queued\n\n', /connection ended before/],
    ]) {
        const profile = await mockEndpoint(t, (_request, response) => {
            response.writeHead(status, { 'content-type': 'text/event-stream', 'retry-after': '9' });
            response.end(body);
        });
        await assert.rejects(collect(profile), message);
    }
});

test('aborting a waiting stream closes the connection', { timeout: 3000 }, async t => {
    let opened;
    let closed;
    const waiting = new Promise(resolve => { opened = resolve; });
    const disconnected = new Promise(resolve => { closed = resolve; });
    const profile = await mockEndpoint(t, (_request, response) => {
        response.on('close', closed);
        response.writeHead(200, { 'content-type': 'text/event-stream' });
        response.write(': queued\n\n');
        opened();
    });
    const controller = new AbortController();
    const completion = assert.rejects(collect(profile, controller.signal), { name: 'AbortError' });
    await waiting;
    controller.abort();
    await completion;
    await disconnected;
});
