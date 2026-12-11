'use strict';

const { effortFields } = require('./effort');
const { Tiktoken } = require('js-tiktoken/lite');
const ranks = require('js-tiktoken/ranks/o200k_base');

let encoding;
function countTokens(text) {
    // The gateway has no tokenizer endpoint. Allow for differences from the served model's tokenizer.
    encoding ??= new Tiktoken(ranks.default ?? ranks);
    return Math.ceil(encoding.encode(text, [], []).length * 1.1);
}

function promptText(node) {
    if (!node) {
        return '';
    }
    if (typeof node.text === 'string') {
        return (node.lineBreakBefore ? '\n' : '') + node.text;
    }
    return (node.children ?? []).map(promptText).join('');
}

function partText(vscode, part) {
    // VS Code can mark tool output as intended for the user or extension only.
    if (Array.isArray(part?.audience) && !part.audience.includes(0)) {
        return '';
    }
    if (part instanceof vscode.LanguageModelTextPart) {
        return part.value;
    }
    if (part instanceof vscode.LanguageModelPromptTsxPart) {
        return promptText(part.value?.node);
    }
    if (part instanceof vscode.LanguageModelDataPart) {
        const mime = part.mimeType.split(';', 1)[0].trim().toLowerCase();
        if (mime.startsWith('text/') || mime === 'application/json') {
            return new TextDecoder().decode(part.data);
        }
        return '[Attachment omitted. This OCS model accepts text only.]';
    }
    return '';
}

function toMessages(vscode, messages) {
    const output = [];
    for (const message of messages) {
        // The extension host also delivers system messages to providers.
        const role = { 1: 'user', 2: 'assistant', 3: 'system' }[message.role];
        if (!role) {
            throw new Error('VS Code supplied an unsupported message role.');
        }
        const parts = typeof message.content === 'string'
            ? [new vscode.LanguageModelTextPart(message.content)]
            : message.content;
        let content = '';
        const toolCalls = [];
        for (const part of parts) {
            if (part instanceof vscode.LanguageModelToolResultPart) {
                output.push({
                    role: 'tool',
                    tool_call_id: part.callId,
                    content: part.content.map(item => partText(vscode, item)).join(''),
                });
            } else if (part instanceof vscode.LanguageModelToolCallPart) {
                toolCalls.push({
                    id: part.callId,
                    type: 'function',
                    function: { name: part.name, arguments: JSON.stringify(part.input) },
                });
            } else {
                content += partText(vscode, part);
            }
        }
        if (toolCalls.length > 0) {
            output.push({ role, content: content || null, tool_calls: toolCalls });
        } else if (content !== '' || parts.length === 0) {
            output.push({ role, content });
        }
    }
    return output;
}

function completionBody(vscode, model, messages, options) {
    const tools = (options.tools ?? []).map(tool => ({
        type: 'function',
        function: {
            name: tool.name,
            description: tool.description,
            parameters: tool.inputSchema ?? { type: 'object', properties: {} },
        },
    }));
    const toolRequired = options.toolMode === vscode.LanguageModelChatToolMode.Required;
    if (toolRequired && tools.length === 0) {
        throw new Error('VS Code required an OCS tool call without supplying any tools.');
    }
    const wireMessages = toMessages(vscode, messages);
    if (countTokens(JSON.stringify({ messages: wireMessages, tools })) > model.maxInputTokens) {
        throw new Error(`This request exceeds the ${model.name} input budget. Start a new chat or use fewer files.`);
    }
    const body = {
        model: model.id,
        messages: wireMessages,
        max_tokens: model.maxOutputTokens,
        stream: true,
        ...effortFields(model, options.modelConfiguration?.reasoningEffort),
    };
    if (tools.length > 0) {
        body.tools = tools;
        body.tool_choice = toolRequired ? 'required' : 'auto';
    }
    return body;
}

module.exports = { completionBody, countTokens, toMessages };
