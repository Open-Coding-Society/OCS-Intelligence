'use strict';

// The Copilot agent host reads reasoningEffort and accepts standard effort names.
// Its picker supplies its own labels; the provider picker uses enumItemLabels.
const controls = {
    bonsai: {
        levels: ['default', 'medium', 'xhigh'],
        labels: ['Model Default', 'Medium', 'Extra High'],
        initial: 'xhigh',
    },
    inkling: {
        levels: ['default', 'none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'],
        labels: ['Model Default', 'Lowest', 'Minimal', 'Low', 'Medium', 'High', 'Extra High', 'Max'],
        initial: 'high',
    },
    qwen: {
        levels: ['medium', 'none', 'high'],
        labels: ['Model Default', 'Off', 'On'],
        initial: 'medium',
    },
};

function effortSchema(model) {
    const { levels, labels, initial } = controls[model.family];
    return {
        type: 'object',
        properties: {
            reasoningEffort: {
                type: 'string',
                title: 'Thinking Effort',
                enum: levels,
                enumItemLabels: labels,
                default: initial,
            },
        },
    };
}

function effortFields(model, effort) {
    const control = controls[model.family];
    if (!control?.levels.includes(effort) || effort === 'default') {
        return {};
    }
    switch (model.family) {
        case 'bonsai':
            return { reasoning_effort: effort };
        case 'inkling':
            return { chat_template_kwargs: { reasoning_effort: effort } };
        case 'qwen':
            if (effort === 'medium') {
                return {};
            }
            return { chat_template_kwargs: { enable_thinking: effort === 'high' } };
    }
}

module.exports = { effortSchema, effortFields };
