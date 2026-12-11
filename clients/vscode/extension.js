'use strict';

const vscode = require('vscode');
const profile = require('./profile.json');
const { complete, validateConnection } = require('./client');
const { completionBody, countTokens, toMessages } = require('./messages');
const { effortSchema } = require('./effort');

const vendor = 'ocs-intelligence';
const secretName = 'studentApiKey';
const models = [profile.model, ...profile.additionalModels].map(entry => ({
    ...entry,
    configurationSchema: effortSchema(entry),
    capabilities: { toolCalling: true, imageInput: false },
}));

function activate(context) {
    const changes = new vscode.EventEmitter();

    const connect = vscode.commands.registerCommand(`${vendor}.connect`, async () => {
        const supplied = await vscode.window.showInputBox({
            title: 'Connect to OCS Intelligence',
            prompt: 'Enter the student API key from your OCS operator',
            password: true,
            ignoreFocusOut: true,
            validateInput(value) {
                if (!/^[!-~]+$/.test(value.trim())) {
                    return 'Enter just the OCS student API key.';
                }
            },
        });
        if (supplied === undefined) {
            return;
        }
        const key = supplied.trim();
        try {
            await vscode.window.withProgress({
                location: vscode.ProgressLocation.Notification,
                title: 'Connecting to OCS Intelligence',
            }, () => validateConnection(profile, key));
        } catch (error) {
            await vscode.window.showErrorMessage(error.message);
            return;
        }
        try {
            await context.secrets.store(secretName, key);
        } catch {
            await vscode.window.showErrorMessage('VS Code could not save the OCS key. Unlock your system credential store and try again.');
            return;
        }
        void vscode.window.showInformationMessage('OCS connected. Select an OCS model in the Copilot Chat model picker.');
    });

    const remove = vscode.commands.registerCommand(`${vendor}.disconnect`, async () => {
        try {
            await context.secrets.delete(secretName);
            void vscode.window.showInformationMessage('OCS student API key removed.');
        } catch {
            await vscode.window.showErrorMessage('VS Code could not remove the OCS key. Unlock your system credential store and try again.');
        }
    });

    const provider = vscode.lm.registerLanguageModelChatProvider(vendor, {
        onDidChangeLanguageModelChatInformation: changes.event,

        async provideLanguageModelChatInformation() {
            return await context.secrets.get(secretName) ? models : [];
        },

        async provideTokenCount(_model, input, token) {
            if (token.isCancellationRequested) {
                return 0;
            }
            const text = typeof input === 'string' ? input : JSON.stringify(toMessages(vscode, [input]));
            return countTokens(text);
        },

        async provideLanguageModelChatResponse(selected, messages, options, progress, token) {
            const key = await context.secrets.get(secretName);
            if (!key) {
                throw new Error('Run OCS Intelligence: Connect to enter your student API key.');
            }
            const controller = new AbortController();
            const subscription = token.onCancellationRequested(() => controller.abort());
            try {
                if (token.isCancellationRequested) {
                    return;
                }
                const body = completionBody(vscode, selected, messages, options);
                for await (const part of complete(profile, key, body, controller.signal)) {
                    if (token.isCancellationRequested) {
                        return;
                    }
                    const response = part.type === 'text'
                        ? new vscode.LanguageModelTextPart(part.text)
                        : new vscode.LanguageModelToolCallPart(part.id, part.name, part.input);
                    progress.report(response);
                }
            } catch (error) {
                if (!token.isCancellationRequested) {
                    throw error;
                }
            } finally {
                subscription.dispose();
            }
        },
    });

    context.subscriptions.push(
        changes, connect, remove, provider,
        context.secrets.onDidChange(({ key }) => {
            if (key === secretName) {
                changes.fire();
            }
        }),
    );
}

module.exports = { activate };
