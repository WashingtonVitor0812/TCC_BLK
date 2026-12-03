const test = require('node:test');
const assert = require('node:assert/strict');
const data = require('../tcc/static/js/pages/relatorios-dados.js');

const report = (inicio, fim, serie_diaria = [], tags = []) => ({periodo: {inicio, fim}, serie_diaria, tags});

test('período anterior inclui os dois limites e funciona no ano bissexto', () => {
    assert.deepEqual(data.previousPeriod({inicio:'2026-11-01', fim:'2026-11-21'}), {inicio:'2026-10-11', fim:'2026-10-31'});
    assert.deepEqual(data.previousPeriod({inicio:'2024-03-01', fim:'2024-03-01'}), {inicio:'2024-02-29', fim:'2024-02-29'});
});

test('tags são alinhadas pelo ID, incluindo tags presentes somente em um período', () => {
    const a = report('2026-11-01','2026-11-02', [], [{id:1,nome:'A',valor_centavos:100}]);
    const b = report('2026-10-01','2026-10-02', [], [{id:2,nome:'A',valor_centavos:200},{id:null,nome:'Sem tags',valor_centavos:300}]);
    assert.deepEqual(data.alignTags(a,b), [{id:1,nome:'A',atual:100,comparacao:0},{id:2,nome:'A',atual:0,comparacao:200},{id:null,nome:'Sem tags',atual:0,comparacao:300}]);
});

test('linhas acumulam dias vazios e não prolongam o período mais curto', () => {
    const a = report('2026-11-01','2026-11-03', [{data:'2026-11-02',valor_centavos:100},{data:'2026-11-03',valor_centavos:25}]);
    const b = report('2026-10-01','2026-10-02', [{data:'2026-10-01',valor_centavos:50}]);
    const result = data.cumulativeSeries(a,b);
    assert.deepEqual(result.dias,[1,2,3]);
    assert.deepEqual(result.series[0].map(p => p?.valor_centavos ?? null),[0,100,125]);
    assert.deepEqual(result.series[1].map(p => p?.valor_centavos ?? null),[50,50,null]);
});

test('período de um dia, sem faturamento e sem comparação', () => {
    const result = data.cumulativeSeries(report('2026-11-01','2026-11-01'),null);
    assert.deepEqual(result.dias,[1]);
    assert.deepEqual(result.series,[[{data:'2026-11-01',valor_centavos:0}]]);
});

test('períodos longos têm quantidade limitada de pontos e totais finais exatos', () => {
    const a = report('2020-01-01','2026-12-31',[{data:'2026-12-31',valor_centavos:10001}]);
    const b = report('2020-01-01','2020-07-17',[{data:'2020-07-17',valor_centavos:999}]);
    const result = data.cumulativeSeries(a,b);
    assert.ok(result.dias.length <= 64);
    assert.equal(result.series[0].at(-1).valor_centavos,10001);
    const short = result.series[1].filter(Boolean);
    assert.equal(short.at(-1).data,'2020-07-17');
    assert.equal(short.at(-1).valor_centavos,999);
});
