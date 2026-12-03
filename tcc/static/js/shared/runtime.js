/* Relógio virtual compartilhado, notificações de recorrência e ferramentas de debug. */
(() => {
    if (!window.BLK_TIME) return;
    let snapshot = window.BLK_TIME;
    let base = Date.parse(snapshot.agora);
    let wall = Date.now();
    const parts = () => Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
        timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
    }).formatToParts(new Date(base + Date.now() - wall)).map(p => [p.type, p.value]));
    window.BLKClock = {
        now: () => new Date(base + Date.now() - wall),
        today: () => { const p = parts(); return `${p.year}-${p.month}-${p.day}`; },
        localNow: () => { const p = parts(); return new Date(Number(p.year), Number(p.month) - 1, Number(p.day), Number(p.hour), Number(p.minute), Number(p.second)); }
    };
    const formatDate = value => value.split('-').reverse().join('/');
    const node = (tag, text, className) => {
        const item = document.createElement(tag);
        if (text !== undefined) item.textContent = text;
        if (className) item.className = className;
        return item;
    };
    async function json(url, options) {
        const response = await fetch(url, options);
        if (response.redirected || !response.headers.get('content-type')?.includes('application/json')) throw new Error('Sessão encerrada. Entre novamente no sistema.');
        const data = await response.json();
        if (!response.ok || data.success === false) throw new Error(data.erro || 'Não foi possível concluir a operação.');
        return data;
    }
    document.addEventListener('DOMContentLoaded', () => {
        const debug = node('dialog', undefined, 'blk-runtime-dialog');
        debug.id = 'blkDebugDialog';
        debug.setAttribute('aria-labelledby', 'blkDebugTitle');
        debug.innerHTML = `<button type="button" class="blk-close" aria-label="Fechar menu de debug">×</button>
            <h2 id="blkDebugTitle">Debug do sistema</h2>
            <p>O relógio simulado afeta toda a aplicação, inclusive outras abas. O relógio do Windows não é alterado.</p>
            <p>As mudanças de tempo recarregam a página. Salve os formulários antes de usá-las.</p>
            <dl id="blkClockDetails"></dl><h3>Avançar tempo</h3>
            <div class="blk-runtime-actions">${[1,7,30,60,90].map(days => `<button type="button" data-days="${days}">+${days} dia${days === 1 ? '' : 's'}</button>`).join('')}
            <button type="button" id="blkSixMonths">+6 meses</button><button type="button" id="blkNextMonth">Próximo dia 1</button></div>
            <form id="blkDateForm"><label for="blkDebugDate">Definir data da aplicação</label><div class="blk-date-row"><input id="blkDebugDate" type="date" min="1900-01-01" max="9990-12-31" required><button type="submit">Aplicar data</button></div></form>
            <div class="blk-runtime-actions"><button type="button" id="blkResetClock">Restaurar relógio real</button><button type="button" id="blkReload">Recarregar página</button><button type="button" id="blkRefreshDebug">Atualizar diagnóstico</button></div>
            <p>Restaurar o relógio não desfaz registros criados ou editados durante a simulação.</p>
            <h3>Diagnóstico</h3><p id="blkDebugStats"></p><p id="blkDebugStatus" role="status"></p>`;
        const recurring = node('dialog', undefined, 'blk-runtime-dialog');
        recurring.id = 'blkRecurrenceDialog';
        recurring.setAttribute('aria-labelledby', 'blkRecurrenceTitle');
        recurring.innerHTML = `<button type="button" class="blk-close" aria-label="Fechar recorrências">×</button><h2 id="blkRecurrenceTitle">Recorrências de atendimentos</h2><p>O prazo chegou. Deseja recriar os atendimentos abaixo? Cada cópia começa como pendente, para revisão e agendamento.</p><p id="blkRecurrenceFeedback" role="status"></p><div id="blkRecurrenceList"></div>`;
        const badge = node('button', undefined, 'blk-clock-badge');
        badge.type = 'button';
        badge.hidden = true;
        const notice = node('button', undefined, 'blk-recurrence-notice');
        notice.type = 'button';
        notice.hidden = true;
        notice.setAttribute('aria-live', 'polite');
        document.body.append(debug, recurring, badge, notice);
        const at = id => document.getElementById(id);
        let pending = [];
        let historyTotal;
        let loading = false;
        let refreshVersion = 0;
        let needsRefresh = false;
        let debugBusy = false;
        function paintClock(clock) {
            const changed = snapshot.deslocamento_dias !== clock.deslocamento_dias;
            needsRefresh = needsRefresh || changed;
            snapshot = clock;
            base = Date.parse(clock.agora);
            wall = Date.now();
            badge.hidden = !clock.simulado && !needsRefresh;
            badge.textContent = needsRefresh
                ? `Relógio atualizado: ${formatDate(clock.hoje)} · Recarregar`
                : `Tempo simulado: ${formatDate(clock.hoje)} · Debug`;
        }
        paintClock(snapshot);
        async function showDebug() {
            if (!debug.open) debug.showModal();
            at('blkDebugStatus').textContent = 'Carregando diagnóstico…';
            try {
                const data = await json('/api/debug/estado');
                paintClock(data.relogio);
                const details = at('blkClockDetails');
                details.replaceChildren();
                [['Data real', formatDate(data.relogio.real.slice(0,10))], ['Data da aplicação', formatDate(data.relogio.hoje)], ['Deslocamento', `${data.relogio.deslocamento_dias} dias`]].forEach(([key,value]) => details.append(node('dt',key),node('dd',value)));
                at('blkDebugDate').value = data.relogio.hoje;
                const d = data.diagnostico;
                at('blkDebugStats').textContent = `${d.clientes} clientes · ${d.servicos} serviços · ${d.atendimentos} atendimentos (${d.historico} no histórico) · ${d.lembretes} lembretes · ${d.recorrencias_vencidas} recorrências vencidas`;
                at('blkDebugStatus').textContent = 'Ctrl + Alt + F8 abre ou fecha este menu.';
            } catch (error) { at('blkDebugStatus').textContent = error.message; }
        }
        async function changeClock(data) {
            if (debugBusy) return;
            debugBusy = true;
            debug.querySelectorAll('button').forEach(button => { button.disabled = true; });
            at('blkDebugStatus').textContent = 'Atualizando relógio…';
            try {
                await json('/api/debug/relogio', {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
                sessionStorage.setItem('blk-debug-reopen','1');
                location.reload();
            } catch (error) {
                at('blkDebugStatus').textContent = error.message;
                debugBusy = false;
                debug.querySelectorAll('button').forEach(button => { button.disabled = false; });
            }
        }
        debug.querySelector('.blk-close').onclick = () => debug.close();
        recurring.querySelector('.blk-close').onclick = () => recurring.close();
        debug.querySelectorAll('[data-days]').forEach(button => { button.onclick = () => changeClock({acao:'avancar',unidade:'dias',quantidade:Number(button.dataset.days)}); });
        at('blkSixMonths').onclick = () => changeClock({acao:'avancar',unidade:'meses',quantidade:6});
        at('blkNextMonth').onclick = () => changeClock({acao:'proximo_mes'});
        at('blkResetClock').onclick = () => changeClock({acao:'restaurar'});
        at('blkReload').onclick = () => location.reload();
        at('blkRefreshDebug').onclick = showDebug;
        at('blkDateForm').onsubmit = event => { event.preventDefault(); changeClock({acao:'definir_data',data:at('blkDebugDate').value}); };
        badge.onclick = () => { if (needsRefresh) location.reload(); else showDebug(); };
        document.addEventListener('keydown', event => {
            if (event.ctrlKey && event.altKey && event.code === 'F8') {
                event.preventDefault();
                if (event.repeat) return;
                if (debug.open) debug.close(); else showDebug();
            }
        }, true);
        function renderPending() {
            const list = at('blkRecurrenceList');
            list.replaceChildren();
            if (!pending.length) { list.appendChild(node('p','Nenhuma recorrência aguardando recriação.')); return; }
            pending.forEach(item => {
                const card = node('article', undefined, 'blk-recurrence-card');
                card.append(node('h3', item.nome || `Atendimento #${item.id}`), node('p',`${item.cliente} · A cada ${item.recorrencia} · Vencimento: ${formatDate(item.data)}`));
                const button = node('button','Recriar atendimento');
                button.type = 'button';
                button.onclick = async () => {
                    button.disabled = true;
                    try {
                        const data = await json(`/api/atendimentos/${item.id}/recriar-recorrencia`,{method:'POST'});
                        const feedback = at('blkRecurrenceFeedback');
                        feedback.replaceChildren(node('span','Atendimento recriado. '));
                        const link = node('a','Revisar e agendar');
                        link.href = `/criar_atendimentos?editar=${encodeURIComponent(data.id)}`;
                        feedback.appendChild(link);
                        refreshVersion++;
                        // Remover imediatamente o aviso local; a consulta seguinte
                        // confirma o resultado, mesmo se havia uma consulta em voo.
                        pending = pending.filter(row => row.id !== item.id);
                        renderPending();
                        notice.hidden = !pending.length;
                        await refresh();
                        window.dispatchEvent(new Event('blk:recurrence-created'));
                    } catch (error) { at('blkRecurrenceFeedback').textContent = error.message; button.disabled = false; }
                };
                card.appendChild(button);
                list.appendChild(card);
            });
        }
        async function refresh() {
            if (loading) return;
            loading = true;
            const version = refreshVersion;
            try {
                const data = await json('/api/recorrencias');
                if (version !== refreshVersion) return;
                paintClock(data.relogio);
                if (historyTotal !== undefined && historyTotal !== data.historico_total) {
                    window.dispatchEvent(new Event('blk:history-updated'));
                }
                historyTotal = data.historico_total;
                pending = data.recorrencias;
                notice.hidden = !pending.length;
                const message = `${pending.length} recorrência${pending.length === 1 ? '' : 's'} aguardando recriação · Ver`;
                if (notice.textContent !== message) notice.textContent = message;
                if (recurring.open) renderPending();
            } catch (_) { /* A próxima consulta tenta novamente sem interromper a tela. */ }
            finally { loading = false; }
        }
        notice.onclick = () => { renderPending(); recurring.showModal(); };
        refresh();
        setInterval(() => { if (!document.hidden) refresh(); }, 30000);
        document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
        window.addEventListener('focus', refresh);
        if (sessionStorage.getItem('blk-debug-reopen')) {
            sessionStorage.removeItem('blk-debug-reopen');
            showDebug();
        }
    });
})();
