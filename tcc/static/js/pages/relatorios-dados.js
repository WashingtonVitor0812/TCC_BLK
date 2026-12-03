/* Cálculos de comparação em centavos e datas UTC, independentes da interface. */
((root) => {
    const DAY = 86400000;
    const timestamp = iso => Date.parse(`${iso}T00:00:00Z`);
    const isoDate = time => new Date(time).toISOString().slice(0, 10);
    const duration = period => Math.round((timestamp(period.fim) - timestamp(period.inicio)) / DAY) + 1;

    function previousPeriod(period) {
        const end = timestamp(period.inicio) - DAY;
        return { inicio: isoDate(end - (duration(period) - 1) * DAY), fim: isoDate(end) };
    }

    function alignTags(current, comparison) {
        const key = tag => tag.id === null ? "untagged" : String(tag.id);
        const rows = new Map();
        [current, comparison].forEach((report, index) => {
            (report?.tags || []).forEach(tag => {
                if (!rows.has(key(tag))) rows.set(key(tag), { id: tag.id, nome: tag.nome, atual: 0, comparacao: 0 });
                rows.get(key(tag))[index === 0 ? "atual" : "comparacao"] = tag.valor_centavos;
            });
        });
        return [...rows.values()].sort((a, b) => {
            if (a.id === null) return b.id === null ? 0 : 1;
            if (b.id === null) return -1;
            return a.nome.localeCompare(b.nome, "pt-BR");
        });
    }

    function cumulativeSeries(current, comparison) {
        const reports = [current, comparison].filter(Boolean);
        const lengths = reports.map(report => duration(report.periodo));
        const longest = Math.max(...lengths);
        // No máximo cerca de 60 pontos, mesmo para consultas de muitos anos.
        const step = Math.max(1, Math.ceil(longest / 60));
        const days = new Set([1, longest, ...lengths]);
        for (let day = 1; day <= longest; day += step) days.add(day);
        const positions = [...days].sort((a, b) => a - b);
        const series = reports.map((report, index) => {
            const entries = [...report.serie_diaria].sort((a, b) => a.data.localeCompare(b.data));
            let cursor = 0;
            let total = 0;
            return positions.map(day => {
                if (day > lengths[index]) return null;
                const date = isoDate(timestamp(report.periodo.inicio) + (day - 1) * DAY);
                while (cursor < entries.length && entries[cursor].data <= date) {
                    total += entries[cursor++].valor_centavos;
                }
                return { data: date, valor_centavos: total };
            });
        });
        return { dias: positions, series, passo: step };
    }

    const api = { previousPeriod, alignTags, cumulativeSeries };
    root.BLKReportData = api;
    if (typeof module !== "undefined" && module.exports) module.exports = api;
})(globalThis);
