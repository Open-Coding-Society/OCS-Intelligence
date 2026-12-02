'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { completionBody, countTokens } = require('./messages');
const { model, additionalModels } = require('./profile.json');

class Text {
    constructor(value, audience) {
        this.value = value;
        this.audience = audience;
    }
}
class Call {
    constructor(callId, name, input) {
        Object.assign(this, { callId, name, input });
    }
}
class Result {
    constructor(callId, content) {
        Object.assign(this, { callId, content });
    }
}
class Prompt {
    constructor(value) {
        this.value = value;
    }
}
class Data {
    constructor(mimeType, data) {
        Object.assign(this, { mimeType, data });
    }
}
const vscode = {
    LanguageModelTextPart: Text,
    LanguageModelToolCallPart: Call,
    LanguageModelToolResultPart: Result,
    LanguageModelPromptTsxPart: Prompt,
    LanguageModelDataPart: Data,
    LanguageModelChatToolMode: { Required: 2 },
};

test('passes system instructions and tool history to Chat Completions', () => {
    const body = completionBody(vscode, model, [
        { role: 3, content: 'System instructions' },
        { role: 1, content: [new Text('Read the file')] },
        { role: 2, content: [new Call('call_1', 'read_file', { file: 'demo.py' })] },
        { role: 1, content: [
            new Result('call_1', [
                new Prompt({ node: { children: [{ text: 'hello' }, { text: 'world', lineBreakBefore: true }] } }),
                new Text('UI only', [1]),
            ]),
            new Text('Summarize it'),
        ] },
    ], {
        toolMode: 2,
        tools: [{ name: 'read_file', description: 'Read a file', inputSchema: { type: 'object' } }],
    });

    assert.deepEqual(body.messages, [
        { role: 'system', content: 'System instructions' },
        { role: 'user', content: 'Read the file' },
        { role: 'assistant', content: null, tool_calls: [
            { id: 'call_1', type: 'function', function: { name: 'read_file', arguments: '{"file":"demo.py"}' } },
        ] },
        { role: 'tool', tool_call_id: 'call_1', content: 'hello\nworld' },
        { role: 'user', content: 'Summarize it' },
    ]);
    assert.equal(body.tool_choice, 'required');
    assert.equal(body.tools[0].function.name, 'read_file');
    assert.equal(body.max_tokens, 4096);
});

test('estimates the input budget for whole requests, including tool schemas', () => {
    assert.equal(countTokens(''), 0);
    assert.ok(countTokens('print(<|endoftext|>)') > 0);
    assert.throws(() => completionBody(vscode, { ...model, maxInputTokens: 20 }, [
        { role: 1, content: 'short prompt' },
    ], {
        tools: [{ name: 'read', description: 'lots of tool documentation '.repeat(100) }],
    }), /exceeds the OCS Bonsai input budget/);
});

test('uses the selected Qwen ID and output limit in the request', () => {
    assert.deepEqual(additionalModels.map(selected => {
        const body = completionBody(vscode, selected, [{ role: 1, content: 'Hello' }], {});
        return [body.model, body.max_tokens];
    }), [
        ['qwen3.8:27b', 16384],
        ['qwen3.6:35b-a3b', 16000],
    ]);
});
