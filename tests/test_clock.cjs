const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../tcc/static/js/shared/runtime.js'), 'utf8');

test('relógio do navegador usa a data de São Paulo e continua avançando', () => {
    let wall = 1000;
    class FakeDate extends Date { static now() { return wall; } }
    const window = { BLK_TIME: { agora: '2026-11-21T23:30:00-03:00' } };
    vm.runInNewContext(source, { window, Date: FakeDate, Intl, document: { addEventListener() {} } });
    assert.equal(window.BLKClock.today(), '2026-11-21');
    assert.equal(window.BLKClock.localNow().getDate(), 21);
    assert.equal(window.BLKClock.localNow().getHours(), 23);
    wall += 3600000;
    assert.equal(window.BLKClock.today(), '2026-11-22');
    assert.equal(window.BLKClock.localNow().getDate(), 22);
    assert.equal(window.BLKClock.localNow().getHours(), 0);
    assert.equal(window.BLKClock.now().toISOString(), '2026-11-22T03:30:00.000Z');
});

test('runtime não é ativado na página de login sem contexto autenticado', () => {
    const window = {};
    vm.runInNewContext(source, { window });
    assert.equal(window.BLKClock, undefined);
});
