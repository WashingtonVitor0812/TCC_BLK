/* Relatórios com barras, setores e evolução acumulada de até dois períodos. */
(() => {
    const math = window.BLKReportData;
    const byId = id => document.getElementById(id);
    const form = byId("reportFilters");
    const start = byId("reportStart");
    const end = byId("reportEnd");
    const compare = byId("reportCompare");
    const compareStart = byId("compareStart");
    const compareEnd = byId("compareEnd");
    const button = byId("reportSubmit");
    const status = byId("reportStatus");
    const results = byId("reportResults");
    const money = cents => (cents / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
    const percent = (value, total) => `${(total ? value / total * 100 : 0).toLocaleString("pt-BR", {maximumFractionDigits: 2})}%`;
    const formatDate = value => value.split("-").reverse().join("/");
    const periodName = report => `${formatDate(report.periodo.inicio)} a ${formatDate(report.periodo.fim)}`;
    const localDate = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
    const element = (tag, text, className) => {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        if (className) node.className = className;
        return node;
    };
    let current = null;
    let comparison = null;
    let chartType = "bars";
    let controller = null;
    const today = window.BLKClock.localNow();
    start.value = localDate(new Date(today.getFullYear(), today.getMonth(), 1));
    end.value = localDate(today);

    function setPreviousPeriod() {
        if (!start.value || !end.value || start.value > end.value) return;
        const period = math.previousPeriod({inicio: start.value, fim: end.value});
        compareStart.value = period.inicio;
        compareEnd.value = period.fim;
    }
    setPreviousPeriod();

    function invalidate() {
        controller?.abort();
        button.disabled = false;
        results.hidden = true;
        status.textContent = "Clique em Gerar relatório para aplicar o novo período.";
    }
    form.addEventListener("input", invalidate);
    compare.addEventListener("change", () => {
        byId("comparisonFilters").hidden = !compare.checked;
        byId("comparisonFilters").disabled = !compare.checked;
        invalidate();
    });
    byId("previousPeriod").addEventListener("click", () => { setPreviousPeriod(); invalidate(); });

    function createTable(id, caption, headings, rows) {
        const table = byId(id);
        table.replaceChildren(element("caption", caption));
        const head = element("thead");
        const header = element("tr");
        headings.forEach(text => { const th = element("th", text); th.scope = "col"; header.appendChild(th); });
        head.appendChild(header);
        const body = element("tbody");
        rows.forEach(values => {
            const row = element("tr");
            values.forEach((value, index) => {
                const cell = element(index === 0 ? "th" : "td", value);
                if (index === 0) cell.scope = "row";
                row.appendChild(cell);
            });
            body.appendChild(row);
        });
        table.append(head, body);
    }

    function renderBars(tags) {
        const chart = byId("reportTagChart");
        chart.replaceChildren();
        const max = tags.reduce((value, tag) => Math.max(value, tag.atual, tag.comparacao), 0);
        tags.forEach(tag => {
            const row = element("li");
            row.appendChild(element("strong", tag.nome, "tag-chart-name"));
            [current, comparison].forEach((report, index) => {
                if (!report) return;
                const value = index === 0 ? tag.atual : tag.comparacao;
                const heading = element("div", undefined, "tag-chart-heading");
                heading.append(element("span", index === 0 ? "Atual" : "Comparação"), element("strong", money(value)));
                const track = element("div", undefined, "tag-chart-track");
                track.setAttribute("aria-hidden", "true");
                const bar = element("div", undefined, `tag-chart-bar${index ? " comparison-bar" : ""}`);
                bar.style.width = `${max ? value / max * 100 : 0}%`;
                track.appendChild(bar);
                row.append(heading, track);
            });
            chart.appendChild(row);
        });
    }

    function renderPie(tags) {
        const panel = byId("piePanel");
        panel.replaceChildren();
        panel.classList.toggle("single-period", !comparison);
        [current, comparison].forEach((report, index) => {
            if (!report) return;
            const figure = element("figure", undefined, "pie-figure");
            figure.append(element("figcaption", `${index ? "Comparação" : "Atual"}: ${periodName(report)}`));
            const pie = element("div", undefined, "pie-chart");
            pie.setAttribute("role", "img");
            pie.setAttribute("aria-label", `Participação por tag no período ${periodName(report)}. Valores na tabela abaixo.`);
            let offset = 0;
            const slices = [];
            tags.forEach(tag => {
                const value = index ? tag.comparacao : tag.atual;
                if (value <= 0 || !report.total_bruto_centavos) return;
                const next = offset + value / report.total_bruto_centavos * 100;
                slices.push(`${tag.color} ${offset}% ${next}%`);
                offset = next;
            });
            if (slices.length) pie.style.background = `conic-gradient(${slices.join(",")})`;
            const center = element("div", undefined, "pie-center");
            center.append(element("strong", money(report.total_bruto_centavos)), element("span", slices.length ? "Total bruto" : "Sem faturamento"));
            pie.appendChild(center);
            const legend = element("ul", undefined, "pie-legend");
            tags.forEach(tag => {
                const value = index ? tag.comparacao : tag.atual;
                const item = element("li");
                const swatch = element("span", undefined, "tag-swatch");
                swatch.style.background = tag.color;
                swatch.setAttribute("aria-hidden", "true");
                item.append(swatch, element("span", tag.nome), element("strong", percent(value, report.total_bruto_centavos)));
                legend.appendChild(item);
            });
            figure.append(pie, legend);
            panel.appendChild(figure);
        });
    }

    function svgElement(tag, attributes, text) {
        const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
        Object.entries(attributes || {}).forEach(([key, value]) => node.setAttribute(key, value));
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function renderLine() {
        const timeline = math.cumulativeSeries(current, comparison);
        const container = byId("reportLineChart");
        container.replaceChildren();
        const svg = svgElement("svg", {viewBox: "0 0 900 350", role: "img", "aria-labelledby": "lineTitle lineDescription"});
        svg.append(svgElement("title", {id: "lineTitle"}, "Faturamento bruto acumulado por dia do período"));
        svg.append(svgElement("desc", {id: "lineDescription"}, "Linha azul: período atual. Linha laranja tracejada: comparação, quando selecionada. Valores detalhados na tabela de valores acumulados."));
        const longest = timeline.dias[timeline.dias.length - 1];
        const maximum = Math.max(100, current.total_bruto_centavos, comparison?.total_bruto_centavos || 0);
        const x = day => longest === 1 ? 480 : 110 + (day - 1) / (longest - 1) * 750;
        const y = value => 280 - value / maximum * 250;
        for (let tick = 0; tick <= 4; tick++) {
            const value = maximum * tick / 4;
            svg.append(svgElement("line", {x1: 110, x2: 860, y1: y(value), y2: y(value), class: "line-grid"}));
            svg.append(svgElement("text", {x: 100, y: y(value) + 4, "text-anchor": "end", class: "axis-label"}, money(value)));
        }
        const tickCount = Math.min(6, longest);
        for (let index = 0; index < tickCount; index++) {
            const day = tickCount === 1 ? 1 : 1 + Math.round(index * (longest - 1) / (tickCount - 1));
            svg.append(svgElement("text", {x: x(day), y: 310, "text-anchor": "middle", class: "axis-label"}, `Dia ${day}`));
        }
        timeline.series.forEach((values, seriesIndex) => {
            const points = values.map((value, index) => value ? `${x(timeline.dias[index])},${y(value.valor_centavos)}` : null).filter(Boolean);
            svg.append(svgElement("polyline", {points: points.join(" "), class: `revenue-line${seriesIndex ? " comparison-line" : ""}`}));
            values.forEach((value, index) => {
                if (!value) return;
                const dot = svgElement("circle", {cx: x(timeline.dias[index]), cy: y(value.valor_centavos), r: 3.5, class: seriesIndex ? "comparison-dot" : "current-dot"});
                dot.appendChild(svgElement("title", {}, `${seriesIndex ? "Comparação" : "Atual"} · ${formatDate(value.data)}: ${money(value.valor_centavos)}`));
                svg.appendChild(dot);
            });
        });
        container.appendChild(svg);
        const headings = ["Dia do período", "Data atual", "Acumulado atual"];
        if (comparison) headings.push("Data da comparação", "Acumulado da comparação");
        const rows = timeline.dias.map((day, index) => {
            const row = [`Dia ${day}`];
            timeline.series.forEach(series => {
                const point = series[index];
                row.push(point ? formatDate(point.data) : "—", point ? money(point.valor_centavos) : "—");
            });
            return row;
        });
        createTable("lineDataTable", "Evolução do faturamento bruto acumulado", headings, rows);
        return timeline.passo;
    }

    function renderCharts() {
        if (!current) return;
        const tags = math.alignTags(current, comparison).map((tag, index) => ({...tag, color: `hsl(${index * 137.508 % 360}, 65%, 43%)`}));
        renderBars(tags);
        renderPie(tags);
        const step = renderLine();
        ["bars", "pie", "line"].forEach(type => { byId(`${type}Panel`).hidden = chartType !== type; });
        document.querySelectorAll("[data-chart]").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.chart === chartType)));
        byId("chartTitle").textContent = chartType === "line" ? "Evolução do faturamento acumulado" : chartType === "pie" ? "Participação de cada tag" : "Faturamento por tag";
        byId("chartExplanation").textContent = chartType === "line"
            ? `O eixo horizontal alinha os dias desde o início de cada período. O valor é acumulado até cada ponto${step > 1 ? `, com pontos a cada ${step} dias e nas datas finais` : ""}. Cada linha termina no último dia do seu período.`
            : chartType === "pie" ? (comparison ? "As cores identificam as mesmas tags nos dois gráficos. A participação de cada tag é calculada sobre o total do próprio período." : "Cada setor representa a participação de uma tag no total do período.")
            : comparison ? "As barras usam a mesma escala para os dois períodos, facilitando a comparação por tag." : "As barras comparam os valores de cada tag no período selecionado.";
        byId("reportEmpty").hidden = current.total_bruto_centavos !== 0 || Boolean(comparison?.total_bruto_centavos);
        const legend = byId("periodLegend");
        legend.replaceChildren();
        [current, comparison].forEach((report, index) => {
            if (!report) return;
            legend.appendChild(element("span", `${index ? "Comparação" : "Atual"}: ${periodName(report)}`, index ? "legend-comparison" : "legend-current"));
        });
        const headings = ["Tag", "Atual", "Participação atual"];
        if (comparison) headings.push("Comparação", "Participação na comparação", "Diferença");
        createTable("tagDataTable", "Faturamento bruto por tag e período", headings, tags.map(tag => {
            const row = [tag.nome, money(tag.atual), percent(tag.atual, current.total_bruto_centavos)];
            if (comparison) row.push(money(tag.comparacao), percent(tag.comparacao, comparison.total_bruto_centavos), `${tag.atual >= tag.comparacao ? "+" : "−"}${money(Math.abs(tag.atual - tag.comparacao))}`);
            return row;
        }));
    }

    function renderReport(data, previous) {
        current = data;
        comparison = previous;
        byId("reportPeriod").textContent = `Período atual: ${periodName(data)}`;
        byId("reportAppointments").textContent = data.atendimentos.toLocaleString("pt-BR");
        byId("reportCustomers").textContent = data.clientes.toLocaleString("pt-BR");
        byId("reportGross").textContent = money(data.total_bruto_centavos);
        const summary = byId("comparisonSummary");
        summary.hidden = !previous;
        if (previous) {
            const difference = data.total_bruto_centavos - previous.total_bruto_centavos;
            const change = difference === 0 ? "Sem variação no faturamento." : `${difference > 0 ? "Aumento" : "Redução"} de ${money(Math.abs(difference))}${previous.total_bruto_centavos ? ` (${percent(Math.abs(difference), previous.total_bruto_centavos)})` : ". Sem base percentual: a comparação não tem faturamento"}.`;
            summary.textContent = `Comparação: ${periodName(previous)} · ${previous.atendimentos} atendimentos · ${previous.clientes} clientes · ${money(previous.total_bruto_centavos)}. ${change}`;
        }
        renderCharts();
        results.hidden = false;
    }

    async function fetchReport(period, signal) {
        const query = new URLSearchParams(period);
        const response = await fetch(`/api/relatorios?${query}`, {signal});
        if (response.redirected) throw new Error("Sua sessão expirou. Entre novamente para consultar os relatórios.");
        if (!response.headers.get("content-type")?.includes("application/json")) throw new Error("Não foi possível carregar o relatório. Tente novamente.");
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.erro || "Não foi possível gerar o relatório.");
        return data;
    }

    async function loadReport(event) {
        event?.preventDefault();
        results.hidden = true;
        if (!form.reportValidity()) return;
        if (start.value > end.value || (compare.checked && compareStart.value > compareEnd.value)) {
            status.textContent = "A data inicial não pode ser posterior à data final em nenhum dos períodos.";
            return;
        }
        controller?.abort();
        const request = new AbortController();
        controller = request;
        button.disabled = true;
        results.setAttribute("aria-busy", "true");
        status.textContent = "Carregando relatório…";
        try {
            const queries = [fetchReport({inicio: start.value, fim: end.value}, request.signal)];
            if (compare.checked) queries.push(fetchReport({inicio: compareStart.value, fim: compareEnd.value}, request.signal));
            const [data, previous] = await Promise.all(queries);
            if (request.signal.aborted) return;
            renderReport(data, previous || null);
            status.textContent = "Relatório atualizado.";
        } catch (error) {
            if (request.signal.aborted) return;
            status.textContent = error instanceof TypeError ? "Não foi possível conectar ao servidor. Tente novamente." : error.message;
        } finally {
            if (controller === request) {
                button.disabled = false;
                results.setAttribute("aria-busy", "false");
            }
        }
    }
    document.querySelectorAll("[data-chart]").forEach(button => button.addEventListener("click", () => {
        chartType = button.dataset.chart;
        renderCharts();
    }));
    form.addEventListener("submit", loadReport);
    loadReport();
})();
