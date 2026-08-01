#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'webapp', 'js', 'telegram-auth.js'), 'utf8');

async function runSupportedCase() {
    let requestCount = 0;
    const webApp = {
        initData: 'user=%7B%22id%22%3A1%2C%22first_name%22%3A%22Test%22%7D',
        initDataUnsafe: { user: { id: 1, first_name: 'Test', allows_write_to_pm: false } },
        requestWriteAccess(callback) {
            requestCount += 1;
            callback(true);
        },
    };
    const context = {
        console,
        URLSearchParams,
        Promise,
        Error,
        setTimeout,
        clearTimeout,
        window: {
            Telegram: { WebApp: webApp },
            setTimeout,
            clearTimeout,
        },
    };
    context.window.window = context.window;
    vm.createContext(context);
    vm.runInContext(source, context);
    const result = await context.window.requestTelegramWriteAccess();
    if (!result.supported || !result.granted || requestCount !== 1)
        throw new Error('Telegram write access was not granted through the native request');
    if (!context.window.hasTelegramWriteAccess())
        throw new Error('Granted write access was not reflected in UI state');
    const second = await context.window.requestTelegramWriteAccess();
    if (!second.alreadyGranted || requestCount !== 1)
        throw new Error('Already-granted access triggered a duplicate native request');
}

async function runUnsupportedCase() {
    const context = {
        console,
        URLSearchParams,
        Promise,
        Error,
        setTimeout,
        clearTimeout,
        window: {
            Telegram: { WebApp: { initData: '', initDataUnsafe: {} } },
            setTimeout,
            clearTimeout,
        },
    };
    context.window.window = context.window;
    vm.createContext(context);
    vm.runInContext(source, context);
    const result = await context.window.requestTelegramWriteAccess();
    if (result.supported || result.granted)
        throw new Error('Unsupported Telegram client was treated as write-access capable');
}

(async () => {
    await runSupportedCase();
    await runUnsupportedCase();
    console.log('Telegram write-access regression: PASSED');
})().catch(error => {
    console.error(`Telegram write-access regression: FAILED\n${error.stack || error}`);
    process.exit(1);
});
