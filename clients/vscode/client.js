'use strict';

const { Agent, fetch } = require('undici');

// Keep the connection during long Bonsai prefill. Chat cancellation still aborts it.
const dispatcher = new Agent({ bodyTimeout: 3_600_000 });

function responseError(status, retryAfter) {
    if (status === 401 || status === 403) {
        return new Error('OCS rejected the API key. Run OCS Intelligence: Connect with the current student key.');
    }
    if (status === 404) {
        return new Error('The selected OCS model is unavailable. Try again or contact an OCS operator.');
    }
    if (status === 429) {
        const delay = /^\d+$/.test(retryAfter ?? '') ? retryAfter : '15';
        return new Error(`The OCS queue is full. Try again in ${delay} seconds.`);
    }
    return new Error(`OCS could not serve the request (HTTP ${status}). Try again or contact an OCS operator.`);
}

async function request(baseUrl, path, key, signal, body) {
    const headers = { Authorization: `Bearer ${key}` };
    if (body) {
        headers['Content-Type'] = 'application/json';
        headers.Accept = 'text/event-stream';
    }
    let response;
    try {
        response = await fetch(`${baseUrl}${path}`, {
            method: body ? 'POST' : 'GET',
            headers,
            body: body ? JSON.stringify(body) : undefined,
            dispatcher,
            redirect: 'error',
            signal,
        });
    } catch {
        signal?.throwIfAborted();
        throw new Error('Could not reach OCS. Check your connection and try again.');
    }
    if (!response.ok) {
        void response.body?.cancel().catch(() => {});
        throw responseError(response.status, response.headers.get('retry-after'));
    }
    return response;
}

async function validateConnection(profile, key) {
    const signal = AbortSignal.timeout(20_000);
    try {
        const response = await request(profile.baseUrl, '/models', key, signal);
        const list = await response.json().catch(() => null);
        signal.throwIfAborted();
        if (!Array.isArray(list?.data)) {
            throw new Error('OCS returned an invalid model list. Contact an OCS operator.');
        }
        const available = new Set(list.data.map(model => model?.id));
        if (![profile.model, ...profile.additionalModels].some(model => available.has(model.id))) {
            throw new Error('No supported OCS models are available. Try again or contact an OCS operator.');
        }
    } catch (error) {
        if (signal.aborted) {
            throw new Error('The OCS connection check timed out. Try again.');
        }
        throw error;
    }
}

async function* events(body) {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let data = [];
    try {
        for (;;) {
            const { value, done } = await reader.read();
            if (done) {
                return;
            }
            buffer += decoder.decode(value, { stream: true });
            let newline;
            while ((newline = buffer.indexOf('\n')) !== -1) {
                const line = buffer.slice(0, newline).replace(/\r$/, '');
                buffer = buffer.slice(newline + 1);
                if (line === '') {
                    if (data.length > 0) {
                        yield data.join('\n');
                        data = [];
                    }
                } else if (line.startsWith('data:')) {
                    data.push(line.slice(5).replace(/^ /, ''));
                }
            }
        }
    } finally {
        void reader.cancel().catch(() => {});
        reader.releaseLock();
    }
}

function parseToolCall(call) {
    try {
        const input = JSON.parse(call.arguments);
        if (call.id && call.name && input && typeof input === 'object' && !Array.isArray(input)) {
            return { type: 'toolCall', id: call.id, name: call.name, input };
        }
    } catch {
        // A truncated argument is not a usable tool call.
    }
    throw new Error('OCS returned an incomplete tool call. Try again with a smaller task.');
}

async function* complete(profile, key, body, signal) {
    const response = await request(profile.baseUrl, '/chat/completions', key, signal, body);
    if (!response.body || !response.headers.get('content-type')?.startsWith('text/event-stream')) {
        void response.body?.cancel().catch(() => {});
        throw new Error('OCS returned an unexpected response format.');
    }

    const calls = new Map();
    let hasText = false;
    let finishReason;
    for await (const data of events(response.body)) {
        if (data === '[DONE]') {
            if (finishReason === 'length' && (!hasText || calls.size > 0)) {
                throw new Error('OCS reached its output limit. Try a shorter prompt or a smaller task.');
            }
            // Validate the whole batch before allowing the host to act on any call.
            const parsed = [...calls.entries()].sort(([a], [b]) => a - b).map(([, call]) => parseToolCall(call));
            if (!hasText && parsed.length === 0) {
                throw new Error('OCS returned an empty answer. Please try again.');
            }
            yield* parsed;
            return;
        }
        let event;
        try {
            event = JSON.parse(data);
        } catch {
            throw new Error('OCS returned malformed stream data. Please try again.');
        }
        if (event?.error) {
            const status = event.error.code;
            throw Number.isInteger(status)
                ? responseError(status)
                : new Error('OCS stopped the request unexpectedly. Please try again.');
        }
        const choice = event?.choices?.[0];
        finishReason = choice?.finish_reason ?? finishReason;
        const delta = choice?.delta;
        if (typeof delta?.content === 'string' && delta.content.length > 0) {
            hasText ||= delta.content.trim().length > 0;
            yield { type: 'text', text: delta.content };
        }
        for (const fragment of delta?.tool_calls ?? []) {
            const index = fragment.index;
            if (!Number.isInteger(index) || index < 0) {
                throw new Error('OCS returned an invalid tool call.');
            }
            const call = calls.get(index) ?? { id: '', name: '', arguments: '' };
            call.id += fragment.id ?? '';
            call.name += fragment.function?.name ?? '';
            call.arguments += fragment.function?.arguments ?? '';
            calls.set(index, call);
        }
    }
    throw new Error('The OCS connection ended before the response finished. Please try again.');
}

module.exports = { validateConnection, complete };
